"""
Model Verification & Inference Check Script
===========================================
Tests the deployed ml/model/best.pt on a sample image or validation dataset
and prints detected classes, confidence scores, and bounding boxes.

Usage:
  python ml/evaluate.py --image path/to/plastic_bottles.jpg --conf 0.25
  python ml/evaluate.py --data ml/dataset/data.yaml
"""

import argparse
import os
from pathlib import Path

ML_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = ML_DIR.parent

YOLO_CONFIG_DIR = PROJECT_ROOT / ".yolo" / "Ultralytics"
YOLO_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("YOLO_CONFIG_DIR", str(YOLO_CONFIG_DIR.parent))


def main():
    parser = argparse.ArgumentParser(description="Verify trained plastic waste YOLOv8 model")
    parser.add_argument("--weights", type=Path, default=ML_DIR / "model" / "best.pt")
    parser.add_argument("--image", type=Path, default=None, help="Test image path")
    parser.add_argument("--data", type=Path, default=None, help="Optional data.yaml for full validation")
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--imgsz", type=int, default=640)
    args = parser.parse_args()

    from ultralytics import YOLO

    if not args.weights.exists():
        raise FileNotFoundError(f"Weights file not found: {args.weights}")

    model = YOLO(str(args.weights))
    print(f"Loaded model: {args.weights}")
    print(f"Classes ({len(model.names)}): {model.names}")

    if args.data:
        metrics = model.val(data=str(args.data), imgsz=args.imgsz)
        print(f"Validation mAP50={metrics.box.map50:.4f}, mAP50-95={metrics.box.map:.4f}")

    if args.image:
        if not args.image.exists():
            raise FileNotFoundError(f"Test image not found: {args.image}")
        results = model.predict(
            source=str(args.image),
            conf=args.conf,
            imgsz=args.imgsz,
            save=True,
            project=str(PROJECT_ROOT / "runs" / "detect"),
            name="verify",
            exist_ok=True,
        )
        res = results[0]
        print(f"\nDetections on {args.image.name} (conf >= {args.conf}):")
        if res.boxes is None or len(res.boxes) == 0:
            print("  No plastic waste detected.")
        else:
            for box in res.boxes:
                cls_name = model.names[int(box.cls[0])]
                conf = float(box.conf[0])
                xyxy = [round(v, 1) for v in box.xyxy[0].tolist()]
                print(f"  - {cls_name:16s} | conf={conf:.3f} | box={xyxy}")
        print(f"Saved visual output under {PROJECT_ROOT / 'runs' / 'detect' / 'verify'}")


if __name__ == "__main__":
    main()
