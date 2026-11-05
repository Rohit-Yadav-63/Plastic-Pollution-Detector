import { useState } from "react";
import { Eye, Layers } from "lucide-react";

export default function AnnotatedImage({ analysis }) {
  const hasModelImage = Boolean(analysis.annotatedImage && !analysis.isSimulated);
  const [showOverlay, setShowOverlay] = useState(!hasModelImage);

  const displayImage = showOverlay
    ? (analysis.rawPreviewDataUrl || analysis.previewDataUrl)
    : (analysis.annotatedImage || analysis.previewDataUrl);

  return (
    <div className="relative overflow-hidden rounded-2xl border border-line bg-slate-50">
      {hasModelImage && (
        <div className="absolute right-3 top-3 z-10 flex rounded-xl border border-line bg-white/90 p-1 shadow-sm backdrop-blur-sm">
          <button
            type="button"
            onClick={() => setShowOverlay(false)}
            className={`flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-medium transition ${
              !showOverlay
                ? "bg-forest text-white"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            <Eye size={13} />
            Model Image
          </button>
          <button
            type="button"
            onClick={() => setShowOverlay(true)}
            className={`flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-medium transition ${
              showOverlay
                ? "bg-forest text-white"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            <Layers size={13} />
            CSS Overlay
          </button>
        </div>
      )}

      {displayImage ? (
        <img
          src={displayImage}
          alt={analysis.isSimulated ? "Simulated detection preview" : "YOLOv8 annotated detection visual"}
          className="block max-h-[560px] w-full object-contain"
        />
      ) : (
        <div className="grid min-h-60 place-items-center text-sm text-slate-400">
          Preview unavailable
        </div>
      )}

      {displayImage && showOverlay && (
        <div className="pointer-events-none absolute inset-0">
          {(analysis.detections || []).map((d) => (
            <div
              key={d.id}
              className="absolute border-2 border-sage bg-sage/10 transition-all"
              style={{
                left: `${d.box.x * 100}%`,
                top: `${d.box.y * 100}%`,
                width: `${d.box.width * 100}%`,
                height: `${d.box.height * 100}%`,
              }}
            >
              <span className="absolute -top-5 whitespace-nowrap rounded bg-forest px-1.5 py-0.5 text-[10px] font-medium text-white shadow-sm">
                {d.category} · {Math.round(d.confidence * 100)}%
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
