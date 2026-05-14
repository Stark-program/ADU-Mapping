"use client";

import { useEffect, useState, useCallback, useRef } from "react";
import { api, Scan } from "@/lib/api";

function statusBadge(status: string) {
  const map: Record<string, string> = {
    completed: "bg-green-900/40 text-green-400 border border-green-700/50",
    failed: "bg-red-900/40 text-red-400 border border-red-700/50",
    scanning: "bg-blue-900/40 text-blue-400 border border-blue-700/50",
    pending: "bg-yellow-900/40 text-yellow-400 border border-yellow-700/50",
  };
  return map[status] || "bg-gray-800 text-gray-400 border border-gray-700";
}

export default function ScansPage() {
  const [scans, setScans] = useState<Scan[]>([]);
  const [loading, setLoading] = useState(true);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const fetchScans = useCallback(() => {
    api
      .listScans()
      .then(setScans)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    fetchScans();
    intervalRef.current = setInterval(fetchScans, 3000);
    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [fetchScans]);

  const hasActive = scans.some((s) => s.status === "pending" || s.status === "scanning");

  useEffect(() => {
    if (!hasActive && intervalRef.current) {
      clearInterval(intervalRef.current);
      intervalRef.current = null;
    }
  }, [hasActive]);

  return (
    <div className="max-w-6xl mx-auto px-6 py-8">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Scans</h1>
        <a
          href="/scans/new"
          className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          New Scan
        </a>
      </div>

      {loading ? (
        <p className="mt-8 text-gray-500">Loading...</p>
      ) : scans.length === 0 ? (
        <div className="mt-8 text-center text-gray-500">
          <p>No scans yet.</p>
          <a href="/scans/new" className="mt-2 inline-block text-blue-600 hover:underline">
            Start your first scan
          </a>
        </div>
      ) : (
        <div className="mt-6 overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="text-xs uppercase text-gray-500 border-b border-gray-700">
              <tr>
                <th className="py-3 px-4">Name</th>
                <th className="py-3 px-4">Zip Codes</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4">Parcels</th>
                <th className="py-3 px-4">Eligible</th>
                <th className="py-3 px-4">Progress</th>
                <th className="py-3 px-4">Actions</th>
              </tr>
            </thead>
            <tbody>
              {scans.map((scan) => (
                <tr key={scan.id} className="border-b border-gray-800 hover:bg-gray-800/50">
                  <td className="py-3 px-4 font-medium">{scan.name}</td>
                  <td className="py-3 px-4 text-gray-400">{scan.zip_codes?.join(", ")}</td>
                  <td className="py-3 px-4">
                    <span
                      className={`inline-block rounded-full px-2 py-0.5 text-xs font-medium ${statusBadge(scan.status)}`}
                    >
                      {scan.status}
                    </span>
                  </td>
                  <td className="py-3 px-4">{scan.total_parcels}</td>
                  <td className="py-3 px-4">{scan.eligible_count}</td>
                  <td className="py-3 px-4">
                    <div className="flex items-center gap-2">
                      <div className="w-20 bg-gray-700 rounded-full h-2">
                        <div
                          className="bg-blue-500 h-2 rounded-full transition-all duration-500"
                          style={{ width: `${scan.progress_pct}%` }}
                        />
                      </div>
                      <span className="text-xs text-gray-400">{scan.progress_pct.toFixed(0)}%</span>
                    </div>
                  </td>
                  <td className="py-3 px-4 space-x-3">
                    {scan.status === "completed" && (
                      <>
                        <a href={`/properties?scan_id=${scan.id}`} className="text-blue-400 hover:underline text-xs">
                          View Leads
                        </a>
                        <a href={api.exportScanCSV(scan.id)} className="text-blue-400 hover:underline text-xs">
                          Export CSV
                        </a>
                      </>
                    )}
                    {(scan.status === "pending" || scan.status === "scanning") && (
                      <span className="text-xs text-gray-500 animate-pulse">Processing...</span>
                    )}
                    {scan.status === "failed" && (
                      <span className="text-xs text-red-400">Failed</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
