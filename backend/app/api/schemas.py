from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field


# --- Scans ---

class ScanCreate(BaseModel):
    zip_codes: list[str]
    jurisdiction: str = "santa_barbara"
    min_property_value: float = 800000
    max_property_value: float = 3000000
    min_lead_score: float = 50
    name: str | None = None


class ScanResponse(BaseModel):
    id: UUID
    name: str | None
    zip_codes: list[str] | None
    jurisdiction: str
    min_property_value: float
    max_property_value: float
    status: str
    total_parcels: int
    eligible_count: int
    progress_pct: float
    created_at: datetime
    completed_at: datetime | None

    model_config = {"from_attributes": True}


class ScanExportParams(BaseModel):
    format: str = "csv"
    min_score: float = 0


# --- Properties ---

class PropertySummary(BaseModel):
    id: UUID
    address_full: str
    city: str | None
    zip: str | None
    lot_area_sqft: float | None
    estimated_value: float | None
    zoning_code: str | None
    is_eligible: bool | None = None
    buildable_area_sqft: float | None = None
    lead_score: float | None = None
    needs_manual_review: bool | None = None
    owner_name: str | None = None
    phone: str | None = None
    email: str | None = None

    model_config = {"from_attributes": True}


class PropertyListResponse(BaseModel):
    items: list[PropertySummary]
    total: int
    page: int
    per_page: int


class OwnerInfo(BaseModel):
    owner_name: str | None
    mailing_address: str | None
    phone: str | None
    email: str | None
    source: str | None


class ObstacleInfo(BaseModel):
    id: UUID
    type: str
    area_sqft: float | None
    source: str
    confidence: float
    notes: str | None


class FootprintInfo(BaseModel):
    id: UUID
    area_sqft: float | None
    source: str
    label: str | None


class PropertyDetailResponse(BaseModel):
    id: UUID
    address_full: str
    address_street: str | None
    city: str | None
    state: str
    zip: str | None
    lat: float | None
    lng: float | None
    lot_area_sqft: float | None
    zoning_code: str | None
    zoning_desc: str | None
    land_use: str | None
    year_built: int | None
    living_area_sqft: float | None
    assessed_value: float | None
    estimated_value: float | None
    owner_occupied: bool | None
    years_owned: int | None

    owner: OwnerInfo | None = None
    building_footprints: list[FootprintInfo] = []
    obstacles: list[ObstacleInfo] = []
    eligibility: "EligibilityDetailResponse | None" = None
    lead_score: float | None = None

    model_config = {"from_attributes": True}


class RuleResult(BaseModel):
    rule_id: str
    description: str
    passed: bool
    detail: str | None = None


class EligibilityDetailResponse(BaseModel):
    is_eligible: bool
    verdict_summary: str | None
    rules_applied: list[RuleResult] | None = None
    buildable_area_sqft: float | None
    max_adu_sqft: float | None
    setbacks_used: dict | None = None
    obstacle_flags: list[dict] | None = None
    needs_manual_review: bool
    analyzed_at: datetime

    model_config = {"from_attributes": True}


# --- Renders ---

class PlacementOverride(BaseModel):
    lat: float
    lng: float


class RenderCreate(BaseModel):
    parcel_id: UUID
    adu_model_id: UUID
    placement_override: PlacementOverride | None = None
    rotation_deg: float = 0


class RenderResponse(BaseModel):
    id: UUID
    status: str
    composite_url: str | None = None
    pdf_url: str | None = None
    created_at: datetime
    completed_at: datetime | None = None

    model_config = {"from_attributes": True}
