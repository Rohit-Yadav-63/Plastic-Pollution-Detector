import { AlertCircle, Info, MapPin } from "lucide-react";
import { useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import Button from "../components/common/Button";
import UploadDropzone from "../components/analysis/UploadDropzone";
import ImagePreview from "../components/analysis/ImagePreview";
import useAnalysis from "../hooks/useAnalysis";
import { saveAnalysis } from "../utils/storage";
import { createImageThumbnail } from "../utils/imageThumbnail";
import {
  readImageMetadata,
  requestCurrentDeviceLocation,
} from "../services/metadataService";

export default function AnalyzeImage() {
  const [file, setFile] = useState(null),
    [metadata, setMetadata] = useState(null),
    [metadataLoading, setMetadataLoading] = useState(false),
    [locationBusy, setLocationBusy] = useState(false),
    [locationError, setLocationError] = useState(""),
    [fileError, setFileError] = useState(""),
    [confidence, setConfidence] = useState(0.08),
    token = useRef(0),
    { loading, error, analyze, reset } = useAnalysis(),
    navigate = useNavigate();

  async function select(f) {
    const current = ++token.current;
    setFile(null);
    setMetadata(null);
    setFileError("");
    setLocationError("");
    reset();
    if (!f) return;
    if (!f.type.startsWith("image/")) {
      setFileError("Choose a supported image file.");
      return;
    }
    if (f.size > 15 * 1024 * 1024) {
      setFileError("Choose an image smaller than 15 MB.");
      return;
    }
    setFile(f);
    setMetadataLoading(true);
    try {
      const value = await readImageMetadata(f);
      if (token.current === current) setMetadata(value);
    } catch {
      if (token.current === current)
        setFileError("Could not read this image. Please try another file.");
    } finally {
      if (token.current === current) setMetadataLoading(false);
    }
  }

  async function useDeviceLocation() {
    setLocationBusy(true);
    setLocationError("");
    try {
      const currentDeviceLocation = await requestCurrentDeviceLocation();
      setMetadata((value) => ({
        ...value,
        currentDeviceLocation,
        currentDeviceLocationAvailable: true,
        currentDeviceLocationOmittedForPrivacy: false,
      }));
    } catch (e) {
      setLocationError(e.message);
    } finally {
      setLocationBusy(false);
    }
  }

  async function run() {
    if (!file || !metadata) return;
    const preview = await createImageThumbnail(file),
      result = await analyze(
        file,
        { ...metadata, manualLocationName: metadata.manualLocationName.trim() },
        preview,
        confidence,
      );
    if (result) {
      saveAnalysis(result);
      navigate("/results/" + result.id, { state: { analysis: result } });
    }
  }

  return (
    <div className="mx-auto max-w-4xl">
      <p className="text-sm font-medium text-forest">Image analysis</p>
      <h2 className="page-title mt-2">Upload an image</h2>
      <p className="page-subtitle">
        Add a shoreline, waterway, or field image to view a sample report.
      </p>

      <div className="mt-7 grid gap-5">
        <UploadDropzone onFile={select} disabled={loading || metadataLoading} />

        {file && (
          <ImagePreview
            file={file}
            onRemove={() => {
              token.current++;
              setFile(null);
              setMetadata(null);
              reset();
            }}
          />
        )}

        {metadataLoading && (
          <p role="status" className="text-sm text-slate-500">
            Reading image metadata in this browser…
          </p>
        )}

        {metadata && (
          <section className="panel space-y-4 p-5">
            <div>
              <h3 className="section-title">Optional location information</h3>
              <p className="mt-1 text-xs leading-5 text-slate-500">
                Photo GPS is read from EXIF when present. You can add a place
                name or request the device's current location; that location may
                differ from where the photo was taken.
              </p>
            </div>

            <label className="block">
              <span className="field-label">
                Manually entered location name (optional)
              </span>
              <input
                value={metadata.manualLocationName || ""}
                maxLength={120}
                onChange={(e) =>
                  setMetadata({
                    ...metadata,
                    manualLocationName: e.target.value,
                  })
                }
                placeholder="e.g. East bank, River Park"
                className="w-full rounded-xl border border-line px-3 py-2.5 text-sm outline-none focus:border-sage"
              />
            </label>

            <div className="flex flex-wrap items-center gap-3">
              <Button
                type="button"
                variant="secondary"
                loading={locationBusy}
                onClick={useDeviceLocation}
              >
                <MapPin size={16} />
                Use current device location
              </Button>
              <p className="max-w-xl text-xs leading-5 text-slate-500">
                Clicking requests browser permission so the demo can add current
                coordinates to this report. The request is never automatic.
              </p>
            </div>

            {locationError && (
              <p role="alert" className="text-xs text-rose-700">
                {locationError}
              </p>
            )}

            <p className="rounded-lg bg-[#f7faf7] p-3 text-xs leading-5 text-slate-600">
              Exact coordinates are excluded from browser history. Reports
              exclude exact GPS by default, and you can opt in on the report
              page before export.
            </p>
          </section>
        )}

        {metadata && (
          <section className="panel space-y-3 p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="section-title">Detection Sensitivity</h3>
                <p className="mt-1 text-xs text-slate-500">
                  Adjust confidence threshold. Lower values detect weathered, distant, or partially buried plastic bottles and bags.
                </p>
              </div>
              <span className="rounded-full bg-forest/10 px-2.5 py-1 text-xs font-semibold text-forest">
                Threshold: {Math.round(confidence * 100)}%
              </span>
            </div>

            <div className="flex items-center gap-4">
              <input
                type="range"
                min="0.05"
                max="0.35"
                step="0.01"
                value={confidence}
                onChange={(e) => setConfidence(parseFloat(e.target.value))}
                className="h-2 w-full cursor-pointer accent-forest"
              />
            </div>

            <div className="flex flex-wrap gap-2 text-xs">
              {[
                { label: "High Sensitivity (Recommended)", value: 0.08 },
                { label: "Balanced", value: 0.15 },
                { label: "Strict", value: 0.25 },
              ].map((preset) => (
                <button
                  key={preset.label}
                  type="button"
                  onClick={() => setConfidence(preset.value)}
                  className={`rounded-lg border px-2.5 py-1 transition ${
                    Math.abs(confidence - preset.value) < 0.005
                      ? "border-forest bg-forest text-white"
                      : "border-line bg-white text-slate-600 hover:border-forest"
                  }`}
                >
                  {preset.label}
                </button>
              ))}
            </div>
          </section>
        )}

        {(fileError || error) && (
          <p role="alert" className="flex gap-2 text-sm text-rose-700">
            <AlertCircle size={17} />
            {fileError || error}
          </p>
        )}

        <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-[#e3ece6] bg-[#f8fbf8] p-4">
          <p className="flex max-w-xl gap-2 text-xs leading-5 text-slate-600">
            <Info size={16} className="shrink-0 text-forest" />
            Image is analyzed in real-time by your custom-trained YOLOv8 computer vision model.
          </p>
          <Button
            disabled={!file || !metadata || metadataLoading}
            loading={loading}
            onClick={run}
          >
            {loading ? "Analyzing with YOLOv8…" : "Analyze image with YOLO"}
          </Button>
        </div>
      </div>
    </div>
  );
}
