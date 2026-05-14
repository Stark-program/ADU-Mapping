"""
Service to ingest parcel data from Regrid into the database.
Handles upsert logic to avoid duplicate parcels.
"""
import json
import logging
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from geoalchemy2.shape import from_shape
from shapely.geometry import shape

from app.models.parcel import Parcel
from app.models.building_footprint import BuildingFootprint
from app.models.owner import Owner
from app.services.regrid_client import ParcelData

logger = logging.getLogger(__name__)


async def ingest_parcel(db: AsyncSession, data: ParcelData) -> Parcel:
    """
    Upsert a parcel from Regrid data. If the parcel already exists (by regrid_id),
    update it. Otherwise create a new record.
    Returns the Parcel ORM instance.
    """
    existing = await db.execute(
        select(Parcel).where(Parcel.regrid_id == data.regrid_id)
    )
    parcel = existing.scalar_one_or_none()

    parcel_geom = None
    if data.parcel_boundary:
        try:
            parcel_geom = from_shape(shape(data.parcel_boundary), srid=4326)
        except Exception as e:
            logger.warning(f"Failed to parse parcel boundary for {data.regrid_id}: {e}")
            return None

    if parcel_geom is None:
        logger.warning(f"Skipping parcel {data.regrid_id}: no valid geometry")
        return None

    if parcel:
        parcel.address_full = data.address_full
        parcel.address_street = data.address_street
        parcel.city = data.city
        parcel.state = data.state
        parcel.zip = data.zip
        parcel.lat = data.lat
        parcel.lng = data.lng
        parcel.parcel_boundary = parcel_geom
        parcel.lot_area_sqft = data.lot_area_sqft
        parcel.zoning_code = data.zoning_code
        parcel.zoning_desc = data.zoning_desc
        parcel.land_use = data.land_use
        parcel.year_built = data.year_built
        parcel.living_area_sqft = data.living_area_sqft
        parcel.assessed_value = data.assessed_value
        parcel.estimated_value = data.estimated_value
        parcel.owner_occupied = data.owner_occupied
        parcel.years_owned = data.years_owned
    else:
        parcel = Parcel(
            regrid_id=data.regrid_id,
            address_full=data.address_full,
            address_street=data.address_street,
            city=data.city,
            state=data.state,
            zip=data.zip,
            lat=data.lat,
            lng=data.lng,
            parcel_boundary=parcel_geom,
            lot_area_sqft=data.lot_area_sqft,
            zoning_code=data.zoning_code,
            zoning_desc=data.zoning_desc,
            land_use=data.land_use,
            year_built=data.year_built,
            living_area_sqft=data.living_area_sqft,
            assessed_value=data.assessed_value,
            estimated_value=data.estimated_value,
            owner_occupied=data.owner_occupied,
            years_owned=data.years_owned,
        )
        db.add(parcel)
        await db.flush()

    # Upsert building footprints
    if data.building_footprints:
        # Clear existing footprints from regrid source
        await db.execute(
            text("DELETE FROM building_footprints WHERE parcel_id = :pid AND source = 'regrid'"),
            {"pid": str(parcel.id)},
        )
        for bf_data in data.building_footprints:
            try:
                bf_geom = from_shape(shape(bf_data.geometry), srid=4326)
                bf = BuildingFootprint(
                    parcel_id=parcel.id,
                    footprint=bf_geom,
                    area_sqft=bf_data.area_sqft,
                    source="regrid",
                    label=bf_data.label,
                )
                db.add(bf)
            except Exception as e:
                logger.warning(f"Failed to parse building footprint for parcel {parcel.id}: {e}")

    # Upsert owner
    if data.owner and (data.owner.owner_name or data.owner.mailing_address):
        existing_owner = await db.execute(
            select(Owner).where(Owner.parcel_id == parcel.id)
        )
        owner = existing_owner.scalar_one_or_none()
        if owner:
            owner.owner_name = data.owner.owner_name or owner.owner_name
            owner.mailing_address = data.owner.mailing_address or owner.mailing_address
            owner.source = "regrid"
        else:
            owner = Owner(
                parcel_id=parcel.id,
                owner_name=data.owner.owner_name,
                mailing_address=data.owner.mailing_address,
                source="regrid",
            )
            db.add(owner)

    return parcel


async def ingest_parcels_batch(db: AsyncSession, parcels: list[ParcelData]) -> list[Parcel]:
    """Ingest a batch of parcels. Returns list of successfully ingested Parcel objects."""
    results = []
    for data in parcels:
        try:
            parcel = await ingest_parcel(db, data)
            if parcel:
                results.append(parcel)
        except Exception as e:
            logger.error(f"Failed to ingest parcel {data.regrid_id}: {e}")
    await db.flush()
    return results
