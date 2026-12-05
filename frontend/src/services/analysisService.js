import { apiRequest } from "./apiClient";
import { generateDemoAnalysis } from "../utils/demoAnalysis";

// Set to false to use the trained YOLOv8 backend API
const USE_MOCK_ANALYSIS = false;

function normalizeApiResult(result, file, metadata, previewDataUrl) {
  const detections = result.detections || [];
  const categoryCounts =
    result.categoryCounts ||
    detections.reduce((counts, item) => {
      counts[item.category] = (counts[item.category] || 0) + 1;
      return counts;
    }, {});

  const modelImage = result.annotatedImage || previewDataUrl;
  const currentDeviceLocation =
    result.deviceLocation || metadata.currentDeviceLocation || null;
  const resultMetadata = {
    ...metadata,
    currentDeviceLocation,
    currentDeviceLocationRequested: true,
    currentDeviceLocationAvailable: Boolean(currentDeviceLocation),
    currentDeviceLocationOmittedForPrivacy: false,
  };

  return {
    ...result,
    id: result.id || crypto.randomUUID?.() || "analysis-" + Date.now(),
    fileName: result.fileName || file.name,
    analyzedAt: result.analyzedAt || new Date().toISOString(),
    mode: result.mode || "yolov8",
    isSimulated: false,
    detections,
    categoryCounts,
    averageConfidence:
      result.averageConfidence ??
      (detections.length
        ? detections.reduce((sum, item) => sum + item.confidence, 0) /
          detections.length
        : 0),
    metadata: resultMetadata,
    previewDataUrl: modelImage,
    annotatedImage: modelImage,
    rawPreviewDataUrl: previewDataUrl,
  };
}

async function analyzeWithBackend(file, metadata, previewDataUrl, confidence = 0.25) {
  const form = new FormData();
  form.append("file", file);
  const location = metadata.currentDeviceLocation;
  if (location) {
    form.append("latitude", String(location.latitude));
    form.append("longitude", String(location.longitude));
    if (Number.isFinite(location.accuracy))
      form.append("location_accuracy", String(location.accuracy));
    if (location.capturedAt)
      form.append("location_captured_at", location.capturedAt);
  }
  const query = confidence ? `?confidence=${confidence}` : "";
  const result = await apiRequest(`/api/analyze${query}`, { method: "POST", body: form });
  return normalizeApiResult(result, file, metadata, previewDataUrl);
}

export async function analyzeImage(file, metadata, previewDataUrl, confidence = 0.25) {
  if (USE_MOCK_ANALYSIS) {
    await new Promise((resolve) => window.setTimeout(resolve, 650));
    return generateDemoAnalysis(file, previewDataUrl, metadata);
  }
  return analyzeWithBackend(file, metadata, previewDataUrl, confidence);
}
