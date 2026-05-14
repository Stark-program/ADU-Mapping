export default function Home() {
  return (
    <div className="max-w-4xl mx-auto px-6 py-16">
      <h1 className="text-4xl font-bold tracking-tight">ADU Marketing Tool</h1>
      <p className="mt-4 text-lg text-gray-400">
        Automated discovery of ADU-eligible properties for contractor outbound
        marketing. Scan target areas, evaluate eligibility, score leads, and
        generate satellite composite images.
      </p>

      <div className="mt-12 grid grid-cols-1 md:grid-cols-2 gap-6">
        <a
          href="/scans/new"
          className="block rounded-xl border border-gray-700 bg-gray-900 p-6 hover:bg-gray-800 transition-colors"
        >
          <h2 className="text-xl font-semibold">New Scan</h2>
          <p className="mt-2 text-sm text-gray-400">
            Scan zip codes for ADU-eligible properties. Set value range and lead
            score thresholds.
          </p>
        </a>

        <a
          href="/scans"
          className="block rounded-xl border border-gray-700 bg-gray-900 p-6 hover:bg-gray-800 transition-colors"
        >
          <h2 className="text-xl font-semibold">View Scans</h2>
          <p className="mt-2 text-sm text-gray-400">
            Check scan progress, browse results, and export lead lists as CSV.
          </p>
        </a>

        <a
          href="/properties"
          className="block rounded-xl border border-gray-700 bg-gray-900 p-6 hover:bg-gray-800 transition-colors"
        >
          <h2 className="text-xl font-semibold">Properties</h2>
          <p className="mt-2 text-sm text-gray-400">
            Browse eligible properties on a map, view satellite imagery, and
            generate ADU composites.
          </p>
        </a>
      </div>
    </div>
  );
}
