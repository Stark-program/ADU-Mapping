"""
Lead scoring service.
Computes a 0-100 composite score for each eligible property based on
configurable weighted factors.
"""
import json
import math
import logging
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.parcel import Parcel
from app.models.eligibility_result import EligibilityResult
from app.models.obstacle import Obstacle
from app.models.lead_score import LeadScore

logger = logging.getLogger(__name__)

RULES_DIR = Path(__file__).parent.parent.parent / "rules"

DEFAULT_WEIGHTS = {
    "value_sweet_spot": 0.25,
    "equity_proxy": 0.20,
    "buildable_area_quality": 0.20,
    "lot_to_structure_ratio": 0.15,
    "obstacle_cleanliness": 0.10,
    "owner_occupied": 0.10,
}


def load_scoring_config(jurisdiction: str = "santa_barbara") -> dict:
    config_path = RULES_DIR / f"{jurisdiction}.json"
    if config_path.exists():
        with open(config_path) as f:
            config = json.load(f)
        return {
            "weights": config.get("lead_scoring_weights", DEFAULT_WEIGHTS),
            "value_center": config.get("value_sweet_spot_center", 1500000),
            "value_sigma": config.get("value_sweet_spot_sigma", 500000),
        }
    return {
        "weights": DEFAULT_WEIGHTS,
        "value_center": 1500000,
        "value_sigma": 500000,
    }


def compute_value_score(estimated_value: float | None, center: float, sigma: float) -> float:
    """Bell curve score centered on the sweet spot value."""
    if estimated_value is None or estimated_value <= 0:
        return 20.0
    z = (estimated_value - center) / sigma
    return max(0, min(100, 100 * math.exp(-0.5 * z * z)))


def compute_equity_score(years_owned: int | None) -> float:
    """Longer ownership = more equity built up."""
    if years_owned is None:
        return 40.0  # unknown defaults to mid
    if years_owned >= 10:
        return 100.0
    if years_owned >= 5:
        return 70.0
    if years_owned >= 2:
        return 40.0
    return 10.0


def compute_buildable_score(buildable_sqft: float | None, needs_review: bool) -> float:
    """Larger, cleaner buildable area = better."""
    if buildable_sqft is None or buildable_sqft <= 0:
        return 0.0
    score = min(100, buildable_sqft / 4.0)  # 400+ sqft = 100
    if needs_review:
        score = max(0, score - 20)
    return score


def compute_lot_score(lot_sqft: float | None, building_sqft: float | None) -> float:
    """Larger lot relative to existing structure = more room for ADU."""
    if not lot_sqft or lot_sqft <= 0:
        return 30.0
    bldg = building_sqft or 0
    if bldg >= lot_sqft:
        return 0.0
    ratio = (lot_sqft - bldg) / lot_sqft
    return min(100, ratio * 100)


def compute_obstacle_score(obstacle_count: int) -> float:
    """Fewer obstacles = higher score."""
    return max(0, 100 - obstacle_count * 20)


def compute_occupancy_score(owner_occupied: bool | None) -> float:
    """Owner-occupied properties are better outbound marketing targets."""
    if owner_occupied is None:
        return 50.0
    return 100.0 if owner_occupied else 30.0


def compute_lead_score(
    parcel: Parcel,
    eligibility: EligibilityResult,
    obstacle_count: int,
    config: dict | None = None,
) -> dict:
    """
    Compute composite lead score. Returns a dict with total_score and all sub-scores.
    """
    if config is None:
        config = load_scoring_config()

    weights = config["weights"]

    value_s = compute_value_score(parcel.estimated_value, config["value_center"], config["value_sigma"])
    equity_s = compute_equity_score(parcel.years_owned)
    buildable_s = compute_buildable_score(eligibility.buildable_area_sqft, eligibility.needs_manual_review)
    lot_s = compute_lot_score(parcel.lot_area_sqft, parcel.living_area_sqft)
    obstacle_s = compute_obstacle_score(obstacle_count)
    occupancy_s = compute_occupancy_score(parcel.owner_occupied)

    total = (
        value_s * weights.get("value_sweet_spot", 0.25)
        + equity_s * weights.get("equity_proxy", 0.20)
        + buildable_s * weights.get("buildable_area_quality", 0.20)
        + lot_s * weights.get("lot_to_structure_ratio", 0.15)
        + obstacle_s * weights.get("obstacle_cleanliness", 0.10)
        + occupancy_s * weights.get("owner_occupied", 0.10)
    )

    return {
        "total_score": round(total, 1),
        "value_score": round(value_s, 1),
        "equity_score": round(equity_s, 1),
        "buildable_score": round(buildable_s, 1),
        "lot_score": round(lot_s, 1),
        "obstacle_score": round(obstacle_s, 1),
        "occupancy_score": round(occupancy_s, 1),
        "score_breakdown": {
            "value_sweet_spot": {"score": round(value_s, 1), "weight": weights.get("value_sweet_spot", 0.25)},
            "equity_proxy": {"score": round(equity_s, 1), "weight": weights.get("equity_proxy", 0.20)},
            "buildable_area_quality": {"score": round(buildable_s, 1), "weight": weights.get("buildable_area_quality", 0.20)},
            "lot_to_structure_ratio": {"score": round(lot_s, 1), "weight": weights.get("lot_to_structure_ratio", 0.15)},
            "obstacle_cleanliness": {"score": round(obstacle_s, 1), "weight": weights.get("obstacle_cleanliness", 0.10)},
            "owner_occupied": {"score": round(occupancy_s, 1), "weight": weights.get("owner_occupied", 0.10)},
        },
    }


async def save_lead_score(
    db: AsyncSession, parcel_id, scores: dict
) -> LeadScore:
    """Save lead score, upserting if it exists."""
    existing = await db.execute(
        select(LeadScore).where(LeadScore.parcel_id == parcel_id)
    )
    ls = existing.scalar_one_or_none()

    if ls:
        ls.total_score = scores["total_score"]
        ls.score_breakdown = scores["score_breakdown"]
        ls.value_score = scores["value_score"]
        ls.equity_score = scores["equity_score"]
        ls.buildable_score = scores["buildable_score"]
        ls.lot_score = scores["lot_score"]
        ls.obstacle_score = scores["obstacle_score"]
        ls.occupancy_score = scores["occupancy_score"]
    else:
        ls = LeadScore(
            parcel_id=parcel_id,
            total_score=scores["total_score"],
            score_breakdown=scores["score_breakdown"],
            value_score=scores["value_score"],
            equity_score=scores["equity_score"],
            buildable_score=scores["buildable_score"],
            lot_score=scores["lot_score"],
            obstacle_score=scores["obstacle_score"],
            occupancy_score=scores["occupancy_score"],
        )
        db.add(ls)

    await db.flush()
    return ls
