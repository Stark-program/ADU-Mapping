from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.api.schemas import PropertyListResponse, PropertyDetailResponse, EligibilityDetailResponse

router = APIRouter()


@router.get("", response_model=PropertyListResponse)
async def list_properties(
    scan_id: UUID | None = None,
    eligible: bool | None = True,
    min_buildable_sqft: float | None = None,
    min_value: float | None = None,
    max_value: float | None = None,
    min_score: float | None = None,
    sort: str = Query("lead_score", pattern="^(lead_score|estimated_value|buildable_area_sqft|address)$"),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    """List properties with filters and sorting."""
    from app.services.property_service import list_properties
    return await list_properties(
        db,
        scan_id=scan_id,
        eligible=eligible,
        min_buildable_sqft=min_buildable_sqft,
        min_value=min_value,
        max_value=max_value,
        min_score=min_score,
        sort=sort,
        page=page,
        per_page=per_page,
    )


@router.get("/{property_id}", response_model=PropertyDetailResponse)
async def get_property(property_id: UUID, db: AsyncSession = Depends(get_db)):
    """Get full property detail including parcel, footprints, obstacles, owner, eligibility."""
    from app.services.property_service import get_property_detail
    return await get_property_detail(db, property_id)


@router.get("/{property_id}/eligibility", response_model=EligibilityDetailResponse)
async def get_eligibility(property_id: UUID, db: AsyncSession = Depends(get_db)):
    """Get detailed eligibility analysis for a property."""
    from app.services.property_service import get_eligibility_detail
    return await get_eligibility_detail(db, property_id)


@router.get("/{property_id}/imagery")
async def get_imagery(
    property_id: UUID,
    overlays: str = Query("parcel,setbacks,buildable_area", pattern="^[a-z_,]+$"),
    width: int = Query(800, ge=200, le=1600),
    height: int = Query(600, ge=200, le=1200),
    db: AsyncSession = Depends(get_db),
):
    """Get satellite image with overlays for a property."""
    from app.services.imagery_service import get_property_imagery
    return await get_property_imagery(db, property_id, overlays.split(","), width, height)
