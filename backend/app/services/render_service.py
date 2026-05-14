from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException

from app.models.render_job import RenderJob
from app.api.schemas import RenderCreate, RenderResponse


async def create_render_job(db: AsyncSession, render_data: RenderCreate) -> RenderResponse:
    job = RenderJob(
        parcel_id=render_data.parcel_id,
        adu_model_id=render_data.adu_model_id,
        rotation_deg=render_data.rotation_deg,
        status="pending",
    )
    # TODO: set placement from override if provided
    db.add(job)
    await db.flush()

    # TODO: dispatch Celery render task
    # from app.workers.image_renderer import render_composite
    # render_composite.delay(str(job.id))

    return RenderResponse(
        id=job.id,
        status=job.status,
        created_at=job.created_at,
    )


async def get_render_status(db: AsyncSession, render_id: UUID) -> RenderResponse:
    result = await db.execute(select(RenderJob).where(RenderJob.id == render_id))
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Render job not found")

    return RenderResponse(
        id=job.id,
        status=job.status,
        composite_url=job.composite_path,
        pdf_url=job.pdf_path,
        created_at=job.created_at,
        completed_at=job.completed_at,
    )
