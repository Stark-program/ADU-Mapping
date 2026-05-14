"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { api } from "@/lib/api";

export default function PropertyDetailPage() {
  const params = useParams();
  const id = params.id as string;
  const [property, setProperty] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .getProperty(id)
      .then(setProperty)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) return <p className="p-8 text-gray-400">Loading...</p>;
  if (!property) return <p className="p-8 text-red-400">Property not found.</p>;

  function formatValue(value: number | null) {
    if (value === null) return "-";
    return new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 }).format(value);
  }

  return (
    <div className="max-w-5xl mx-auto px-6 py-8">
      <h1 className="text-2xl font-bold">{property.address_full}</h1>
      <p className="text-sm text-gray-400">
        {property.city}, {property.state} {property.zip}
      </p>

      <div className="mt-8 grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Lot info */}
        <div className="rounded-xl border border-gray-700 bg-gray-900 p-5">
          <h2 className="text-lg font-semibold">Property Details</h2>
          <dl className="mt-4 space-y-2 text-sm">
            <div className="flex justify-between">
              <dt className="text-gray-500">Lot Size</dt>
              <dd>{property.lot_area_sqft?.toLocaleString() ?? "-"} sqft</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-gray-500">Zoning</dt>
              <dd>{property.zoning_code ?? "-"} {property.zoning_desc ? `(${property.zoning_desc})` : ""}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-gray-500">Year Built</dt>
              <dd>{property.year_built ?? "-"}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-gray-500">Living Area</dt>
              <dd>{property.living_area_sqft?.toLocaleString() ?? "-"} sqft</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-gray-500">Estimated Value</dt>
              <dd>{formatValue(property.estimated_value)}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-gray-500">Assessed Value</dt>
              <dd>{formatValue(property.assessed_value)}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-gray-500">Lead Score</dt>
              <dd className="font-semibold">{property.lead_score?.toFixed(0) ?? "-"} / 100</dd>
            </div>
          </dl>
        </div>

        {/* Owner info */}
        <div className="rounded-xl border border-gray-700 bg-gray-900 p-5">
          <h2 className="text-lg font-semibold">Owner</h2>
          {property.owner ? (
            <dl className="mt-4 space-y-2 text-sm">
              <div className="flex justify-between">
                <dt className="text-gray-500">Name</dt>
                <dd>{property.owner.owner_name ?? "-"}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-gray-500">Phone</dt>
                <dd>{property.owner.phone ?? "-"}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-gray-500">Email</dt>
                <dd>{property.owner.email ?? "-"}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-gray-500">Mailing Address</dt>
                <dd className="text-right max-w-[200px]">{property.owner.mailing_address ?? "-"}</dd>
              </div>
            </dl>
          ) : (
            <p className="mt-4 text-sm text-gray-500">No owner data available</p>
          )}
        </div>

        {/* Eligibility */}
        {property.eligibility && (
          <div className="rounded-xl border border-gray-700 bg-gray-900 p-5 md:col-span-2">
            <h2 className="text-lg font-semibold">ADU Eligibility</h2>
            <div className="mt-2">
              <span
                className={`inline-block rounded-full px-3 py-1 text-sm font-medium ${
                  property.eligibility.is_eligible
                    ? "bg-green-900/40 text-green-400 border border-green-700/50"
                    : "bg-red-900/40 text-red-400 border border-red-700/50"
                }`}
              >
                {property.eligibility.is_eligible ? "Eligible" : "Not Eligible"}
              </span>
              {property.eligibility.needs_manual_review && (
                <span className="ml-2 inline-block rounded-full bg-orange-900/40 px-3 py-1 text-sm font-medium text-orange-400 border border-orange-700/50">
                  Manual Review Needed
                </span>
              )}
            </div>
            <p className="mt-2 text-sm text-gray-400">{property.eligibility.verdict_summary}</p>
            <div className="mt-4 grid grid-cols-2 gap-4 text-sm">
              <div>
                <span className="text-gray-500">Buildable Area:</span>{" "}
                {property.eligibility.buildable_area_sqft?.toLocaleString() ?? "-"} sqft
              </div>
              <div>
                <span className="text-gray-500">Max ADU Size:</span>{" "}
                {property.eligibility.max_adu_sqft?.toLocaleString() ?? "-"} sqft
              </div>
            </div>
          </div>
        )}

        {/* Obstacles */}
        {property.obstacles.length > 0 && (
          <div className="rounded-xl border border-gray-700 bg-gray-900 p-5 md:col-span-2">
            <h2 className="text-lg font-semibold">Detected Obstacles</h2>
            <div className="mt-3 space-y-2">
              {property.obstacles.map((o: any) => (
                <div key={o.id} className="flex items-center gap-3 text-sm">
                  <span className="rounded bg-red-900/40 px-2 py-0.5 text-xs font-medium text-red-400 border border-red-700/50">
                    {o.type}
                  </span>
                  <span className="text-gray-300">{o.area_sqft?.toLocaleString()} sqft</span>
                  {o.notes && <span className="text-gray-500">- {o.notes}</span>}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
