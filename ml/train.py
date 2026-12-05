"""
YOLOv8 Fine-Tuning Script for PlastiScan AI
===========================================
Fine-tunes a lightweight YOLOv8 checkpoint on the unified 9-class dataset.
Training does not replace the production weights unless --deploy is supplied.

Best practices applied:
  - Defaults to the current lightweight project checkpoint (nano-sized) as a warm start
  - Uses laptop-friendly image size, batch size, workers, and early stopping
  - Evaluates on held-out test split when available, otherwise validation split
  - Keeps deployment opt-in so an unverified run cannot replace working weights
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
    base_model: str = str(ML_DIR / "model" / "best.pt"),
    epochs: int = 35,
    imgsz: int = 640,
    batch: int = 4,
    device: str = "",
    patience: int = 10,
    workers: int = 0,
    deploy: bool = False,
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
    if not base_model or (base_model.endswith(".pt") and not Path(base_model).exists()):
        # A model name such as yolov8n.pt is downloaded by Ultralytics if needed.
        if Path(base_model).is_absolute() or "/" in base_model or "\\" in base_model:
            raise FileNotFoundError(f"Base checkpoint not found: {base_model}")
    model = YOLO(base_model)

    results = model.train(
        data=str(data_yaml),
        epochs=epochs,
        patience=patience,
        imgsz=imgsz,
        batch=batch,
        device=device if device else None,  # Ultralytics selects CPU/CUDA automatically
        workers=workers,
        cache=False,
        amp=False if device.lower() == "cpu" else True,
        fraction=1.0,
        optimizer="auto",
        lr0=0.001,
        lrf=0.01,
        cos_lr=True,
        warmup_epochs=3.0,
        weight_decay=0.0005,
        # Augmentations tuned for outdoor/shoreline plastic waste
        mosaic=1.0,
        close_mosaic=10,
        mixup=0.05,
        copy_paste=0.0,
        degrees=5.0,
        scale=0.35,
        fliplr=0.5,
        hsv_h=0.015,
        hsv_s=0.6,
        hsv_v=0.4,
        # Outputs
        project=str(project_dir),
        name=run_name,
        exist_ok=False,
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

    target_weights = ML_DIR / "model" / "best.pt"
    if deploy:
        target_weights.parent.mkdir(parents=True, exist_ok=True)
        if target_weights.exists():
            backup_path = target_weights.with_name("best.pt.bak")
            shutil.copy2(target_weights, backup_path)
            print(f"Backed up previous weights to {backup_path}")
        shutil.copy2(best_weights, target_weights)
        print(f"Deployed new trained model to {target_weights}")
    else:
        print(f"Training complete. Candidate weights: {best_weights}")
        print("Review metrics and sample predictions, then rerun with --deploy to promote.")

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
        help="Path to the generated dataset/data.yaml (absolute dataset root)",
    )
    parser.add_argument("--model", type=str, default=str(ML_DIR / "model" / "best.pt"), help="Warm-start weights; use yolov8n.pt for COCO-pretrained nano")
    parser.add_argument("--epochs", type=int, default=35)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=4)
    parser.add_argument("--device", type=str, default="", help="CUDA device e.g. '0' or 'cpu'")
    parser.add_argument("--workers", type=int, default=0, help="Use 0 for Windows/laptop stability")
    parser.add_argument("--patience", type=int, default=10)
    parser.add_argument("--name", type=str, default="plastiscan_v2")
    parser.add_argument("--deploy", action="store_true", help="Back up and replace ml/model/best.pt after training")
    args = parser.parse_args()

    train(
        data_yaml=args.data,
        base_model=args.model,
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=args.device,
        patience=args.patience,
        workers=args.workers,
        deploy=args.deploy,
        run_name=args.name,
    )


if __name__ == "__main__":
    main()
