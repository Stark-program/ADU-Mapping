"use client";

import { useEffect, useState } from "react";
import { api, PropertySummary, PropertyList } from "@/lib/api";

export default function PropertiesPage() {
  const [properties, setProperties] = useState<PropertySummary[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(1);

  useEffect(() => {
    setLoading(true);
    api
      .listProperties({ eligible: true, sort: "lead_score", page, per_page: 50 })
      .then((data) => {
        setProperties(data.items);
        setTotal(data.total);
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  }, [page]);

  function formatValue(value: number | null) {
    if (value === null) return "-";
    return new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 }).format(value);
  }

  function scoreColor(score: number | null) {
    if (score === null) return "text-gray-500";
    if (score >= 80) return "text-green-400 font-semibold";
    if (score >= 50) return "text-yellow-400";
    return "text-red-400";
  }

  return (
    <div className="max-w-7xl mx-auto px-6 py-8">
      <h1 className="text-2xl font-bold">Eligible Properties</h1>
      <p className="mt-1 text-sm text-gray-400">{total} properties found</p>

      {loading ? (
        <p className="mt-8 text-gray-500">Loading...</p>
      ) : properties.length === 0 ? (
        <p className="mt-8 text-center text-gray-500">
          No eligible properties yet. Run a scan first.
        </p>
      ) : (
        <>
          <div className="mt-6 overflow-x-auto rounded-lg border border-gray-700 bg-gray-900">
            <table className="w-full text-sm text-left">
              <thead className="text-xs uppercase text-gray-500 border-b border-gray-700">
                <tr>
                  <th className="py-3 px-4">Score</th>
                  <th className="py-3 px-4">Address</th>
                  <th className="py-3 px-4">Value</th>
                  <th className="py-3 px-4">Lot (sqft)</th>
                  <th className="py-3 px-4">Buildable</th>
                  <th className="py-3 px-4">Owner</th>
                  <th className="py-3 px-4">Phone</th>
                  <th className="py-3 px-4">Email</th>
                  <th className="py-3 px-4">Review</th>
                </tr>
              </thead>
              <tbody>
                {properties.map((p) => (
                  <tr key={p.id} className="border-b border-gray-800 hover:bg-gray-800/50">
                    <td className={`py-3 px-4 ${scoreColor(p.lead_score)}`}>
                      {p.lead_score?.toFixed(0) ?? "-"}
                    </td>
                    <td className="py-3 px-4">
                      <a href={`/properties/${p.id}`} className="text-blue-400 hover:underline">
                        {p.address_full}
                      </a>
                    </td>
                    <td className="py-3 px-4">{formatValue(p.estimated_value)}</td>
                    <td className="py-3 px-4">{p.lot_area_sqft?.toLocaleString() ?? "-"}</td>
                    <td className="py-3 px-4">{p.buildable_area_sqft?.toLocaleString() ?? "-"}</td>
                    <td className="py-3 px-4 text-gray-300">{p.owner_name ?? "-"}</td>
                    <td className="py-3 px-4 text-gray-400">{p.phone ?? "-"}</td>
                    <td className="py-3 px-4 text-gray-400">{p.email ?? "-"}</td>
                    <td className="py-3 px-4">
                      {p.needs_manual_review && (
                        <span className="text-xs bg-orange-900/40 text-orange-400 border border-orange-700/50 rounded px-1.5 py-0.5">
                          Review
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="mt-4 flex justify-between items-center">
            <button
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={page <= 1}
              className="rounded border border-gray-700 px-3 py-1 text-sm text-gray-300 hover:bg-gray-800 disabled:opacity-30"
            >
              Previous
            </button>
            <span className="text-sm text-gray-500">Page {page}</span>
            <button
              onClick={() => setPage((p) => p + 1)}
              disabled={properties.length < 50}
              className="rounded border border-gray-700 px-3 py-1 text-sm text-gray-300 hover:bg-gray-800 disabled:opacity-30"
            >
              Next
            </button>
          </div>
        </>
      )}
    </div>
  );
}
