import asyncio
import logging
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException

from app.models.scan_job import ScanJob
from app.api.schemas import ScanCreate, ScanResponse

logger = logging.getLogger(__name__)


async def list_all_scans(db: AsyncSession) -> list[ScanResponse]:
    result = await db.execute(
        select(ScanJob).order_by(ScanJob.created_at.desc())
    )
    scans = result.scalars().all()
    return [ScanResponse.model_validate(s) for s in scans]


async def start_scan(db: AsyncSession, scan_data: ScanCreate) -> ScanResponse:
    scan = ScanJob(
        name=scan_data.name or f"Scan: {', '.join(scan_data.zip_codes)}",
        zip_codes=scan_data.zip_codes,
        jurisdiction=scan_data.jurisdiction,
        min_property_value=scan_data.min_property_value,
        max_property_value=scan_data.max_property_value,
        status="pending",
    )
    db.add(scan)
    await db.flush()

    scan_id = str(scan.id)
    await db.commit()
    asyncio.create_task(_run_scan_background(scan_id))

    return ScanResponse.model_validate(scan)


async def _run_scan_background(scan_id: str):
    """Run the scan pipeline in-process (no Celery needed)."""
    from app.services.scan_runner import run_scan_pipeline
    try:
        await run_scan_pipeline(scan_id)
    except Exception:
        logger.exception(f"Background scan {scan_id} failed")


async def get_scan_status(db: AsyncSession, scan_id: UUID) -> ScanResponse:
    result = await db.execute(select(ScanJob).where(ScanJob.id == scan_id))
    scan = result.scalar_one_or_none()
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")
    return ScanResponse.model_validate(scan)
