import uuid
from datetime import datetime

from sqlalchemy import String, Float, Integer, DateTime, Text
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from sqlalchemy.orm import Mapped, mapped_column
from geoalchemy2 import Geometry

from app.database import Base


class ScanJob(Base):
    __tablename__ = "scan_jobs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str | None] = mapped_column(Text)

    scan_area = mapped_column(Geometry("POLYGON", srid=4326), nullable=True)
    zip_codes = mapped_column(ARRAY(String), nullable=True)
    jurisdiction: Mapped[str] = mapped_column(String, default="santa_barbara")

    min_property_value: Mapped[float] = mapped_column(Float, default=800000)
    max_property_value: Mapped[float] = mapped_column(Float, default=3000000)

    status: Mapped[str] = mapped_column(String, default="pending")
    total_parcels: Mapped[int] = mapped_column(Integer, default=0)
    eligible_count: Mapped[int] = mapped_column(Integer, default=0)
    progress_pct: Mapped[float] = mapped_column(Float, default=0)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
