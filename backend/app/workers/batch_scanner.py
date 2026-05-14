"""
Batch scanner Celery worker.
Pipeline: fetch parcels -> filter by value -> eligibility -> score -> enrich contacts
"""
import asyncio
import logging

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from app.celery_app import celery_app
from app.config import get_settings

logger = logging.getLogger(__name__)


def get_async_session():
    settings = get_settings()
    engine = create_async_engine(settings.database_url, echo=False)
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def _run_scan(scan_id: str):
    from app.models.scan_job import ScanJob
    from app.models.parcel import Parcel
    from app.models.obstacle import Obstacle
    from app.services.regrid_client import RegridClient
    from app.services.ingest_service import ingest_parcels_batch
    from app.services.eligibility_engine import EligibilityEngine, save_eligibility_result
    from app.services.lead_scoring import compute_lead_score, save_lead_score, load_scoring_config

    Session = get_async_session()

    async with Session() as db:
        # Load scan job
        result = await db.execute(select(ScanJob).where(ScanJob.id == scan_id))
        scan = result.scalar_one_or_none()
        if not scan:
            logger.error(f"Scan job {scan_id} not found")
            return

        scan.status = "scanning"
        await db.commit()

        regrid = RegridClient()
        engine = EligibilityEngine(scan.jurisdiction)
        scoring_config = load_scoring_config(scan.jurisdiction)

        total_parcels = 0
        eligible_count = 0

        try:
            for zip_code in (scan.zip_codes or []):
                offset_id = None
                while True:
                    # Fetch page of parcels from Regrid
                    parcels_data, next_offset = await regrid.search_by_zip(
                        zip_code, limit=100, offset_id=offset_id
                    )

                    if not parcels_data:
                        break

                    # Filter by property value range
                    filtered = []
                    for pd in parcels_data:
                        val = pd.estimated_value
                        if val is None:
                            filtered.append(pd)  # include unknowns, they'll score lower
                        elif scan.min_property_value <= val <= scan.max_property_value:
                            filtered.append(pd)

                    # Ingest into database
                    ingested = await ingest_parcels_batch(db, filtered)
                    await db.commit()

                    total_parcels += len(ingested)

                    # Run eligibility + scoring on each ingested parcel
                    for parcel in ingested:
                        # Reload relationships
                        await db.refresh(parcel, ["building_footprints", "obstacles"])

                        verdict = await engine.evaluate(
                            db, parcel, parcel.building_footprints, parcel.obstacles
                        )
                        er = await save_eligibility_result(db, parcel.id, verdict, scan.jurisdiction)

                        if verdict.is_eligible:
                            eligible_count += 1
                            obstacle_count = len(parcel.obstacles)
                            scores = compute_lead_score(parcel, er, obstacle_count, scoring_config)
                            await save_lead_score(db, parcel.id, scores)

                    await db.commit()

                    # Update progress
                    scan.total_parcels = total_parcels
                    scan.eligible_count = eligible_count
                    scan.progress_pct = min(95, total_parcels / max(1, total_parcels + 100) * 100)
                    await db.commit()

                    if not next_offset:
                        break
                    offset_id = next_offset

            scan.status = "completed"
            scan.total_parcels = total_parcels
            scan.eligible_count = eligible_count
            scan.progress_pct = 100
            from datetime import datetime
            scan.completed_at = datetime.utcnow()
            await db.commit()

            logger.info(
                f"Scan {scan_id} completed: {total_parcels} parcels, {eligible_count} eligible"
            )

        except Exception as e:
            logger.error(f"Scan {scan_id} failed: {e}", exc_info=True)
            scan.status = "failed"
            await db.commit()
            raise
        finally:
            await regrid.close()


@celery_app.task(name="app.workers.batch_scanner.run_batch_scan", bind=True)
def run_batch_scan(self, scan_id: str):
    """Entry point for Celery. Runs the async scan pipeline."""
    asyncio.run(_run_scan(scan_id))
