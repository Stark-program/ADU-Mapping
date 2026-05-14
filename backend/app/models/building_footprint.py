import uuid

from sqlalchemy import String, Float, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from geoalchemy2 import Geometry

from app.database import Base


class BuildingFootprint(Base):
    __tablename__ = "building_footprints"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    parcel_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("parcels.id", ondelete="CASCADE"), index=True)

    footprint = mapped_column(Geometry("POLYGON", srid=4326), nullable=False)
    area_sqft: Mapped[float | None] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String, default="regrid")
    label: Mapped[str | None] = mapped_column(String)

    parcel = relationship("Parcel", back_populates="building_footprints")
