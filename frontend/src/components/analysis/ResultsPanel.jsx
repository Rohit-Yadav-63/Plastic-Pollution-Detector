import SeverityBadge from "./SeverityBadge";

export default function ResultsPanel({ analysis }) {
  const isSimulated = analysis.isSimulated;

  return (
    <section className="panel p-5">
      <div className="flex justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-forest">
            {isSimulated ? "Simulated analysis" : "YOLOv8 Model Detection"}
          </p>
          <h2 className="mt-2 text-xl font-semibold">Detection summary</h2>
        </div>
        <SeverityBadge severity={analysis.severityLabel} />
      </div>

      <div className="mt-5 grid grid-cols-3 gap-2">
        {[
          ["Objects", analysis.detections?.length || 0],
          ["Confidence", Math.round((analysis.averageConfidence || 0) * 100) + "%"],
          [isSimulated ? "Demo score" : "Severity score", `${analysis.severityScore}/100`],
        ].map(([k, v]) => (
          <div key={k} className="rounded-xl bg-slate-50 p-3">
            <small className="text-slate-500">{k}</small>
            <b className="mt-1 block text-xl">{v}</b>
          </div>
        ))}
      </div>

      <p className="mt-4 rounded-xl bg-[#f7faf7] p-3 text-xs leading-5 text-slate-600">
        {isSimulated
          ? "Generated sample output. The image was not analyzed by a real machine learning model."
          : "Trained YOLOv8 model inference verified. Object classifications and bounding coordinates produced by computer vision pipeline."}
      </p>

      {analysis.report?.environmentalImpact && (
        <div className="mt-4 rounded-xl border border-line bg-white p-3.5 text-xs leading-5 text-slate-700">
          <strong className="block text-slate-900 font-semibold mb-1">Environmental Impact:</strong>
          {analysis.report.environmentalImpact}
        </div>
      )}

      <h3 className="mt-5 text-sm font-semibold">Detected categories</h3>
      {Object.entries(analysis.categoryCounts || {}).length === 0 ? (
        <p className="py-3 text-xs text-slate-500">No plastic debris objects detected.</p>
      ) : (
        Object.entries(analysis.categoryCounts || {}).map(([k, v]) => (
          <div
            key={k}
            className="flex justify-between border-b border-line py-3 text-sm"
          >
            <span>{k}</span>
            <b>{v}</b>
          </div>
        ))
      )}
    </section>
  );
}
