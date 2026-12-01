"""
YOLOv8 Fine-Tuning Script for PlastiScan AI
===========================================
Fine-tunes YOLOv8s (or YOLOv8m) on the unified 9-class plastic waste dataset
and automatically promotes the trained `best.pt` to `ml/model/best.pt`.

Best practices applied:
  - Starts from yolov8s.pt (far better small-object & bottle/straw recall than yolov8n)
  - Trains on 100% of dataset (fraction=1.0) at 640x640 resolution
  - Uses AdamW + Cosine LR schedule + warmup + early stopping (patience=20)
  - Uses copy_paste & mixup augmentations to boost underrepresented plastic classes
  - Evaluates on held-out test split and saves confusion matrix & curves to ml/results/
"""

import argparse
import os
import shutil
from pathlib import Path

ML_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = ML_DIR.parent

# Keep Ultralytics settings inside workspace
YOLO_CONFIG_DIR = PROJECT_ROOT / ".yolo" / "Ultralytics"
YOLO_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("YOLO_CONFIG_DIR", str(YOLO_CONFIG_DIR.parent))


def train(
    data_yaml: Path,
    base_model: str = "yolov8s.pt",
    epochs: int = 80,
    imgsz: int = 640,
    batch: int = 16,
    device: str = "",
    patience: int = 20,
    project_dir: Path = PROJECT_ROOT / "runs" / "detect",
    run_name: str = "plastiscan_v2",
) -> Path:
    from ultralytics import YOLO

    if not data_yaml.exists():
        raise FileNotFoundError(
            f"Dataset config not found at {data_yaml}. "
            "Run ml/prepare_dataset.py first to build ml/dataset/data.yaml."
        )

    print(f"Starting YOLOv8 fine-tuning with base={base_model}, data={data_yaml}")
    model = YOLO(base_model)

    results = model.train(
        data=str(data_yaml),
        epochs=epochs,
        patience=patience,
        imgsz=imgsz,
        batch=batch,
        device=device if device else None,
        fraction=1.0,              # Use 100% of training images
        optimizer="AdamW",
        lr0=0.002,
        lrf=0.01,
        cos_lr=True,
        warmup_epochs=3.0,
        weight_decay=0.0005,
        # Augmentations tuned for outdoor/shoreline plastic waste
        mosaic=1.0,
        close_mosaic=10,
        mixup=0.10,
        copy_paste=0.10,
        degrees=15.0,
        scale=0.5,
        fliplr=0.5,
        hsv_h=0.015,
        hsv_s=0.6,
        hsv_v=0.4,
        # Outputs
        project=str(project_dir),
        name=run_name,
        exist_ok=True,
        plots=True,
        save=True,
        val=True,
    )

    save_dir = Path(results.save_dir)
    best_weights = save_dir / "weights" / "best.pt"
    if not best_weights.exists():
        raise FileNotFoundError(f"Expected trained weights at {best_weights}, but none found.")

    # Evaluate best model on test split (or val if test is not defined)
    best_model = YOLO(str(best_weights))
    try:
        metrics = best_model.val(data=str(data_yaml), split="test", imgsz=imgsz)
    except Exception:
        metrics = best_model.val(data=str(data_yaml), split="val", imgsz=imgsz)

    print(
        f"\nEvaluation Summary -> mAP50: {metrics.box.map50:.4f}, "
        f"mAP50-95: {metrics.box.map:.4f}, "
        f"Precision: {metrics.box.mp:.4f}, Recall: {metrics.box.mr:.4f}"
    )

    # Deploy new best.pt into ml/model/best.pt (backing up previous model)
    target_dir = ML_DIR / "model"
    target_dir.mkdir(parents=True, exist_ok=True)
    target_weights = target_dir / "best.pt"
    if target_weights.exists():
        backup_path = target_dir / "best.pt.bak"
        shutil.copy2(target_weights, backup_path)
        print(f"Backed up previous weights to {backup_path}")

    shutil.copy2(best_weights, target_weights)
    print(f"Deployed new trained model to {target_weights}")

    # Copy evaluation artifacts to ml/results/
    results_dir = ML_DIR / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    for artifact in ["results.png", "confusion_matrix.png", "confusion_matrix_normalized.png", "PR_curve.png", "F1_curve.png"]:
        src = save_dir / artifact
        if src.exists():
            shutil.copy2(src, results_dir / artifact)

    return target_weights


def main():
    parser = argparse.ArgumentParser(description="Train YOLOv8s for PlastiScan AI")
    parser.add_argument(
        "--data",
        type=Path,
        default=ML_DIR / "dataset" / "data.yaml",
        help="Path to dataset data.yaml",
    )
    parser.add_argument("--model", type=str, default="yolov8s.pt", help="Pretrained base weights (yolov8s.pt or yolov8m.pt)")
    parser.add_argument("--epochs", type=int, default=80)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--device", type=str, default="", help="CUDA device e.g. '0' or 'cpu'")
    parser.add_argument("--patience", type=int, default=20)
    parser.add_argument("--name", type=str, default="plastiscan_v2")
    args = parser.parse_args()

    train(
        data_yaml=args.data,
        base_model=args.model,
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=args.device,
        patience=args.patience,
        run_name=args.name,
    )


if __name__ == "__main__":
    main()
