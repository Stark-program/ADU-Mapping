const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...options?.headers },
    ...options,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `API error: ${res.status}`);
  }
  return res.json();
}

// --- Types ---

export interface ScanCreate {
  zip_codes: string[];
  jurisdiction?: string;
  min_property_value?: number;
  max_property_value?: number;
  min_lead_score?: number;
  name?: string;
}

export interface Scan {
  id: string;
  name: string | null;
  zip_codes: string[] | null;
  jurisdiction: string;
  min_property_value: number;
  max_property_value: number;
  status: string;
  total_parcels: number;
  eligible_count: number;
  progress_pct: number;
  created_at: string;
  completed_at: string | null;
}

export interface PropertySummary {
  id: string;
  address_full: string;
  city: string | null;
  zip: string | null;
  lot_area_sqft: number | null;
  estimated_value: number | null;
  zoning_code: string | null;
  is_eligible: boolean | null;
  buildable_area_sqft: number | null;
  lead_score: number | null;
  needs_manual_review: boolean | null;
  owner_name: string | null;
  phone: string | null;
  email: string | null;
}

export interface PropertyList {
  items: PropertySummary[];
  total: number;
  page: number;
  per_page: number;
}

// --- API calls ---

export const api = {
  listScans: () => request<Scan[]>("/scans"),

  createScan: (data: ScanCreate) =>
    request<Scan>("/scans", { method: "POST", body: JSON.stringify(data) }),

  getScan: (id: string) => request<Scan>(`/scans/${id}`),

  exportScanCSV: (id: string, minScore = 0) =>
    `${API_BASE}/scans/${id}/export?format=csv&min_score=${minScore}`,

  listProperties: (params: Record<string, string | number | boolean>) => {
    const qs = new URLSearchParams();
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined && v !== null && v !== "") qs.set(k, String(v));
    }
    return request<PropertyList>(`/properties?${qs.toString()}`);
  },

  getProperty: (id: string) => request<any>(`/properties/${id}`),

  getEligibility: (id: string) => request<any>(`/properties/${id}/eligibility`),

  imageryUrl: (id: string, overlays = "parcel,setbacks,buildable_area") =>
    `${API_BASE}/properties/${id}/imagery?overlays=${overlays}&width=800&height=600`,
};
