"""
Regrid API v2 client for fetching parcel data, building footprints, and owner info.

API docs: https://support.regrid.com/api/parcel-api-endpoints
"""
import logging
import random
import uuid
from dataclasses import dataclass, field
from typing import Any

import httpx
from shapely.geometry import shape, mapping, box

from app.config import get_settings

logger = logging.getLogger(__name__)

REGRID_BASE_URL = "https://app.regrid.com/api/v2"

_PLACEHOLDER_KEY = "your_regrid_api_key_here"


@dataclass
class BuildingFootprintData:
    geometry: dict
    area_sqft: float | None = None
    label: str | None = None


@dataclass
class OwnerData:
    owner_name: str | None = None
    mailing_address: str | None = None


@dataclass
class ParcelData:
    regrid_id: str
    address_full: str
    address_street: str | None = None
    city: str | None = None
    state: str = "CA"
    zip: str | None = None
    lat: float | None = None
    lng: float | None = None
    parcel_boundary: dict | None = None
    lot_area_sqft: float | None = None
    zoning_code: str | None = None
    zoning_desc: str | None = None
    land_use: str | None = None
    year_built: int | None = None
    living_area_sqft: float | None = None
    assessed_value: float | None = None
    estimated_value: float | None = None
    owner_occupied: bool | None = None
    years_owned: int | None = None
    owner: OwnerData | None = None
    building_footprints: list[BuildingFootprintData] = field(default_factory=list)


# ---- Demo / mock data generator ----

_SB_STREETS = [
    "State St", "Milpas St", "De la Vina St", "Bath St", "Chapala St",
    "Anacapa St", "Garden St", "Castillo St", "Haley St", "Gutierrez St",
    "Canon Perdido St", "Ortega St", "Sola St", "Arrellaga St", "Victoria St",
    "Anapamu St", "Figueroa St", "Micheltorena St", "Pedregosa St", "Valerio St",
    "Islay St", "Cota St", "Mason St", "Olive St", "Laguna St",
]

_SB_FIRST_NAMES = ["James", "Maria", "David", "Jennifer", "Robert", "Linda", "Carlos", "Patricia", "Michael", "Susan"]
_SB_LAST_NAMES = ["Garcia", "Martinez", "Johnson", "Smith", "Rodriguez", "Williams", "Lopez", "Brown", "Davis", "Anderson"]

_SB_ZONING = ["R-1", "R-2", "R-3", "R-4", "E-1", "E-3", "C-1", "M-1"]
_ADU_ZONES = {"R-1", "R-2", "R-3", "R-4", "E-1", "E-3"}

_SB_ZIP_CENTERS = {
    "93101": (34.4208, -119.6982),
    "93103": (34.4285, -119.7144),
    "93105": (34.4412, -119.7257),
    "93108": (34.4352, -119.6295),
    "93109": (34.4018, -119.7099),
    "93110": (34.4415, -119.7608),
    "93111": (34.4482, -119.7894),
}


def _generate_mock_parcels(zip_code: str, count: int = 15) -> list[ParcelData]:
    """Generate realistic-looking fake parcels for Santa Barbara development."""
    rng = random.Random(f"sb-{zip_code}")
    center_lat, center_lng = _SB_ZIP_CENTERS.get(zip_code, (34.42, -119.70))

    parcels = []
    for i in range(count):
        lat = center_lat + rng.uniform(-0.01, 0.01)
        lng = center_lng + rng.uniform(-0.01, 0.01)
        street_num = rng.randint(100, 4999)
        street = rng.choice(_SB_STREETS)
        address = f"{street_num} {street}"

        lot_sqft = rng.uniform(4000, 18000)
        living_sqft = rng.uniform(800, 3500)
        value = rng.uniform(600000, 4000000)
        year_built = rng.randint(1920, 2010)
        years_owned = rng.randint(0, 30)
        zone = rng.choice(_SB_ZONING)

        half_w = (lot_sqft ** 0.5 / 2) / 364000
        half_h = (lot_sqft ** 0.5 / 2) / 364000
        parcel_geom = mapping(box(lng - half_w, lat - half_h, lng + half_w, lat + half_h))

        bldg_w = half_w * rng.uniform(0.3, 0.6)
        bldg_h = half_h * rng.uniform(0.3, 0.6)
        bldg_geom = mapping(box(
            lng - bldg_w + rng.uniform(-half_w * 0.2, half_w * 0.2),
            lat - bldg_h + rng.uniform(-half_h * 0.2, half_h * 0.2),
            lng + bldg_w + rng.uniform(-half_w * 0.2, half_w * 0.2),
            lat + bldg_h + rng.uniform(-half_h * 0.2, half_h * 0.2),
        ))

        first = rng.choice(_SB_FIRST_NAMES)
        last = rng.choice(_SB_LAST_NAMES)

        parcels.append(ParcelData(
            regrid_id=str(uuid.uuid5(uuid.NAMESPACE_DNS, f"mock-{zip_code}-{i}")),
            address_full=f"{address}, Santa Barbara, CA {zip_code}",
            address_street=address,
            city="Santa Barbara",
            state="CA",
            zip=zip_code,
            lat=lat,
            lng=lng,
            parcel_boundary=parcel_geom,
            lot_area_sqft=round(lot_sqft, 1),
            zoning_code=zone,
            zoning_desc=f"{zone} - Single Family Residential" if zone.startswith("R") else f"{zone} Zone",
            land_use="Single Family Residential" if zone in _ADU_ZONES else "Commercial",
            year_built=year_built,
            living_area_sqft=round(living_sqft, 1),
            assessed_value=round(value * 0.75, 0),
            estimated_value=round(value, 0),
            owner_occupied=rng.random() > 0.3,
            years_owned=years_owned,
            owner=OwnerData(
                owner_name=f"{first} {last}",
                mailing_address=f"{rng.randint(100, 9999)} {rng.choice(_SB_STREETS)}, Santa Barbara, CA {zip_code}",
            ),
            building_footprints=[
                BuildingFootprintData(
                    geometry=bldg_geom,
                    area_sqft=round(living_sqft * rng.uniform(0.8, 1.2), 1),
                    label="residential",
                )
            ],
        ))

    return parcels


class RegridClient:
    def __init__(self, api_key: str | None = None):
        settings = get_settings()
        self.api_key = api_key or settings.regrid_api_key
        self.demo_mode = not self.api_key or self.api_key == _PLACEHOLDER_KEY
        self.client: httpx.AsyncClient | None = None
        if not self.demo_mode:
            self.client = httpx.AsyncClient(
                base_url=REGRID_BASE_URL,
                timeout=30.0,
                headers={"Accept": "application/json"},
            )

        if self.demo_mode:
            logger.info("RegridClient running in DEMO mode (no API key configured)")

    async def close(self):
        if self.client:
            await self.client.aclose()

    async def _request(self, method: str, endpoint: str, **kwargs) -> dict:
        params = kwargs.pop("params", {})
        params["token"] = self.api_key
        params["return_matched_buildings"] = "true"
        params["return_custom"] = "true"

        resp = await self.client.request(method, endpoint, params=params, **kwargs)
        resp.raise_for_status()
        return resp.json()

    async def search_by_zip(
        self, zip_code: str, limit: int = 100, offset_id: str | None = None
    ) -> tuple[list[ParcelData], str | None]:
        """
        Search parcels by zip code. Returns (parcels, next_offset_id).
        next_offset_id is None when there are no more pages.
        """
        if self.demo_mode:
            if offset_id:
                return [], None
            mock = _generate_mock_parcels(zip_code, count=min(limit, 15))
            logger.info(f"[DEMO] Generated {len(mock)} mock parcels for zip {zip_code}")
            return mock, None

        params: dict[str, Any] = {
            "fields[szip][eq]": zip_code,
            "limit": str(limit),
            "return_geometry": "true",
            "return_count": "true",
        }
        if offset_id:
            params["offset_id"] = offset_id

        data = await self._request("GET", "/parcels/query", params=params)
        return self._parse_response(data)

    async def search_by_address(self, address: str) -> list[ParcelData]:
        """Search for parcels matching an address string."""
        params = {
            "query": address,
            "limit": "5",
            "return_geometry": "true",
        }
        data = await self._request("GET", "/parcels/typeahead", params=params)
        parcels, _ = self._parse_response(data)
        return parcels

    async def get_parcel(self, ll_uuid: str) -> ParcelData | None:
        """Fetch a single parcel by its Regrid UUID."""
        data = await self._request("GET", f"/parcels/{ll_uuid}")
        parcels, _ = self._parse_response(data)
        return parcels[0] if parcels else None

    def _parse_response(self, data: dict) -> tuple[list[ParcelData], str | None]:
        parcels_fc = data.get("parcels", {})
        features = parcels_fc.get("features", [])
        buildings_fc = data.get("buildings", {})
        building_features = buildings_fc.get("features", [])

        # Index buildings by parcel ll_uuid
        buildings_by_parcel: dict[str, list[BuildingFootprintData]] = {}
        for bf in building_features:
            bp = bf.get("properties", {})
            ll_uuids = bp.get("ll_uuids", [])
            geom = bf.get("geometry")
            area = self._safe_float(bp.get("area_sqft"))
            label = bp.get("building_type", "unknown")

            bfp = BuildingFootprintData(geometry=geom, area_sqft=area, label=label)
            for uuid in ll_uuids:
                buildings_by_parcel.setdefault(uuid, []).append(bfp)

        parcels = []
        for feature in features:
            props = feature.get("properties", {})
            fields = props.get("fields", {})
            ll_uuid = props.get("ll_uuid", "")
            geom = feature.get("geometry")

            # Compute centroid for lat/lng
            lat, lng = None, None
            if geom:
                try:
                    s = shape(geom)
                    centroid = s.centroid
                    lat, lng = centroid.y, centroid.x
                except Exception:
                    pass

            owner = OwnerData(
                owner_name=fields.get("owner") or fields.get("ownername"),
                mailing_address=self._build_mailing_address(fields),
            )

            # Determine owner-occupied by comparing site address to mailing address
            site_addr = (fields.get("address") or "").lower().strip()
            mail_addr = (fields.get("mail_addrs") or fields.get("mailadd") or "").lower().strip()
            owner_occupied = None
            if site_addr and mail_addr:
                owner_occupied = site_addr in mail_addr or mail_addr in site_addr

            # Estimate years owned from sale date
            years_owned = self._calc_years_owned(fields.get("saledate") or fields.get("sale_date"))

            parcel = ParcelData(
                regrid_id=ll_uuid,
                address_full=props.get("headline", fields.get("address", "")),
                address_street=fields.get("address"),
                city=fields.get("scity") or fields.get("situ_city"),
                state=fields.get("sstate") or fields.get("state2") or "CA",
                zip=fields.get("szip") or fields.get("situ_zip"),
                lat=lat,
                lng=lng,
                parcel_boundary=geom,
                lot_area_sqft=self._safe_float(fields.get("ll_gisacre", 0)) * 43560
                if fields.get("ll_gisacre")
                else self._safe_float(fields.get("lotsize_sf") or fields.get("gisacre", 0) * 43560 if fields.get("gisacre") else fields.get("lot_area")),
                zoning_code=fields.get("zoning") or fields.get("zoning_code"),
                zoning_desc=fields.get("zoning_description") or fields.get("zoning_desc"),
                land_use=fields.get("usecode") or fields.get("landuse"),
                year_built=self._safe_int(fields.get("yearbuilt") or fields.get("year_built")),
                living_area_sqft=self._safe_float(fields.get("ll_bldg_footprint_sqft") or fields.get("living_area") or fields.get("sqft")),
                assessed_value=self._safe_float(fields.get("assessed_value") or fields.get("assdtotal")),
                estimated_value=self._safe_float(fields.get("market_value") or fields.get("mktval") or fields.get("saleprice")),
                owner_occupied=owner_occupied,
                years_owned=years_owned,
                owner=owner,
                building_footprints=buildings_by_parcel.get(ll_uuid, []),
            )
            parcels.append(parcel)

        # Pagination: use the last feature's id as offset_id
        next_offset = None
        if features:
            last_id = features[-1].get("id")
            if last_id is not None and len(features) >= 100:
                next_offset = str(last_id)

        return parcels, next_offset

    def _build_mailing_address(self, fields: dict) -> str | None:
        parts = [
            fields.get("mail_addrs") or fields.get("mailadd") or "",
            fields.get("mail_city") or "",
            fields.get("mail_state2") or "",
            fields.get("mail_zip") or "",
        ]
        addr = ", ".join(p for p in parts if p)
        return addr or None

    def _calc_years_owned(self, sale_date: str | None) -> int | None:
        if not sale_date:
            return None
        try:
            from datetime import datetime
            year = int(sale_date[:4])
            return max(0, datetime.now().year - year)
        except (ValueError, IndexError):
            return None

    @staticmethod
    def _safe_float(val) -> float | None:
        if val is None:
            return None
        try:
            return float(val)
        except (ValueError, TypeError):
            return None

    @staticmethod
    def _safe_int(val) -> int | None:
        if val is None:
            return None
        try:
            return int(float(val))
        except (ValueError, TypeError):
            return None
