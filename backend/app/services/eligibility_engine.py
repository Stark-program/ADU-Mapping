"""
Configurable eligibility rules engine.
Loads jurisdiction-specific rules from JSON config files and evaluates
parcel data to determine ADU eligibility.
"""
import json
import logging
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import text, func
from sqlalchemy.ext.asyncio import AsyncSession
from geoalchemy2.shape import to_shape, from_shape
from shapely.geometry import shape, mapping
from shapely.ops import unary_union

from app.models.parcel import Parcel
from app.models.building_footprint import BuildingFootprint
from app.models.obstacle import Obstacle
from app.models.eligibility_result import EligibilityResult

logger = logging.getLogger(__name__)

RULES_DIR = Path(__file__).parent.parent.parent / "rules"


@dataclass
class RuleResult:
    rule_id: str
    description: str
    passed: bool
    detail: str | None = None


@dataclass
class EligibilityVerdict:
    is_eligible: bool
    verdict_summary: str
    rules: list[RuleResult]
    buildable_area_wkt: str | None = None
    buildable_area_sqft: float | None = None
    max_adu_sqft: float | None = None
    setbacks: dict | None = None
    obstacle_flags: list[dict] | None = None
    needs_manual_review: bool = False


class EligibilityEngine:
    def __init__(self, jurisdiction: str = "santa_barbara"):
        self.jurisdiction = jurisdiction
        self.config = self._load_config(jurisdiction)

    def _load_config(self, jurisdiction: str) -> dict:
        config_path = RULES_DIR / f"{jurisdiction}.json"
        if not config_path.exists():
            raise FileNotFoundError(f"No rules config for jurisdiction: {jurisdiction}")
        with open(config_path) as f:
            return json.load(f)

    async def evaluate(
        self,
        db: AsyncSession,
        parcel: Parcel,
        footprints: list[BuildingFootprint],
        obstacles: list[Obstacle],
    ) -> EligibilityVerdict:
        """Evaluate a parcel against all rules and compute buildable area."""
        rules_config = self.config.get("rules", [])
        results: list[RuleResult] = []
        all_passed = True

        # Rule: has_primary_dwelling
        dwelling_rule = self._find_rule("has_primary_dwelling")
        if dwelling_rule:
            has_dwelling = len(footprints) > 0
            results.append(RuleResult(
                rule_id="has_primary_dwelling",
                description=dwelling_rule["description"],
                passed=has_dwelling,
                detail=f"{len(footprints)} building(s) found on parcel" if has_dwelling else "No buildings detected on parcel",
            ))
            if not has_dwelling:
                all_passed = False

        # Rule: zoning_allows_adu
        zoning_rule = self._find_rule("zoning_allows_adu")
        if zoning_rule:
            allowed = zoning_rule.get("allowed_codes", [])
            parcel_zoning = (parcel.zoning_code or "").upper().strip()
            zoning_ok = any(parcel_zoning.startswith(code.upper()) for code in allowed) if parcel_zoning else False
            results.append(RuleResult(
                rule_id="zoning_allows_adu",
                description=zoning_rule["description"],
                passed=zoning_ok,
                detail=f"Zoning '{parcel.zoning_code}' {'matches' if zoning_ok else 'does not match'} allowed codes: {', '.join(allowed)}",
            ))
            if not zoning_ok:
                all_passed = False

        # Rule: max_adu_size
        max_adu_rule = self._find_rule("max_adu_size")
        max_adu_sqft = 1200.0
        if max_adu_rule:
            absolute_max = max_adu_rule.get("absolute_max", 1200)
            pct = max_adu_rule.get("pct_of_living_area", 0.5)
            if parcel.living_area_sqft and parcel.living_area_sqft > 0:
                max_adu_sqft = min(absolute_max, parcel.living_area_sqft * pct)
            else:
                max_adu_sqft = float(absolute_max)
            results.append(RuleResult(
                rule_id="max_adu_size",
                description=max_adu_rule["description"],
                passed=True,
                detail=f"Max ADU size: {max_adu_sqft:.0f} sqft",
            ))

        # Compute buildable area with setbacks
        setback_rule = self._find_rule("rear_side_setbacks")
        setbacks = setback_rule.get("values", {"front": 10, "back": 4, "left": 4, "right": 4}) if setback_rule else {"front": 10, "back": 4, "left": 4, "right": 4}

        buildable_area_sqft, buildable_geom, obstacle_flags, needs_review = await self._compute_buildable_area(
            db, parcel, footprints, obstacles, setbacks
        )

        # Rule: min_buildable_area
        min_area_rule = self._find_rule("min_buildable_area")
        min_buildable = min_area_rule.get("value", 200) if min_area_rule else 200
        area_ok = buildable_area_sqft is not None and buildable_area_sqft >= min_buildable
        results.append(RuleResult(
            rule_id="min_buildable_area",
            description=f"Must have at least {min_buildable} sqft of buildable area",
            passed=area_ok,
            detail=f"Buildable area: {buildable_area_sqft:.0f} sqft" if buildable_area_sqft else "Could not compute buildable area",
        ))
        if not area_ok:
            all_passed = False

        # Build verdict
        is_eligible = all_passed
        if is_eligible:
            summary = (
                f"Eligible: {parcel.lot_area_sqft:.0f} sqft lot"
                if parcel.lot_area_sqft else "Eligible"
            )
            if parcel.zoning_code:
                summary += f" in {parcel.zoning_code} zone"
            if buildable_area_sqft:
                summary += f", {buildable_area_sqft:.0f} sqft buildable"
        else:
            failed = [r for r in results if not r.passed]
            summary = "Not eligible: " + "; ".join(r.detail or r.description for r in failed)

        buildable_wkt = None
        if buildable_geom:
            buildable_wkt = buildable_geom.wkt

        return EligibilityVerdict(
            is_eligible=is_eligible,
            verdict_summary=summary,
            rules=results,
            buildable_area_wkt=buildable_wkt,
            buildable_area_sqft=buildable_area_sqft,
            max_adu_sqft=max_adu_sqft,
            setbacks=setbacks,
            obstacle_flags=obstacle_flags,
            needs_manual_review=needs_review,
        )

    async def _compute_buildable_area(
        self,
        db: AsyncSession,
        parcel: Parcel,
        footprints: list[BuildingFootprint],
        obstacles: list[Obstacle],
        setbacks: dict,
    ) -> tuple[float | None, object | None, list[dict], bool]:
        """
        Compute net buildable area by:
        1. Buffering parcel inward by setbacks (uniform for simplicity)
        2. Subtracting building footprints
        3. Subtracting obstacles
        Returns (area_sqft, shapely_geom, obstacle_flags, needs_manual_review)
        """
        obstacle_flags = []
        needs_review = False

        try:
            parcel_shape = to_shape(parcel.parcel_boundary)
        except Exception:
            return None, None, [], False

        # Use the average setback for a uniform buffer (simplification for MVP)
        avg_setback_ft = (setbacks["front"] + setbacks["back"] + setbacks["left"] + setbacks["right"]) / 4
        avg_setback_deg = avg_setback_ft * 0.3048 / 111320  # rough ft-to-degrees at mid latitudes

        buffered = parcel_shape.buffer(-avg_setback_deg)
        if buffered.is_empty:
            return 0, None, [{"type": "setback", "note": "Parcel too small for required setbacks"}], False

        # Subtract building footprints
        for fp in footprints:
            try:
                fp_shape = to_shape(fp.footprint)
                buffered = buffered.difference(fp_shape)
            except Exception as e:
                logger.warning(f"Failed to subtract footprint: {e}")

        # Subtract obstacles
        for obs in obstacles:
            try:
                obs_shape = to_shape(obs.geometry)
                buffered = buffered.difference(obs_shape)
                obstacle_flags.append({
                    "type": obs.type,
                    "note": f"{obs.type} detected ({obs.area_sqft:.0f} sqft)" if obs.area_sqft else f"{obs.type} detected",
                })
            except Exception as e:
                logger.warning(f"Failed to subtract obstacle: {e}")

        if buffered.is_empty:
            return 0, None, obstacle_flags, False

        # Convert area from degrees^2 to sqft (rough approximation at ~34.4N latitude for SB)
        lat = parcel.lat or 34.42
        deg_to_ft_x = 111320 * 3.28084 * abs(lat / 90.0 - 1 + 0.5)  # rough
        deg_to_ft_y = 111320 * 3.28084
        area_sqft = buffered.area * deg_to_ft_x * deg_to_ft_y

        # Check if the buildable area is fragmented or oddly shaped
        if hasattr(buffered, "geoms"):
            needs_review = True
            obstacle_flags.append({
                "type": "fragmented",
                "note": "Buildable area is fragmented into multiple pieces -- manual review recommended",
            })
        elif buffered.is_valid:
            compactness = 4 * 3.14159 * buffered.area / (buffered.length ** 2) if buffered.length > 0 else 0
            if compactness < 0.3:
                needs_review = True
                obstacle_flags.append({
                    "type": "irregular_shape",
                    "note": "Buildable area has irregular shape -- verify satellite image for unlisted obstacles",
                })

        return area_sqft, buffered, obstacle_flags, needs_review

    def _find_rule(self, rule_id: str) -> dict | None:
        for rule in self.config.get("rules", []):
            if rule.get("id") == rule_id:
                return rule
        return None


async def save_eligibility_result(
    db: AsyncSession, parcel_id, verdict: EligibilityVerdict, jurisdiction: str = "santa_barbara"
) -> EligibilityResult:
    """Save eligibility result to the database, upserting if it already exists."""
    from sqlalchemy import select
    existing = await db.execute(
        select(EligibilityResult).where(
            EligibilityResult.parcel_id == parcel_id,
            EligibilityResult.jurisdiction == jurisdiction,
        )
    )
    er = existing.scalar_one_or_none()

    rules_json = [
        {"rule_id": r.rule_id, "description": r.description, "passed": r.passed, "detail": r.detail}
        for r in verdict.rules
    ]

    buildable_geom = None
    if verdict.buildable_area_wkt:
        from geoalchemy2.shape import from_shape
        from shapely import wkt
        buildable_geom = from_shape(wkt.loads(verdict.buildable_area_wkt), srid=4326)

    if er:
        er.is_eligible = verdict.is_eligible
        er.verdict_summary = verdict.verdict_summary
        er.rules_applied = rules_json
        er.buildable_area = buildable_geom
        er.buildable_area_sqft = verdict.buildable_area_sqft
        er.max_adu_sqft = verdict.max_adu_sqft
        er.setbacks_used = verdict.setbacks
        er.obstacle_flags = verdict.obstacle_flags
        er.needs_manual_review = verdict.needs_manual_review
    else:
        er = EligibilityResult(
            parcel_id=parcel_id,
            jurisdiction=jurisdiction,
            is_eligible=verdict.is_eligible,
            verdict_summary=verdict.verdict_summary,
            rules_applied=rules_json,
            buildable_area=buildable_geom,
            buildable_area_sqft=verdict.buildable_area_sqft,
            max_adu_sqft=verdict.max_adu_sqft,
            setbacks_used=verdict.setbacks,
            obstacle_flags=verdict.obstacle_flags,
            needs_manual_review=verdict.needs_manual_review,
        )
        db.add(er)

    await db.flush()
    return er
