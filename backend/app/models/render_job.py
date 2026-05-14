import uuid
from datetime import datetime

from sqlalchemy import String, Float, ForeignKey, DateTime
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from geoalchemy2 import Geometry

from app.database import Base


class RenderJob(Base):
    __tablename__ = "render_jobs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    parcel_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("parcels.id"))
    adu_model_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("adu_models.id"))

    placement = mapped_column(Geometry("POINT", srid=4326), nullable=True)
    rotation_deg: Mapped[float] = mapped_column(Float, default=0)

    status: Mapped[str] = mapped_column(String, default="pending")
    composite_path: Mapped[str | None] = mapped_column(String)
    pdf_path: Mapped[str | None] = mapped_column(String)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
