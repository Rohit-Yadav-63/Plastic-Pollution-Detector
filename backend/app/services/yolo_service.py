import io
import base64
import logging
from typing import Tuple, List, Dict, Any, Optional
from datetime import datetime, timezone
import numpy as np
from PIL import Image, ImageOps
import cv2

# Ensure settings runs first to configure environment
from ..config import settings
from ..models.schemas import BoundingBox, DetectionItem, ReportSummary, AnalysisResponse

logger = logging.getLogger(__name__)

# Category display names mapped from YOLO class names
CATEGORY_MAP = {
    "plastic bottle": "Plastic bottles",
    "bottle": "Plastic bottles",
    "plastic bag": "Polyethylene carrier bags",
    "bag": "Polyethylene carrier bags",
    "plastic cup": "Plastic cups",
    "cup": "Plastic cups",
}

# Color palette in BGR for OpenCV drawing
CATEGORY_COLORS_BGR = {
    "Plastic bottles": (165, 191, 0),           # Teal/Cyan
    "Polyethylene carrier bags": (0, 176, 255),  # Amber/Yellow
    "Plastic cups": (67, 112, 255),              # Coral/Orange
    "Other plastics": (178, 166, 154),          # Slate/Gray
}

class YOLOAnalyzer:
    _instance: Optional["YOLOAnalyzer"] = None

    def __init__(self):
        self.model = None
        self.classes = []
        self._load_model()

    @classmethod
    def get_instance(cls) -> "YOLOAnalyzer":
        if cls._instance is None:
            cls._instance = YOLOAnalyzer()
        return cls._instance

    def _load_model(self):
        try:
            from ultralytics import YOLO
            model_path = str(settings.MODEL_PATH)
            logger.info(f"Loading YOLO model from: {model_path}")
            self.model = YOLO(model_path)
            self.classes = list(self.model.names.values())
            logger.info(f"YOLO model loaded successfully. Classes: {self.classes}")
        except Exception as e:
            logger.error(f"Failed to load YOLO model: {e}", exc_info=True)
            self.model = None
            self.classes = []

    @property
    def is_loaded(self) -> bool:
        return self.model is not None

    def _canonical_category(self, raw_name: str) -> str:
        clean = raw_name.lower().strip()
        for k, v in CATEGORY_MAP.items():
            if k in clean:
                return v
        return "Other plastics"

    def _draw_annotations(
        self,
        image_np: np.ndarray,
        detections: List[DetectionItem]
    ) -> np.ndarray:
        """Draw clean bounding boxes and labels on image using OpenCV."""
        annotated = image_np.copy()
        h, w = annotated.shape[:2]

        for det in detections:
            color = CATEGORY_COLORS_BGR.get(det.category, (0, 200, 100))
            
            # Convert normalized coordinates to absolute pixels
            x1 = int(det.box.x * w)
            y1 = int(det.box.y * h)
            x2 = int((det.box.x + det.box.width) * w)
            y2 = int((det.box.y + det.box.height) * h)

            # Clamp boundaries
            x1, y1 = max(0, x1), max(0, y1)
            x2, y2 = min(w - 1, x2), min(h - 1, y2)

            # Draw bounding box rectangle
            thickness = max(2, int(min(w, h) / 350))
            cv2.rectangle(annotated, (x1, y1), (x2, y2), color, thickness)

            # Label text
            label = f"{det.category} {int(det.confidence * 100)}%"
            font = cv2.FONT_HERSHEY_SIMPLEX
            font_scale = max(0.4, min(w, h) / 1000.0)
            text_thickness = max(1, int(thickness / 2))
            (text_w, text_h), baseline = cv2.getTextSize(label, font, font_scale, text_thickness)

            # Draw label background badge
            badge_y1 = max(0, y1 - text_h - 8)
            badge_y2 = y1
            badge_x2 = min(w - 1, x1 + text_w + 10)
            
            cv2.rectangle(annotated, (x1, badge_y1), (badge_x2, badge_y2), color, -1)
            
            # Draw label text in white
            cv2.putText(
                annotated,
                label,
                (x1 + 5, badge_y2 - 4),
                font,
                font_scale,
                (255, 255, 255),
                text_thickness,
                lineType=cv2.LINE_AA,
            )

        return annotated

    def _calculate_severity(
        self,
        count: int,
        avg_confidence: float,
        category_counts: Dict[str, int]
    ) -> Tuple[int, str]:
        if count == 0:
            return 0, "Low"
        
        # Bags and cups have high fragmentation/dispersal risks
        bags = category_counts.get("Polyethylene carrier bags", 0)
        bottles = category_counts.get("Plastic bottles", 0)
        cups = category_counts.get("Plastic cups", 0)

        # Baseline score calculation
        base_score = 15 + (bottles * 8) + (bags * 12) + (cups * 10)
        conf_boost = int(avg_confidence * 15)
        total_score = min(100, max(1, base_score + conf_boost))

        if total_score >= 68 or count >= 6:
            label = "High"
        elif total_score >= 38 or count >= 3:
            label = "Medium"
        else:
            label = "Low"

        return total_score, label

    def _generate_recommendations(
        self,
        category_counts: Dict[str, int],
        severity_label: str
    ) -> Tuple[List[str], str]:
        recommendations = []
        bottles = category_counts.get("Plastic bottles", 0)
        bags = category_counts.get("Polyethylene carrier bags", 0)
        cups = category_counts.get("Plastic cups", 0)
        total = sum(category_counts.values())

        if bottles > 0:
            recommendations.append(
                f"Identified {bottles} rigid container(s). Recommended action: Deploy dedicated PET bottle recycling infrastructure and drainage trash booms."
            )
        if bags > 0:
            recommendations.append(
                f"Identified {bags} lightweight plastic film/bag(s). High wildlife entanglement and microplastic hazard: prioritize immediate manual retrieval."
            )
        if cups > 0:
            recommendations.append(
                f"Identified {cups} single-use cup(s). Recommended action: Coordinate with local concessionaires for circular reusable packaging programs."
            )
        if total == 0:
            recommendations.append(
                "No macro-plastic debris detected at the current threshold. Continue routine environmental monitoring."
            )
        else:
            if severity_label == "High":
                recommendations.append(
                    "High debris concentration detected: Schedule immediate multi-person cleanup crew intervention."
                )
            elif severity_label == "Medium":
                recommendations.append(
                    "Moderate debris concentration detected: Plan targeted community maintenance sweep within 48 hours."
                )

        impact_desc = (
            f"Detected {total} plastic debris artifact(s) with an overall {severity_label.lower()} environmental hazard index."
            if total > 0
            else "Clean shoreline/field profile. Zero macroscopic plastic contaminants identified."
        )

        return recommendations, impact_desc

    def _suppress_duplicates(
        self, detections: List[DetectionItem], iou_thresh: float = 0.60
    ) -> List[DetectionItem]:
        """Eliminate duplicate bounding box predictions overlapping heavily on the same object."""
        if len(detections) <= 1:
            return detections
        sorted_dets = sorted(detections, key=lambda d: d.confidence, reverse=True)
        keep = []
        for det in sorted_dets:
            overlap = False
            for kept in keep:
                xa = max(det.box.x, kept.box.x)
                ya = max(det.box.y, kept.box.y)
                xb = min(det.box.x + det.box.width, kept.box.x + kept.box.width)
                yb = min(det.box.y + det.box.height, kept.box.y + kept.box.height)
                inter_w = max(0.0, xb - xa)
                inter_h = max(0.0, yb - ya)
                inter_area = inter_w * inter_h
                area_det = det.box.width * det.box.height
                area_kept = kept.box.width * kept.box.height
                union = area_det + area_kept - inter_area
                iou = inter_area / union if union > 0 else 0.0
                if iou > iou_thresh:
                    overlap = True
                    break
            if not overlap:
                keep.append(det)
        return keep

    def analyze(
        self,
        image_bytes: bytes,
        filename: str = "uploaded_image.jpg",
        conf_threshold: Optional[float] = None
    ) -> AnalysisResponse:
        if not self.is_loaded:
            raise RuntimeError("YOLO model is not loaded. Check model file path.")

        conf = conf_threshold if conf_threshold is not None else settings.CONFIDENCE_THRESHOLD

        # Read image with PIL and fix orientation (EXIF)
        try:
            image = Image.open(io.BytesIO(image_bytes))
            image = ImageOps.exif_transpose(image).convert("RGB")
        except Exception as e:
            raise ValueError(f"Invalid image format: {e}")

        # Run inference with augment=True and trained resolution (512)
        results = self.model.predict(
            source=image,
            conf=conf,
            iou=settings.IOU_THRESHOLD,
            imgsz=settings.IMG_SIZE,
            augment=True,
            verbose=False,
        )
        result = results[0]
        boxes = result.boxes

        # Adaptive fallback: if no detections found at current threshold, probe lower
        if (boxes is None or len(boxes) == 0) and conf > 0.06:
            fallback_conf = 0.05
            results = self.model.predict(
                source=image,
                conf=fallback_conf,
                iou=settings.IOU_THRESHOLD,
                imgsz=settings.IMG_SIZE,
                augment=True,
                verbose=False,
            )
            result = results[0]
            boxes = result.boxes

        raw_detections: List[DetectionItem] = []

        if boxes is not None and len(boxes) > 0:
            for i, box in enumerate(boxes):
                cls_id = int(box.cls[0])
                raw_name = self.model.names[cls_id]
                canonical_name = self._canonical_category(raw_name)
                confidence = float(box.conf[0])

                # xyxyn: [xmin, ymin, xmax, ymax] normalized [0, 1]
                xyxyn = box.xyxyn[0].tolist()
                xmin = max(0.0, min(1.0, float(xyxyn[0])))
                ymin = max(0.0, min(1.0, float(xyxyn[1])))
                xmax = max(0.0, min(1.0, float(xyxyn[2])))
                ymax = max(0.0, min(1.0, float(xyxyn[3])))

                width = max(0.001, min(1.0 - xmin, xmax - xmin))
                height = max(0.001, min(1.0 - ymin, ymax - ymin))

                raw_detections.append(
                    DetectionItem(
                        id=f"det-{i + 1}",
                        category=canonical_name,
                        rawCategory=raw_name,
                        confidence=round(confidence, 3),
                        box=BoundingBox(
                            x=round(xmin, 4),
                            y=round(ymin, 4),
                            width=round(width, 4),
                            height=round(height, 4),
                        ),
                    )
                )

        # Apply multi-class NMS to remove duplicate overlapping predictions on same object
        detections = self._suppress_duplicates(raw_detections, iou_thresh=0.60)

        # Recompute category counts and confidences after suppression
        category_counts: Dict[str, int] = {}
        confidences: List[float] = []
        for det in detections:
            category_counts[det.category] = category_counts.get(det.category, 0) + 1
            confidences.append(det.confidence)

        count = len(detections)
        avg_confidence = round(sum(confidences) / count, 3) if count > 0 else 0.0
        severity_score, severity_label = self._calculate_severity(count, avg_confidence, category_counts)
        recommendations, environmental_impact = self._generate_recommendations(category_counts, severity_label)

        # Generate annotated image
        # Convert PIL to BGR OpenCV image
        image_cv2 = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
        annotated_cv2 = self._draw_annotations(image_cv2, detections)
        
        # Encode to JPEG
        encode_success, buffer = cv2.imencode(
            ".jpg",
            annotated_cv2,
            [int(cv2.IMWRITE_JPEG_QUALITY), 88]
        )
        annotated_b64 = None
        if encode_success:
            b64_str = base64.b64encode(buffer).decode("utf-8")
            annotated_b64 = f"data:image/jpeg;base64,{b64_str}"

        analysis_id = f"analysis-{datetime.now().strftime('%Y%m%d%H%M%S')}-{int(np.random.randint(1000, 9999))}"
        analyzed_at = datetime.now(timezone.utc).isoformat()

        report_summary = ReportSummary(
            totalItems=count,
            severityScore=severity_score,
            severityLabel=severity_label,
            averageConfidence=avg_confidence,
            categoryCounts=category_counts,
            recommendations=recommendations,
            environmentalImpact=environmental_impact,
        )

        return AnalysisResponse(
            id=analysis_id,
            fileName=filename,
            analyzedAt=analyzed_at,
            mode="yolov8",
            isSimulated=False,
            severityScore=severity_score,
            severityLabel=severity_label,
            averageConfidence=avg_confidence,
            detections=detections,
            categoryCounts=category_counts,
            annotatedImage=annotated_b64,
            report=report_summary,
        )

