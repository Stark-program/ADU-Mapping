"""
In-process scan pipeline (no Celery dependency).
Fetch parcels -> filter by value -> eligibility -> score -> update DB.
"""
import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from app.config import get_settings
from app.models.scan_job import ScanJob

logger = logging.getLogger(__name__)


def _get_session_factory():
    settings = get_settings()
    engine = create_async_engine(settings.database_url, echo=False)
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def run_scan_pipeline(scan_id: str):
    from app.services.regrid_client import RegridClient
    from app.services.ingest_service import ingest_parcels_batch
    from app.services.eligibility_engine import EligibilityEngine, save_eligibility_result
    from app.services.lead_scoring import compute_lead_score, save_lead_score, load_scoring_config

    Session = _get_session_factory()

    async with Session() as db:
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
                    parcels_data, next_offset = await regrid.search_by_zip(
                        zip_code, limit=100, offset_id=offset_id
                    )

                    if not parcels_data:
                        break

                    filtered = []
                    for pd in parcels_data:
                        val = pd.estimated_value
                        if val is None:
                            filtered.append(pd)
                        elif scan.min_property_value <= val <= scan.max_property_value:
                            filtered.append(pd)

                    ingested = await ingest_parcels_batch(db, filtered)
                    await db.commit()

                    total_parcels += len(ingested)

                    for parcel in ingested:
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

                    scan.total_parcels = total_parcels
                    scan.eligible_count = eligible_count
                    scan.progress_pct = min(95.0, total_parcels / max(1, total_parcels + 100) * 100)
                    await db.commit()

                    if not next_offset:
                        break
                    offset_id = next_offset

            scan.status = "completed"
            scan.total_parcels = total_parcels
            scan.eligible_count = eligible_count
            scan.progress_pct = 100.0
            scan.completed_at = datetime.utcnow()
            await db.commit()

            logger.info(f"Scan {scan_id} completed: {total_parcels} parcels, {eligible_count} eligible")

        except Exception as e:
            logger.error(f"Scan {scan_id} failed: {e}", exc_info=True)
            scan.status = "failed"
            await db.commit()
        finally:
            await regrid.close()
