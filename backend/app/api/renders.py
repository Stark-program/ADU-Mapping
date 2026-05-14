from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.api.schemas import RenderCreate, RenderResponse

router = APIRouter()


@router.post("", response_model=RenderResponse)
async def create_render(render: RenderCreate, db: AsyncSession = Depends(get_db)):
    """Queue an ADU composite render for a property."""
    from app.services.render_service import create_render_job
    return await create_render_job(db, render)


@router.get("/{render_id}", response_model=RenderResponse)
async def get_render(render_id: UUID, db: AsyncSession = Depends(get_db)):
    """Get render job status and result URLs."""
    from app.services.render_service import get_render_status
    return await get_render_status(db, render_id)
