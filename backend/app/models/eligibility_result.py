import uuid
from datetime import datetime

from sqlalchemy import String, Float, Boolean, ForeignKey, DateTime, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from geoalchemy2 import Geometry

from app.database import Base


class EligibilityResult(Base):
    __tablename__ = "eligibility_results"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    parcel_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("parcels.id", ondelete="CASCADE"), index=True)
    jurisdiction: Mapped[str] = mapped_column(String, nullable=False, default="santa_barbara")

    is_eligible: Mapped[bool] = mapped_column(Boolean, nullable=False)
    verdict_summary: Mapped[str | None] = mapped_column(Text)
    rules_applied = mapped_column(JSONB)

    buildable_area = mapped_column(Geometry("POLYGON", srid=4326), nullable=True)
    buildable_area_sqft: Mapped[float | None] = mapped_column(Float)
    max_adu_sqft: Mapped[float | None] = mapped_column(Float)

    setbacks_used = mapped_column(JSONB)
    obstacle_flags = mapped_column(JSONB)
    needs_manual_review: Mapped[bool] = mapped_column(Boolean, default=False)

    analyzed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)

    parcel = relationship("Parcel", back_populates="eligibility_result")

    __table_args__ = (
        UniqueConstraint("parcel_id", "jurisdiction", name="uq_eligibility_parcel_jurisdiction"),
    )
