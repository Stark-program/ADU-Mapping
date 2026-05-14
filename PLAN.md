# ADU Marketing Tool -- Implementation Plan

## Target

- **Jurisdiction:** Santa Barbara (city + county)
- **User:** ADU contractors doing outbound marketing to homeowners
- **Core workflow:** Tool automatically scans a target area, finds ADU-eligible properties, and produces a lead list with owner contact info + satellite composite images showing where an ADU could go. Contractor uses these for digital outreach (email, text, social) and in-person pitch decks.

---

## Tech Stack

- **Frontend:** Next.js 14+ (App Router) + React + Mapbox GL JS
- **Backend:** Python (FastAPI)
- **Database:** PostgreSQL 16 + PostGIS 3.4
- **Task queue:** Celery + Redis (for batch scanning jobs) -- *MVP uses in-process async tasks*
- **Parcel data:** [Regrid API](https://regrid.com/) (parcel boundaries, zoning, building footprints, owner name/mailing address)
- **Owner contact enrichment:** [BatchSkipTracing](https://batchskiptracing.com/) or [PropStream](https://www.propstream.com/) (phone + email from name/address)
- **Imagery:** [Mapbox Static Images API](https://docs.mapbox.com/api/maps/static-images/) (permissive ToS, free tier)
- **Image compositing:** Pillow (Python)
- **3D rendering (future):** Blender headless via Python scripting
- **Monorepo:** `frontend/` + `backend/` + `docker-compose.yml`

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  Next.js Frontend                                           │
│  ┌────────────┐ ┌──────────────┐ ┌────────────────────────┐ │
│  │ Map View   │ │ Property     │ │ ADU Composite Preview  │ │
│  │ (eligible  │ │ Detail +     │ │ + Lead List Export     │ │
│  │ properties)│ │ Overlays     │ │                        │ │
│  └─────┬──────┘ └──────┬───────┘ └───────────┬────────────┘ │
└────────┼───────────────┼─────────────────────┼──────────────┘
         │               │                     │
         ▼               ▼                     ▼
┌─────────────────────────────────────────────────────────────┐
│  FastAPI Backend                                            │
│  POST /api/scans         GET /api/properties                │
│  GET /api/scans/:id      GET /api/properties/:id            │
│  GET /api/scans/:id/exp  GET /api/properties/:id/eligibility│
│                          GET /api/properties/:id/imagery    │
│                          POST /api/properties/:id/render    │
│                          GET /api/renders/:id               │
└──────┬──────────────────────────────────────┬───────────────┘
       │                                      │
       ▼                                      ▼
┌──────────────────┐  ┌──────────────────────────────────────┐
│  Background Tasks │  │  External Services                   │
│  - Batch Scanner  │  │  - Regrid API (parcel data)          │
│  - Contact Enrich │  │  - Skip Trace (phone/email)          │
│  - Image Renderer │  │  - Mapbox Static (satellite imagery) │
└──────┬───────────┘  └──────────────────────────────────────┘
       │
       ▼
┌──────────────────────────────────────┐
│  Data Layer                          │
│  PostgreSQL + PostGIS  |  Redis      │
│  File Storage (images)               │
└──────────────────────────────────────┘
```

---

## Database Schema

```sql
-- Core parcel/property data (cached from Regrid)
CREATE TABLE parcels (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    regrid_id       TEXT UNIQUE,
    address_full    TEXT NOT NULL,
    address_street  TEXT,
    city            TEXT,
    state           TEXT DEFAULT 'CA',
    zip             TEXT,
    lat             DOUBLE PRECISION,
    lng             DOUBLE PRECISION,
    parcel_boundary GEOMETRY(Polygon, 4326) NOT NULL,
    lot_area_sqft   DOUBLE PRECISION,
    zoning_code     TEXT,
    zoning_desc     TEXT,
    land_use        TEXT,
    year_built      INTEGER,
    living_area_sqft DOUBLE PRECISION,
    assessed_value  DOUBLE PRECISION,    -- from county assessor via Regrid
    estimated_value DOUBLE PRECISION,    -- estimated market value (Regrid/ATTOM)
    owner_occupied  BOOLEAN,             -- owner-occupied vs investor-owned
    years_owned     INTEGER,             -- years current owner has held the property
    fetched_at      TIMESTAMPTZ DEFAULT now()
);
CREATE INDEX idx_parcels_geom ON parcels USING GIST (parcel_boundary);
CREATE INDEX idx_parcels_zip ON parcels (zip);
CREATE INDEX idx_parcels_value ON parcels (estimated_value);

-- Building footprints on a parcel (primary dwelling, garage, shed, etc.)
CREATE TABLE building_footprints (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    parcel_id   UUID REFERENCES parcels(id) ON DELETE CASCADE,
    footprint   GEOMETRY(Polygon, 4326) NOT NULL,
    area_sqft   DOUBLE PRECISION,
    source      TEXT DEFAULT 'regrid',  -- regrid, microsoft, manual
    label       TEXT  -- 'primary_dwelling', 'garage', 'shed', 'unknown'
);
CREATE INDEX idx_footprints_parcel ON building_footprints (parcel_id);

-- Known obstacles that reduce buildable area
CREATE TABLE obstacles (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    parcel_id   UUID REFERENCES parcels(id) ON DELETE CASCADE,
    geometry    GEOMETRY(Polygon, 4326) NOT NULL,
    area_sqft   DOUBLE PRECISION,
    type        TEXT NOT NULL,  -- 'pool', 'tree_canopy', 'easement', 'driveway', 'retaining_wall'
    source      TEXT DEFAULT 'detected',  -- 'detected', 'osm', 'manual', 'satellite_ml'
    confidence  DOUBLE PRECISION DEFAULT 1.0,
    notes       TEXT
);
CREATE INDEX idx_obstacles_parcel ON obstacles (parcel_id);

-- Property owner info
CREATE TABLE owners (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    parcel_id       UUID REFERENCES parcels(id) ON DELETE CASCADE,
    owner_name      TEXT,
    mailing_address TEXT,
    phone           TEXT,       -- from skip tracing
    email           TEXT,       -- from skip tracing
    source          TEXT,       -- 'regrid', 'skip_trace'
    enriched_at     TIMESTAMPTZ
);
CREATE INDEX idx_owners_parcel ON owners (parcel_id);

-- Eligibility analysis results
CREATE TABLE eligibility_results (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    parcel_id           UUID REFERENCES parcels(id) ON DELETE CASCADE,
    jurisdiction        TEXT NOT NULL DEFAULT 'santa_barbara',
    is_eligible         BOOLEAN NOT NULL,
    verdict_summary     TEXT,
    rules_applied       JSONB,      -- array of {rule, passed, detail}
    buildable_area      GEOMETRY(Polygon, 4326),
    buildable_area_sqft DOUBLE PRECISION,
    max_adu_sqft        DOUBLE PRECISION,
    setbacks_used       JSONB,      -- {front: 10, back: 4, left: 4, right: 4}
    obstacle_flags      JSONB,
    needs_manual_review BOOLEAN DEFAULT false,
    analyzed_at         TIMESTAMPTZ DEFAULT now(),
    UNIQUE(parcel_id, jurisdiction)
);

-- ADU model templates
CREATE TABLE adu_models (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name        TEXT NOT NULL,       -- "400 sqft Studio"
    sqft        DOUBLE PRECISION,
    width_ft    DOUBLE PRECISION,
    depth_ft    DOUBLE PRECISION,
    bedrooms    INTEGER,
    bathrooms   INTEGER,
    sprite_path TEXT,               -- path to top-down PNG sprite
    model_path  TEXT,               -- path to 3D model file (future)
    active      BOOLEAN DEFAULT true
);

-- Render jobs and outputs
CREATE TABLE render_jobs (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    parcel_id       UUID REFERENCES parcels(id),
    adu_model_id    UUID REFERENCES adu_models(id),
    placement       GEOMETRY(Point, 4326),
    rotation_deg    DOUBLE PRECISION DEFAULT 0,
    status          TEXT DEFAULT 'pending',
    composite_path  TEXT,
    pdf_path        TEXT,
    created_at      TIMESTAMPTZ DEFAULT now(),
    completed_at    TIMESTAMPTZ
);

-- Lead scores (composite ranking for each eligible property)
CREATE TABLE lead_scores (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    parcel_id       UUID REFERENCES parcels(id) ON DELETE CASCADE UNIQUE,
    total_score     DOUBLE PRECISION NOT NULL,  -- 0-100, higher = better lead
    score_breakdown JSONB NOT NULL,
    value_score     DOUBLE PRECISION,
    equity_score    DOUBLE PRECISION,
    buildable_score DOUBLE PRECISION,
    lot_score       DOUBLE PRECISION,
    obstacle_score  DOUBLE PRECISION,
    occupancy_score DOUBLE PRECISION,
    scored_at       TIMESTAMPTZ DEFAULT now()
);
CREATE INDEX idx_lead_scores_total ON lead_scores (total_score DESC);

-- Batch scan jobs
CREATE TABLE scan_jobs (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            TEXT,
    scan_area       GEOMETRY(Polygon, 4326),
    zip_codes       TEXT[],
    jurisdiction    TEXT DEFAULT 'santa_barbara',
    min_property_value DOUBLE PRECISION DEFAULT 800000,
    max_property_value DOUBLE PRECISION DEFAULT 3000000,
    status          TEXT DEFAULT 'pending',
    total_parcels   INTEGER DEFAULT 0,
    eligible_count  INTEGER DEFAULT 0,
    progress_pct    DOUBLE PRECISION DEFAULT 0,
    created_at      TIMESTAMPTZ DEFAULT now(),
    completed_at    TIMESTAMPTZ
);
```

---

## API Design

### Scan Management (batch discovery)

- **`POST /api/scans`** -- Start a new batch scan
  - Body: `{ zip_codes: ["93101","93103"], jurisdiction: "santa_barbara", min_property_value: 800000, max_property_value: 3000000 }`
  - Response: `{ scan_id, status: "pending", estimated_parcels }`
  - Kicks off pipeline: fetch parcels -> filter by value range -> run eligibility -> compute lead scores -> enrich owner contacts (for top leads)

- **`GET /api/scans`** -- List all scans (most recent first)

- **`GET /api/scans/:id`** -- Check scan progress
  - Response: `{ scan_id, status, total_parcels, eligible_count, progress_pct }`

- **`GET /api/scans/:id/export`** -- Export eligible leads
  - Query params: `?format=csv|json&min_score=60&sort=lead_score`
  - Response: CSV or JSON with: address, owner_name, phone, email, estimated_value, lot_sqft, buildable_sqft, max_adu_sqft, lead_score, eligibility_notes

### Properties

- **`GET /api/properties`** -- List properties (with filters)
  - Query params: `?scan_id=...&eligible=true&min_buildable_sqft=400&min_value=800000&max_value=3000000&min_score=50&sort=lead_score&page=1&per_page=50`
  - Response: paginated list of properties with summary eligibility info + lead score

- **`GET /api/properties/:id`** -- Full property detail
  - Response: parcel data, building footprints, obstacles, owner info, eligibility result, buildable area GeoJSON

- **`GET /api/properties/:id/eligibility`** -- Eligibility detail
  - Response: rules applied, verdict, buildable area polygon, obstacle flags, manual review flag

### Imagery + Rendering

- **`GET /api/properties/:id/imagery`** -- Get satellite image with overlays
  - Query params: `?overlays=parcel,setbacks,buildable_area,obstacles&width=800&height=600`
  - Response: PNG image with requested overlays composited on

- **`POST /api/properties/:id/render`** -- Generate ADU composite
  - Body: `{ adu_model_id, placement_override: {lat, lng}, rotation_deg }`
  - Response: `{ render_job_id, status: "processing" }`

- **`GET /api/renders/:id`** -- Get render result
  - Response: `{ status, composite_image_url, pdf_url }`

---

## Phase 1: Foundation + Batch Discovery (Weeks 1-3)

**Deliverable:** Contractor kicks off a scan of Santa Barbara zip codes. Tool pages through Regrid, evaluates every parcel, and produces a CSV of ADU-eligible properties with owner name, mailing address, phone, and email.

### 1a. Project scaffolding (Week 1, first half)
- Initialize monorepo: `frontend/` (Next.js App Router) + `backend/` (FastAPI + SQLAlchemy + Alembic) + `docker-compose.yml` (PostgreSQL+PostGIS, Redis)
- Set up Alembic migrations, create all tables from schema above
- Basic health check endpoints, CORS config, env var management

### 1b. Regrid integration + data ingest (Week 1, second half)
- Build `RegridClient` service class: search parcels by zip code or bounding box, fetch individual parcel detail
- Map Regrid response fields to `parcels` + `building_footprints` + `owners` tables
- Handle pagination (Regrid returns pages of ~100 parcels)
- Cache all fetched data in PostGIS to avoid redundant API calls

### 1c. Eligibility rules engine (Week 2, first half)
- Create `backend/rules/santa_barbara.json` config file encoding ADU rules:

```json
{
  "jurisdiction": "santa_barbara",
  "rules": [
    {
      "id": "has_primary_dwelling",
      "description": "Lot must have an existing dwelling",
      "condition": "building_footprints.count > 0"
    },
    {
      "id": "zoning_allows_adu",
      "description": "Zoning must be residential",
      "condition": "zoning_code IN ['R-1', 'R-2', 'RS', 'RM']"
    },
    {
      "id": "min_lot_size",
      "description": "No minimum lot size for ADU per CA state law",
      "condition": "lot_area_sqft >= 0"
    },
    {
      "id": "max_adu_size",
      "value": 1200,
      "description": "Detached ADU max 1,200 sqft",
      "formula": "min(1200, living_area_sqft * 0.5)"
    },
    {
      "id": "setbacks",
      "values": { "front": 10, "back": 4, "left": 4, "right": 4 },
      "description": "4ft side/rear setbacks for detached ADU"
    }
  ]
}
```

- Build `EligibilityEngine` class: loads rules config, evaluates each rule against parcel data, returns structured verdict
- Compute buildable area via PostGIS: `ST_Buffer` for setbacks, `ST_Difference` for building footprints

### 1d. Obstacle awareness (Week 2, second half)
- **Building footprints:** Already subtracted from buildable area via Regrid data
- **Known obstacles from Regrid:** Some parcels include pool/accessory structure data -- store in `obstacles` table
- **Microsoft Building Footprints** (free dataset): cross-reference to catch structures Regrid misses -- store as additional `building_footprints` entries
- **Heuristic flags:** If the remaining buildable area is oddly shaped or fragmented after subtracting known structures, set `needs_manual_review = true` and add an obstacle flag: "Irregular buildable area -- verify satellite image for unlisted obstacles (pools, mature trees, slopes)"
- **Future upgrade path:** satellite image ML classification to detect pools, driveways, tree canopy from the aerial imagery. Not in MVP.

### 1e. Batch scanner + value filter + lead scoring + contact enrichment (Week 3)
- Build `BatchScanWorker`:
  1. Accept zip codes or bounding box + value range ($800K-$3M default)
  2. Page through Regrid for all parcels in area
  3. Filter out parcels where `estimated_value` is outside the configured range
  4. For each remaining parcel: store data, run eligibility, compute buildable area, flag obstacles
  5. Track progress in `scan_jobs` table
- Build `LeadScoringService`:
  1. For all eligible parcels, compute composite lead score (0-100) using the 6 weighted factors
  2. Store scores + breakdown in `lead_scores` table
  3. Rank results by score
- Build `ContactEnrichWorker`:
  1. For eligible parcels above the minimum score threshold (default: 50), take owner name + mailing address from Regrid
  2. Send batch to skip-tracing service (BatchSkipTracing API or CSV upload/download)
  3. Store returned phone + email in `owners` table
  4. Only enriches top leads to control skip-tracing costs
- Build `GET /api/scans/:id/export` endpoint: CSV export with all lead columns including lead score, sorted by score descending

### 1f. Minimal frontend (Week 3, parallel)
- "New Scan" page: enter zip codes, set value range ($800K-$3M default) + minimum lead score (default: 50), kick off scan, show progress bar
- "Scan Results" page: table of eligible properties sorted by lead score, columns: lead score, address, estimated value, owner name, phone, email, lot sqft, buildable sqft, obstacle flags
- Inline filters: value range slider, min score slider, toggle "needs manual review"
- CSV download button (respects current filters)
- Basic Mapbox map showing eligible property pins, color-coded by lead score (green = 80+, yellow = 50-79, red = <50)

---

## Phase 2: Satellite Imagery + Visual Overlays (Weeks 4-5)

**Deliverable:** Contractor clicks a property and sees a satellite image with the parcel boundary, setback lines, buildable area, and detected obstacles overlaid. This is the "here's where your ADU could go" view.

### Tasks
- Build `ImageryService`: fetch Mapbox Static Images API satellite tile centered on property at zoom 19-20 (best resolution)
- Build overlay compositing (Pillow):
  - Convert GeoJSON polygons (parcel, setbacks, buildable area, obstacles) to pixel coordinates on the image
  - Draw parcel boundary (solid white/yellow line)
  - Draw setback lines (dashed red)
  - Fill buildable area (semi-transparent green)
  - Mark obstacles (semi-transparent red with label)
- Cache imagery in file storage (local disk for dev, S3 for prod)
- Frontend property detail page: satellite image with toggleable overlays, lot stats panel, eligibility verdict panel, owner info panel
- Interactive Mapbox GL map on the detail page with the same overlays rendered as vector layers (for zooming/panning)

---

## Phase 3: 2D ADU Composite + Contractor Output (Weeks 6-7)

**Deliverable:** Contractor selects an ADU model, sees it placed on the satellite image, and downloads a polished composite image or PDF for their pitch deck / digital outreach.

### Tasks
- Create ADU sprite library (top-down PNGs with transparency + shadow):
  - 400 sqft studio (20x20ft footprint)
  - 600 sqft 1BR (20x30ft)
  - 800 sqft 2BR (20x40ft)
- Build `PlacementEngine`:
  - Find largest inscribed rectangle within the buildable area polygon
  - Select best-fit ADU model that fits
  - Scale sprite to match image resolution (pixels per foot based on zoom level + lat)
  - Composite sprite onto satellite image with drop shadow and subtle ground blending
- Build `RenderEndpoint` (`POST /api/properties/:id/render`):
  - Input: ADU model selection, optional placement/rotation override
  - Output: render job ID (async)
  - Worker generates composite image, stores to file storage
- Frontend render page:
  - ADU model selector (dropdown with previews)
  - Live preview of composite
  - Manual placement adjustment (click to reposition on map)
  - Download buttons: PNG, PDF
- PDF generation (ReportLab or WeasyPrint):
  - One-page layout: satellite composite hero image, property address, ADU specs (sqft, beds, baths), lot stats, contractor logo/branding area
  - Suitable for attaching to emails or printing for pitch meetings

---

## Phase 4 (Future): 3D Rendering Upgrade

When the 2D pipeline is proven and generating leads:

- Build 3-5 ADU models in Blender (matching the 400/600/800 sqft templates)
- Script Blender headless rendering: for each property, set camera to top-down-angled view matching satellite perspective, render with matched lighting
- Replace 2D sprites with Blender pre-rendered images in the compositing pipeline
- Optional: integrate Nearmap or EagleView oblique imagery for angled views that show the ADU from a more natural perspective
- Optional: Three.js interactive viewer for real-time 3D placement

---

## Obstacle Handling -- How It Works

```
Parcel Boundary Polygon
  │
  ▼
ST_Buffer(parcel, -setbacks)
  │
  ▼
ST_Difference(buffered, building_footprints)
  │
  ▼
ST_Difference(result, known_obstacles)
  │
  ▼
Net Buildable Area
  │
  ├─ buildable_sqft >= 200?
  │    ├─ No  → Mark Ineligible
  │    └─ Yes → Is area a simple shape?
  │               ├─ Yes → Eligible (auto placement OK)
  │               └─ No  → Eligible (flag for manual review)
```

**Obstacle sources (MVP):**
- Building footprints from Regrid (primary dwelling, garage, shed)
- Microsoft Building Footprints dataset (free, catches unlisted structures)
- Pool/accessory data from Regrid where available
- Heuristic: if subtracting known structures leaves a fragmented or very narrow buildable area, flag for manual review

**Obstacle sources (future):**
- OpenStreetMap data (pools, driveways, retaining walls)
- Satellite image ML classification (tree canopy, pools, hardscape)
- Slope/terrain data from USGS DEM (steep grades affect buildability)

---

## Lead Scoring System

Properties that pass the eligibility filter and value range ($800K-$3M default for Santa Barbara) get a composite lead score (0-100) that ranks them from best to worst prospect. The contractor sees the list sorted by score.

### Scoring factors and weights

- **Value sweet spot (25%)** -- Properties in the $1M-$2M range score highest (most equity, most motivated). Score tapers toward the edges of the $800K-$3M range. Formula: bell curve centered on jurisdiction median, scaled 0-100.
- **Equity proxy (20%)** -- Years owned as a proxy for equity built up. In CA, Prop 13 means long-term owners also have lower property taxes, making them more likely to stay and invest. 10+ years = 100, 5-9 years = 70, 2-4 years = 40, <2 years = 10.
- **Buildable area quality (20%)** -- Larger and more regularly shaped buildable area = easier ADU placement = better lead. Score = `min(100, buildable_sqft / 4)` (so 400+ sqft = 100). Penalty if `needs_manual_review` is true (-20).
- **Lot-to-structure ratio (15%)** -- Larger lot relative to existing structure means more room. Score = `min(100, (lot_sqft - building_sqft) / lot_sqft * 100)`. A 6,000 sqft lot with a 1,500 sqft footprint scores ~75.
- **Obstacle cleanliness (10%)** -- Fewer detected obstacles = higher score. 0 obstacles = 100, each obstacle type deducts 20 (pool = -20, easement = -20, etc.), floor at 0.
- **Owner-occupied (10%)** -- Owner-occupied properties score 100, investor-owned score 30. Owner-occupants are more likely to engage with a contractor about improving their own property.

### Configurability

The contractor can adjust weights and thresholds per campaign via the scan settings. The default weights above are tuned for a typical SB contractor, but a contractor in a different market or with a different strategy (e.g., targeting investors for rental ADUs) can shift the weights.

### How it flows into the batch pipeline

```
Fetch Parcels → Filter: $800K-$3M → Run Eligibility Rules → Compute Lead Score → Rank by Score → Top N Leads → Enrich Contacts → CSV / Dashboard
```

Skip tracing is only run on eligible, scored leads (not every parcel in the zip code) to keep costs down. The contractor can set a minimum score threshold (default: 50) to control how many leads get enriched.

---

## Implementation Progress

### Completed
- [x] **1a. Project scaffolding** -- Monorepo with Next.js frontend, FastAPI backend, PostgreSQL+PostGIS, Redis
- [x] **1b. Regrid integration** -- `RegridClient` with zip search, pagination, parcel/footprint/owner parsing; demo mode with mock data for development
- [x] **1c. Eligibility rules engine** -- `EligibilityEngine` with configurable JSON rules, PostGIS buildable area computation
- [x] **1d. Obstacle awareness** -- Footprint subtraction, obstacle subtraction, fragmented area detection, manual review flagging
- [x] **1e. Batch scanner** -- In-process async pipeline: fetch → value filter → ingest → eligibility → score → store
- [x] **1e. Lead scoring** -- 6-factor weighted composite score with configurable weights per jurisdiction
- [x] **1e. Contact enrichment** -- Stub ready for BatchSkipTracing integration (needs API key)
- [x] **1f. Minimal frontend** -- New Scan page, Scans list with auto-refresh, Properties list, Property detail

### Pending
- [ ] **Phase 2: Satellite imagery + overlays** -- Mapbox Static API integration, Pillow compositing, frontend property detail with satellite view
- [ ] **Phase 2: Frontend map view** -- Mapbox GL JS with eligible property pins, color-coded by lead score
- [ ] **Phase 3: 2D ADU composite** -- ADU sprite library, placement engine, render endpoint, PDF generation
- [ ] **Phase 4: 3D rendering** -- Blender headless integration

---

## What You Need Before Building

- **Regrid API key** -- [regrid.com](https://regrid.com/) (parcel data, building footprints, owner info). Free tier is limited; paid starts ~$0.10/parcel.
- **Mapbox access token** -- [mapbox.com](https://www.mapbox.com/) (geocoding, satellite imagery, map tiles). Free tier: 100K tile requests/month.
- **Skip-tracing account** -- [BatchSkipTracing](https://batchskiptracing.com/) or similar for phone + email lookup from owner name/address. Typically ~$0.03-0.10/record.
- **Santa Barbara ADU ordinance** -- [City of Santa Barbara ADU page](https://www.santabarbaraca.gov/gov/depts/cd/planning/adu.asp) + CA state law for rule accuracy.
- **PostgreSQL + PostGIS** -- For local dev (native install or Docker).
- **Redis** -- For task queue broker (native install or Docker).

---

## Cost Estimates (MVP, Santa Barbara only)

- **Regrid:** ~5,000-10,000 parcels in target zip codes x $0.10 = $500-1,000 for initial scan
- **Skip tracing:** ~1,000-3,000 eligible properties x $0.05 = $50-150
- **Mapbox imagery:** Free tier covers MVP volume
- **Infrastructure:** Docker locally for dev; ~$50-100/month on a small VPS for staging
- **Total MVP data cost:** ~$600-1,200 one-time for Santa Barbara

---

## Development Notes

- **Demo mode:** When no Regrid API key is configured (or key is the placeholder), the system generates realistic mock parcel data for Santa Barbara zip codes. This allows full end-to-end testing without API costs.
- **In-process tasks:** The MVP uses `asyncio.create_task()` instead of Celery workers for scan processing. This keeps the setup simple (no separate worker process needed). Switch to Celery when scaling to multiple concurrent scans.
- **CORS:** Development uses `allow_origins=["*"]` for convenience. Production should use explicit origin list.
