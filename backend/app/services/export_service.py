import csv
import io
import json
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from fastapi import HTTPException
from fastapi.responses import StreamingResponse, JSONResponse

from app.models.parcel import Parcel
from app.models.eligibility_result import EligibilityResult
from app.models.lead_score import LeadScore
from app.models.scan_job import ScanJob


async def export_leads(
    db: AsyncSession,
    scan_id: UUID,
    format: str,
    min_score: float,
) -> StreamingResponse | JSONResponse:
    scan_result = await db.execute(select(ScanJob).where(ScanJob.id == scan_id))
    scan = scan_result.scalar_one_or_none()
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")

    query = (
        select(Parcel)
        .join(EligibilityResult, Parcel.id == EligibilityResult.parcel_id)
        .join(LeadScore, Parcel.id == LeadScore.parcel_id)
        .where(EligibilityResult.is_eligible == True)
        .where(Parcel.zip.in_(scan.zip_codes or []))
        .options(
            selectinload(Parcel.owner),
            selectinload(Parcel.eligibility_result),
            selectinload(Parcel.lead_score),
        )
    )
    if min_score > 0:
        query = query.where(LeadScore.total_score >= min_score)
    query = query.order_by(LeadScore.total_score.desc())

    result = await db.execute(query)
    parcels = result.scalars().unique().all()

    rows = []
    for p in parcels:
        rows.append({
            "address": p.address_full,
            "city": p.city,
            "zip": p.zip,
            "estimated_value": p.estimated_value,
            "lot_sqft": p.lot_area_sqft,
            "buildable_sqft": p.eligibility_result.buildable_area_sqft if p.eligibility_result else None,
            "max_adu_sqft": p.eligibility_result.max_adu_sqft if p.eligibility_result else None,
            "lead_score": p.lead_score.total_score if p.lead_score else None,
            "owner_name": p.owner.owner_name if p.owner else None,
            "phone": p.owner.phone if p.owner else None,
            "email": p.owner.email if p.owner else None,
            "needs_review": p.eligibility_result.needs_manual_review if p.eligibility_result else None,
            "eligibility_notes": p.eligibility_result.verdict_summary if p.eligibility_result else None,
        })

    if format == "json":
        return JSONResponse(content={"leads": rows, "count": len(rows)})

    output = io.StringIO()
    if rows:
        writer = csv.DictWriter(output, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=adu_leads_{scan_id}.csv"},
    )
