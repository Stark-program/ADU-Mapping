from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from fastapi import HTTPException
from fastapi.responses import Response

from app.models.parcel import Parcel


async def get_property_imagery(
    db: AsyncSession,
    property_id: UUID,
    overlays: list[str],
    width: int,
    height: int,
) -> Response:
    """Fetch satellite imagery for a property with overlays composited on."""
    result = await db.execute(
        select(Parcel)
        .where(Parcel.id == property_id)
        .options(
            selectinload(Parcel.building_footprints),
            selectinload(Parcel.obstacles),
            selectinload(Parcel.eligibility_result),
        )
    )
    parcel = result.scalar_one_or_none()
    if not parcel:
        raise HTTPException(status_code=404, detail="Property not found")

    # TODO: implement Mapbox Static API fetch + Pillow overlay compositing
    # 1. Fetch satellite tile from Mapbox centered on parcel lat/lng
    # 2. Convert parcel_boundary, setbacks, buildable_area GeoJSON to pixel coords
    # 3. Draw overlays using Pillow
    # 4. Return composite PNG

    raise HTTPException(status_code=501, detail="Imagery service not yet implemented")
