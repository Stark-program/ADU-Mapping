import uuid
from datetime import datetime

from sqlalchemy import String, Float, Integer, Boolean, DateTime, Index, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from geoalchemy2 import Geometry

from app.database import Base


class Parcel(Base):
    __tablename__ = "parcels"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    regrid_id: Mapped[str | None] = mapped_column(String, unique=True, index=True)

    address_full: Mapped[str] = mapped_column(Text, nullable=False)
    address_street: Mapped[str | None] = mapped_column(String)
    city: Mapped[str | None] = mapped_column(String)
    state: Mapped[str] = mapped_column(String, default="CA")
    zip: Mapped[str | None] = mapped_column(String, index=True)

    lat: Mapped[float | None] = mapped_column(Float)
    lng: Mapped[float | None] = mapped_column(Float)
    parcel_boundary = mapped_column(Geometry("POLYGON", srid=4326), nullable=False)

    lot_area_sqft: Mapped[float | None] = mapped_column(Float)
    zoning_code: Mapped[str | None] = mapped_column(String)
    zoning_desc: Mapped[str | None] = mapped_column(String)
    land_use: Mapped[str | None] = mapped_column(String)

    year_built: Mapped[int | None] = mapped_column(Integer)
    living_area_sqft: Mapped[float | None] = mapped_column(Float)

    assessed_value: Mapped[float | None] = mapped_column(Float)
    estimated_value: Mapped[float | None] = mapped_column(Float, index=True)
    owner_occupied: Mapped[bool | None] = mapped_column(Boolean)
    years_owned: Mapped[int | None] = mapped_column(Integer)

    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)

    building_footprints = relationship("BuildingFootprint", back_populates="parcel", cascade="all, delete-orphan")
    obstacles = relationship("Obstacle", back_populates="parcel", cascade="all, delete-orphan")
    owner = relationship("Owner", back_populates="parcel", uselist=False, cascade="all, delete-orphan")
    eligibility_result = relationship("EligibilityResult", back_populates="parcel", uselist=False, cascade="all, delete-orphan")
    lead_score = relationship("LeadScore", back_populates="parcel", uselist=False, cascade="all, delete-orphan")

    __table_args__ = (
        Index("idx_parcels_geom", parcel_boundary, postgresql_using="gist"),
    )
