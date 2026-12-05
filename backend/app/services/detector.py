"""
Plastic Waste Detector Service (YOLOv8)
=======================================
Handles model loading, strict plastic-only class filtering, confidence handling,
duplicate suppression, OpenCV bounding-box annotation, and severity integration.
"""

import base64
import io
import logging
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageOps

from ..config import settings
from ..models.schemas import (
    AnalysisResponse,
    BoundingBox,
    DetectionItem,
    DeviceLocation,
    ReportSummary,
)
from .severity import calculate_severity, generate_recommendations

logger = logging.getLogger(__name__)

# Maps every supported plastic model label (9-class + legacy 3-class + TACO aliases)
# to (canonical_raw_key, frontend_display_category).
# Any class NOT in this dictionary (e.g. COCO classes like 'fish', 'person', 'car')
# is strictly ignored during inference so non-plastic detections are never returned.
PLASTIC_CLASS_MAP: Dict[str, Tuple[str, str]] = {
    # 9 target classes
    "plastic_bottle": ("plastic_bottle", "Plastic bottles"),
    "plastic bottle": ("plastic_bottle", "Plastic bottles"),
    "clear plastic bottle": ("plastic_bottle", "Plastic bottles"),
    "other plastic bottle": ("plastic_bottle", "Plastic bottles"),
    "pet bottle": ("plastic_bottle", "Plastic bottles"),
    "plastic_bag": ("plastic_bag", "Polyethylene carrier bags"),
    "plastic bag": ("plastic_bag", "Polyethylene carrier bags"),
    "single-use carrier bag": ("plastic_bag", "Polyethylene carrier bags"),
    "carrier bag": ("plastic_bag", "Polyethylene carrier bags"),
    "polythene_bag": ("polythene_bag", "Polyethylene carrier bags"),
    "polythene bag": ("polythene_bag", "Polyethylene carrier bags"),
    "polythene": ("polythene_bag", "Polyethylene carrier bags"),
    "plastic film": ("polythene_bag", "Polyethylene carrier bags"),
    "polypropylene bag": ("polythene_bag", "Polyethylene carrier bags"),
    "wrapper": ("wrapper", "Food & snack wrappers"),
    "plastic wrapper": ("wrapper", "Food & snack wrappers"),
    "food wrapper": ("wrapper", "Food & snack wrappers"),
    "crisp packet": ("wrapper", "Food & snack wrappers"),
    "other plastic wrapper": ("wrapper", "Food & snack wrappers"),
    "straw": ("straw", "Straws & micro-cutlery"),
    "plastic straw": ("straw", "Straws & micro-cutlery"),
    "styrofoam": ("styrofoam", "Expanded polystyrene (EPS)"),
    "styrofoam piece": ("styrofoam", "Expanded polystyrene (EPS)"),
    "foam cup": ("styrofoam", "Expanded polystyrene (EPS)"),
    "expanded polystyrene": ("styrofoam", "Expanded polystyrene (EPS)"),
    "eps": ("styrofoam", "Expanded polystyrene (EPS)"),
    "fishing_net": ("fishing_net", "Fishing nets"),
    "fishing net": ("fishing_net", "Fishing nets"),
    "fishing line": ("fishing_net", "Fishing nets"),
    "rope & strings": ("fishing_net", "Fishing nets"),
    "bottle_cap": ("bottle_cap", "Other plastics"),
    "bottle cap": ("bottle_cap", "Other plastics"),
    "plastic bottle cap": ("bottle_cap", "Other plastics"),
    "plastic lid": ("bottle_cap", "Other plastics"),
    "other_plastic": ("other_plastic", "Other plastics"),
    "other plastic": ("other_plastic", "Other plastics"),
    "plastic cup": ("other_plastic", "Other plastics"),
    "disposable plastic cup": ("other_plastic", "Other plastics"),
    "plastic utensils": ("other_plastic", "Other plastics"),
    "plastic container": ("other_plastic", "Other plastics"),
}

# Human-friendly short box labels drawn on annotated images
BOX_DISPLAY_LABELS: Dict[str, str] = {
    "plastic_bottle": "Plastic Bottle",
    "plastic_bag": "Plastic Bag",
    "polythene_bag": "Polythene Bag",
    "wrapper": "Wrapper",
    "straw": "Straw",
    "styrofoam": "Styrofoam",
    "fishing_net": "Fishing Net",
    "bottle_cap": "Bottle Cap",
    "other_plastic": "Other Plastic",
}

# Distinct BGR colors for OpenCV bounding boxes
CLASS_COLORS_BGR: Dict[str, Tuple[int, int, int]] = {
    "plastic_bottle": (165, 191, 0),    # Teal
    "plastic_bag": (0, 176, 255),       # Amber
    "polythene_bag": (0, 140, 255),     # Deep Orange-Amber
    "wrapper": (203, 108, 88),          # Indigo
    "straw": (154, 169, 34),            # Sea Green
    "styrofoam": (67, 112, 255),        # Coral
    "fishing_net": (154, 169, 117),     # Sage
    "bottle_cap": (196, 130, 66),       # Steel Blue
    "other_plastic": (178, 166, 154),   # Slate
}


class PlasticDetector:
    """Singleton YOLOv8 detector dedicated exclusively to plastic pollution imagery."""

    _instance: Optional["PlasticDetector"] = None

    def __init__(self) -> None:
        self.model = None
        self.classes: List[str] = []
        self.is_plastic_model: bool = False
        self._load_model()

    @classmethod
    def get_instance(cls) -> "PlasticDetector":
        if cls._instance is None:
            cls._instance = PlasticDetector()
        return cls._instance

    def _load_model(self) -> None:
        try:
            from ultralytics import YOLO

            model_path = settings.MODEL_PATH
            if not model_path.exists():
                raise FileNotFoundError(f"Model weights not found at: {model_path}")

            logger.info("Loading YOLOv8 plastic model from: %s", model_path)
            self.model = YOLO(str(model_path))
            self.classes = list(self.model.names.values())

            # Verify whether loaded weights are plastic-trained or generic 80-class COCO
            lowered = {c.lower().strip() for c in self.classes}
            if len(self.classes) >= 50 and "person" in lowered and "bicycle" in lowered:
                self.is_plastic_model = False
                logger.warning(
                    "CRITICAL: Loaded model (%s) appears to be generic COCO weights, NOT a fine-tuned plastic waste model! "
                    "Non-plastic detections will be filtered out, but please train and deploy ml/model/best.pt using ml/train.py.",
                    model_path,
                )
            else:
                self.is_plastic_model = any(
                    self._map_plastic_class(c) is not None for c in self.classes
                )
                logger.info(
                    "YOLOv8 plastic model loaded successfully. Classes (%d): %s",
                    len(self.classes),
                    self.classes,
                )
        except Exception as exc:
            logger.error("Failed to load YOLO model: %s", exc, exc_info=True)
            self.model = None
            self.classes = []
            self.is_plastic_model = False

    @property
    def is_loaded(self) -> bool:
        return self.model is not None

    @staticmethod
    def _map_plastic_class(raw_name: str) -> Optional[Tuple[str, str]]:
        """
        Return (canonical_raw_key, frontend_display_category) if raw_name is a recognized
        plastic waste class; otherwise return None so non-plastic classes are filtered out.
        """
        clean = raw_name.lower().strip()
        if clean in PLASTIC_CLASS_MAP:
            return PLASTIC_CLASS_MAP[clean]
        clean_underscored = clean.replace(" ", "_")
        if clean_underscored in PLASTIC_CLASS_MAP:
            return PLASTIC_CLASS_MAP[clean_underscored]
        clean_spaced = clean.replace("_", " ")
        if clean_spaced in PLASTIC_CLASS_MAP:
            return PLASTIC_CLASS_MAP[clean_spaced]
        return None

    @staticmethod
    def _suppress_duplicates(
        detections: List[DetectionItem], iou_thresh: float = 0.55
    ) -> List[DetectionItem]:
        """Apply cross-class NMS so overlapping boxes on the same object are deduplicated."""
        if len(detections) <= 1:
            return detections
        sorted_dets = sorted(detections, key=lambda d: d.confidence, reverse=True)
        keep: List[DetectionItem] = []
        for det in sorted_dets:
            overlap = False
            for kept in keep:
                xa = max(det.box.x, kept.box.x)
                ya = max(det.box.y, kept.box.y)
                xb = min(det.box.x + det.box.width, kept.box.x + kept.box.width)
                yb = min(det.box.y + det.box.height, kept.box.y + kept.box.height)
                inter_area = max(0.0, xb - xa) * max(0.0, yb - ya)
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

    @staticmethod
    def _draw_annotations(
        image_bgr: np.ndarray, detections: List[DetectionItem]
    ) -> np.ndarray:
        """Draw crisp, readable bounding boxes and class badges using OpenCV."""
        annotated = image_bgr.copy()
        h, w = annotated.shape[:2]
        thickness = max(2, int(round(min(w, h) / 320.0)))
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = max(0.45, min(0.85, min(w, h) / 850.0))
        text_thickness = max(1, thickness - 1)

        for det in detections:
            color = CLASS_COLORS_BGR.get(det.rawCategory, (0, 200, 100))
            x1 = max(0, int(det.box.x * w))
            y1 = max(0, int(det.box.y * h))
            x2 = min(w - 1, int((det.box.x + det.box.width) * w))
            y2 = min(h - 1, int((det.box.y + det.box.height) * h))

            cv2.rectangle(annotated, (x1, y1), (x2, y2), color, thickness)

            short_name = BOX_DISPLAY_LABELS.get(det.rawCategory, det.category)
            label = f"{short_name} {int(round(det.confidence * 100))}%"
            (text_w, text_h), baseline = cv2.getTextSize(
                label, font, font_scale, text_thickness
            )

            pad_x, pad_y = 6, 4
            badge_h = text_h + baseline + pad_y * 2
            # Place badge above the box if space permits; otherwise place neatly inside top of box
            if y1 >= badge_h:
                badge_y1 = y1 - badge_h
                badge_y2 = y1
            else:
                badge_y1 = y1
                badge_y2 = min(h - 1, y1 + badge_h)

            badge_x2 = min(w - 1, x1 + text_w + pad_x * 2)
            cv2.rectangle(annotated, (x1, badge_y1), (badge_x2, badge_y2), color, -1)

            text_y = badge_y2 - baseline - pad_y
            cv2.putText(
                annotated,
                label,
                (x1 + pad_x, max(text_h + 2, text_y)),
                font,
                font_scale,
                (255, 255, 255),
                text_thickness,
                lineType=cv2.LINE_AA,
            )

        return annotated

    def analyze(
        self,
        image_bytes: bytes,
        filename: str = "uploaded_image.jpg",
        conf_threshold: Optional[float] = None,
        device_location: Optional[DeviceLocation] = None,
    ) -> AnalysisResponse:
        """Run plastic-only YOLOv8 inference, calculate severity, and render annotated JPEG."""
        if not self.is_loaded or self.model is None:
            raise RuntimeError("YOLO model is not loaded. Check MODEL_PATH configuration.")

        # A moderately low default helps retain small, partially occluded litter.
        # Keep an explicit API threshold authoritative; otherwise cap the configured
        # default at 0.12 so the common 0.25 setting does not discard weak candidates.
        conf = (
            float(conf_threshold)
            if conf_threshold is not None
            else min(float(settings.CONFIDENCE_THRESHOLD), 0.12)
        )
        conf = max(0.01, min(0.95, conf))

        try:
            image = Image.open(io.BytesIO(image_bytes))
            image = ImageOps.exif_transpose(image).convert("RGB")
        except Exception as exc:
            raise ValueError(f"Invalid image format: {exc}") from exc

        results = self.model.predict(
            source=image,
            conf=conf,
            # A larger inference canvas improves recall for small objects. Keep an
            # environment-configured larger size, but avoid running below 960 here.
            imgsz=max(int(settings.IMG_SIZE), 960),
            # Raising NMS IoU allows more nearby/overlapping litter instances through.
            iou=max(float(settings.IOU_THRESHOLD), 0.65),
            max_det=1000,
            augment=settings.USE_TTA,
            verbose=False,
        )
        boxes = results[0].boxes if results else None

        raw_detections: List[DetectionItem] = []
        if boxes is not None and len(boxes) > 0:
            for box in boxes:
                cls_id = int(box.cls[0])
                model_cls_name = str(self.model.names[cls_id])

                # Strict plastic-only class filter
                mapped = self._map_plastic_class(model_cls_name)
                if mapped is None:
                    logger.debug("Filtered non-plastic class: %s", model_cls_name)
                    continue

                canonical_raw, canonical_category = mapped
                confidence = float(box.conf[0])
                if confidence < conf:
                    continue

                xyxyn = box.xyxyn[0].tolist()
                xmin = max(0.0, min(1.0, float(xyxyn[0])))
                ymin = max(0.0, min(1.0, float(xyxyn[1])))
                xmax = max(0.0, min(1.0, float(xyxyn[2])))
                ymax = max(0.0, min(1.0, float(xyxyn[3])))

                width = max(0.001, min(1.0 - xmin, xmax - xmin))
                height = max(0.001, min(1.0 - ymin, ymax - ymin))

                raw_detections.append(
                    DetectionItem(
                        id=f"det-{len(raw_detections) + 1}",
                        category=canonical_category,
                        rawCategory=canonical_raw,
                        confidence=round(confidence, 3),
                        box=BoundingBox(
                            x=round(xmin, 4),
                            y=round(ymin, 4),
                            width=round(width, 4),
                            height=round(height, 4),
                        ),
                    )
                )

        # Ultralytics already performs NMS. This final cross-class guard is only for
        # near-identical boxes on the same item; a high threshold avoids removing
        # distinct, adjacent pieces of litter.
        detections = self._suppress_duplicates(raw_detections, iou_thresh=0.80)
        # Re-index IDs cleanly after NMS
        for idx, det in enumerate(detections, start=1):
            det.id = f"det-{idx}"

        category_counts: Dict[str, int] = {}
        confidences: List[float] = []
        for det in detections:
            category_counts[det.category] = category_counts.get(det.category, 0) + 1
            confidences.append(det.confidence)

        count = len(detections)
        avg_confidence = round(sum(confidences) / count, 3) if count > 0 else 0.0

        severity = calculate_severity(detections, avg_confidence)
        recommendations, environmental_impact = generate_recommendations(
            category_counts, severity
        )

        # Render annotated JPEG image
        image_bgr = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
        annotated_bgr = self._draw_annotations(image_bgr, detections)
        encode_ok, buffer = cv2.imencode(
            ".jpg", annotated_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 90]
        )
        annotated_b64 = (
            f"data:image/jpeg;base64,{base64.b64encode(buffer).decode('utf-8')}"
            if encode_ok
            else None
        )

        analysis_id = f"analysis-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}"
        analyzed_at = datetime.now(timezone.utc).isoformat()

        report_summary = ReportSummary(
            totalItems=count,
            severityScore=severity.score,
            severityLabel=severity.label,
            averageConfidence=avg_confidence,
            areaDensity=severity.area_density,
            categoryCounts=category_counts,
            recommendations=recommendations,
            environmentalImpact=environmental_impact,
            deviceLocation=device_location,
        )

        return AnalysisResponse(
            id=analysis_id,
            fileName=filename,
            analyzedAt=analyzed_at,
            mode="yolov8",
            isSimulated=False,
            severityScore=severity.score,
            severityLabel=severity.label,
            averageConfidence=avg_confidence,
            areaDensity=severity.area_density,
            detections=detections,
            categoryCounts=category_counts,
            deviceLocation=device_location,
            annotatedImage=annotated_b64,
            report=report_summary,
        )
