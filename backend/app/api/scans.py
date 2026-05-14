from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.api.schemas import ScanCreate, ScanResponse, ScanExportParams

router = APIRouter()


@router.get("", response_model=list[ScanResponse])
async def list_scans(db: AsyncSession = Depends(get_db)):
    """List all scans, most recent first."""
    from app.services.scan_service import list_all_scans
    return await list_all_scans(db)


@router.post("", response_model=ScanResponse)
async def create_scan(scan: ScanCreate, db: AsyncSession = Depends(get_db)):
    """Start a new batch scan of properties in the given zip codes."""
    from app.services.scan_service import start_scan
    return await start_scan(db, scan)


@router.get("/{scan_id}", response_model=ScanResponse)
async def get_scan(scan_id: UUID, db: AsyncSession = Depends(get_db)):
    """Get scan status and progress."""
    from app.services.scan_service import get_scan_status
    return await get_scan_status(db, scan_id)


@router.get("/{scan_id}/export")
async def export_scan(
    scan_id: UUID,
    format: str = Query("csv", pattern="^(csv|json)$"),
    min_score: float = Query(0, ge=0, le=100),
    db: AsyncSession = Depends(get_db),
):
    """Export eligible leads from a completed scan."""
    from app.services.export_service import export_leads
    return await export_leads(db, scan_id, format, min_score)
