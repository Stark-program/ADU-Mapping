"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { api, ScanCreate } from "@/lib/api";

export default function NewScanPage() {
  const router = useRouter();
  const [zipCodes, setZipCodes] = useState("93101, 93103");
  const [minValue, setMinValue] = useState(800000);
  const [maxValue, setMaxValue] = useState(3000000);
  const [minScore, setMinScore] = useState(50);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);

    const data: ScanCreate = {
      zip_codes: zipCodes.split(",").map((z) => z.trim()).filter(Boolean),
      min_property_value: minValue,
      max_property_value: maxValue,
      min_lead_score: minScore,
    };

    try {
      const scan = await api.createScan(data);
      router.push(`/scans`);
    } catch (err: any) {
      setError(err.message || "Failed to create scan");
    } finally {
      setSubmitting(false);
    }
  }

  function formatCurrency(value: number) {
    return new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 }).format(value);
  }

  return (
    <div className="max-w-2xl mx-auto px-6 py-8">
      <h1 className="text-2xl font-bold">New Scan</h1>
      <p className="mt-2 text-sm text-gray-400">
        Scan zip codes for ADU-eligible properties in Santa Barbara.
      </p>

      <form onSubmit={handleSubmit} className="mt-8 space-y-6">
        <div>
          <label className="block text-sm font-medium text-gray-300">Zip Codes</label>
          <input
            type="text"
            value={zipCodes}
            onChange={(e) => setZipCodes(e.target.value)}
            placeholder="93101, 93103, 93105"
            className="mt-1 w-full rounded-lg border border-gray-700 bg-gray-900 px-3 py-2 text-sm text-gray-100 placeholder-gray-500 focus:border-blue-500 focus:ring-1 focus:ring-blue-500"
          />
          <p className="mt-1 text-xs text-gray-500">Comma-separated zip codes to scan</p>
        </div>

        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-300">
              Min Property Value: {formatCurrency(minValue)}
            </label>
            <input
              type="range"
              min={200000}
              max={5000000}
              step={50000}
              value={minValue}
              onChange={(e) => setMinValue(Number(e.target.value))}
              className="mt-2 w-full"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-300">
              Max Property Value: {formatCurrency(maxValue)}
            </label>
            <input
              type="range"
              min={500000}
              max={10000000}
              step={50000}
              value={maxValue}
              onChange={(e) => setMaxValue(Number(e.target.value))}
              className="mt-2 w-full"
            />
          </div>
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-300">
            Min Lead Score: {minScore}
          </label>
          <input
            type="range"
            min={0}
            max={100}
            step={5}
            value={minScore}
            onChange={(e) => setMinScore(Number(e.target.value))}
            className="mt-2 w-full"
          />
          <p className="mt-1 text-xs text-gray-500">
            Only enrich contacts for leads scoring above this threshold (saves skip-tracing costs)
          </p>
        </div>

        {error && <p className="text-sm text-red-400">{error}</p>}

        <button
          type="submit"
          disabled={submitting}
          className="w-full rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
        >
          {submitting ? "Starting scan..." : "Start Scan"}
        </button>
      </form>
    </div>
  );
}
