from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from fastapi import HTTPException

from app.models.parcel import Parcel
from app.models.eligibility_result import EligibilityResult
from app.models.lead_score import LeadScore
from app.api.schemas import (
    PropertyListResponse,
    PropertySummary,
    PropertyDetailResponse,
    EligibilityDetailResponse,
    OwnerInfo,
    FootprintInfo,
    ObstacleInfo,
)


async def list_properties(
    db: AsyncSession,
    scan_id: UUID | None = None,
    eligible: bool | None = True,
    min_buildable_sqft: float | None = None,
    min_value: float | None = None,
    max_value: float | None = None,
    min_score: float | None = None,
    sort: str = "lead_score",
    page: int = 1,
    per_page: int = 50,
) -> PropertyListResponse:
    query = (
        select(Parcel)
        .outerjoin(EligibilityResult, Parcel.id == EligibilityResult.parcel_id)
        .outerjoin(LeadScore, Parcel.id == LeadScore.parcel_id)
        .options(
            selectinload(Parcel.eligibility_result),
            selectinload(Parcel.lead_score),
            selectinload(Parcel.owner),
        )
    )

    if eligible is not None:
        query = query.where(EligibilityResult.is_eligible == eligible)
    if min_buildable_sqft is not None:
        query = query.where(EligibilityResult.buildable_area_sqft >= min_buildable_sqft)
    if min_value is not None:
        query = query.where(Parcel.estimated_value >= min_value)
    if max_value is not None:
        query = query.where(Parcel.estimated_value <= max_value)
    if min_score is not None:
        query = query.where(LeadScore.total_score >= min_score)

    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar() or 0

    sort_map = {
        "lead_score": LeadScore.total_score.desc(),
        "estimated_value": Parcel.estimated_value.desc(),
        "buildable_area_sqft": EligibilityResult.buildable_area_sqft.desc(),
        "address": Parcel.address_full.asc(),
    }
    query = query.order_by(sort_map.get(sort, LeadScore.total_score.desc()))
    query = query.offset((page - 1) * per_page).limit(per_page)

    result = await db.execute(query)
    parcels = result.scalars().unique().all()

    items = []
    for p in parcels:
        items.append(PropertySummary(
            id=p.id,
            address_full=p.address_full,
            city=p.city,
            zip=p.zip,
            lot_area_sqft=p.lot_area_sqft,
            estimated_value=p.estimated_value,
            zoning_code=p.zoning_code,
            is_eligible=p.eligibility_result.is_eligible if p.eligibility_result else None,
            buildable_area_sqft=p.eligibility_result.buildable_area_sqft if p.eligibility_result else None,
            lead_score=p.lead_score.total_score if p.lead_score else None,
            needs_manual_review=p.eligibility_result.needs_manual_review if p.eligibility_result else None,
            owner_name=p.owner.owner_name if p.owner else None,
            phone=p.owner.phone if p.owner else None,
            email=p.owner.email if p.owner else None,
        ))

    return PropertyListResponse(items=items, total=total, page=page, per_page=per_page)


async def get_property_detail(db: AsyncSession, property_id: UUID) -> PropertyDetailResponse:
    result = await db.execute(
        select(Parcel)
        .where(Parcel.id == property_id)
        .options(
            selectinload(Parcel.building_footprints),
            selectinload(Parcel.obstacles),
            selectinload(Parcel.owner),
            selectinload(Parcel.eligibility_result),
            selectinload(Parcel.lead_score),
        )
    )
    parcel = result.scalar_one_or_none()
    if not parcel:
        raise HTTPException(status_code=404, detail="Property not found")

    owner_info = None
    if parcel.owner:
        owner_info = OwnerInfo(
            owner_name=parcel.owner.owner_name,
            mailing_address=parcel.owner.mailing_address,
            phone=parcel.owner.phone,
            email=parcel.owner.email,
            source=parcel.owner.source,
        )

    footprints = [
        FootprintInfo(id=f.id, area_sqft=f.area_sqft, source=f.source, label=f.label)
        for f in parcel.building_footprints
    ]
    obstacles = [
        ObstacleInfo(
            id=o.id, type=o.type, area_sqft=o.area_sqft,
            source=o.source, confidence=o.confidence, notes=o.notes,
        )
        for o in parcel.obstacles
    ]

    eligibility = None
    if parcel.eligibility_result:
        er = parcel.eligibility_result
        eligibility = EligibilityDetailResponse(
            is_eligible=er.is_eligible,
            verdict_summary=er.verdict_summary,
            rules_applied=er.rules_applied,
            buildable_area_sqft=er.buildable_area_sqft,
            max_adu_sqft=er.max_adu_sqft,
            setbacks_used=er.setbacks_used,
            obstacle_flags=er.obstacle_flags,
            needs_manual_review=er.needs_manual_review,
            analyzed_at=er.analyzed_at,
        )

    return PropertyDetailResponse(
        id=parcel.id,
        address_full=parcel.address_full,
        address_street=parcel.address_street,
        city=parcel.city,
        state=parcel.state,
        zip=parcel.zip,
        lat=parcel.lat,
        lng=parcel.lng,
        lot_area_sqft=parcel.lot_area_sqft,
        zoning_code=parcel.zoning_code,
        zoning_desc=parcel.zoning_desc,
        land_use=parcel.land_use,
        year_built=parcel.year_built,
        living_area_sqft=parcel.living_area_sqft,
        assessed_value=parcel.assessed_value,
        estimated_value=parcel.estimated_value,
        owner_occupied=parcel.owner_occupied,
        years_owned=parcel.years_owned,
        owner=owner_info,
        building_footprints=footprints,
        obstacles=obstacles,
        eligibility=eligibility,
        lead_score=parcel.lead_score.total_score if parcel.lead_score else None,
    )


async def get_eligibility_detail(db: AsyncSession, property_id: UUID) -> EligibilityDetailResponse:
    result = await db.execute(
        select(EligibilityResult).where(EligibilityResult.parcel_id == property_id)
    )
    er = result.scalar_one_or_none()
    if not er:
        raise HTTPException(status_code=404, detail="Eligibility result not found for this property")

    return EligibilityDetailResponse(
        is_eligible=er.is_eligible,
        verdict_summary=er.verdict_summary,
        rules_applied=er.rules_applied,
        buildable_area_sqft=er.buildable_area_sqft,
        max_adu_sqft=er.max_adu_sqft,
        setbacks_used=er.setbacks_used,
        obstacle_flags=er.obstacle_flags,
        needs_manual_review=er.needs_manual_review,
        analyzed_at=er.analyzed_at,
    )
