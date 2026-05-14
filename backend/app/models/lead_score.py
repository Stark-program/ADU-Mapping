import uuid
from datetime import datetime

from sqlalchemy import Float, ForeignKey, DateTime, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class LeadScore(Base):
    __tablename__ = "lead_scores"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    parcel_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("parcels.id", ondelete="CASCADE"), unique=True, index=True)

    total_score: Mapped[float] = mapped_column(Float, nullable=False)
    score_breakdown = mapped_column(JSONB, nullable=False)

    value_score: Mapped[float | None] = mapped_column(Float)
    equity_score: Mapped[float | None] = mapped_column(Float)
    buildable_score: Mapped[float | None] = mapped_column(Float)
    lot_score: Mapped[float | None] = mapped_column(Float)
    obstacle_score: Mapped[float | None] = mapped_column(Float)
    occupancy_score: Mapped[float | None] = mapped_column(Float)

    scored_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)

    parcel = relationship("Parcel", back_populates="lead_score")

    __table_args__ = (
        Index("idx_lead_scores_total", "total_score", postgresql_using="btree"),
    )
