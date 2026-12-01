"""
Dataset Preparation & Unification Script for PlastiScan AI
==========================================================
Builds a clean, unified 9-class YOLOv8 detection dataset from:
  1. TACO (Trash Annotations in Context) COCO JSON + images
  2. One or more Roboflow / YOLO-format plastic waste datasets (including
     fixing mixed detection+segmentation polygon rows that cause Ultralytics warnings)

Unified 9 Classes (matching ml/data.yaml):
  0: plastic_bottle
  1: plastic_bag
  2: polythene_bag
  3: wrapper
  4: straw
  5: styrofoam
  6: other_plastic
  7: fishing_net
  8: bottle_cap

Usage examples:
  # 1) Convert local TACO annotations.json + images:
  python ml/prepare_dataset.py --taco-dir ./raw_data/TACO/data

  # 2) Download & merge a Roboflow YOLOv8 dataset + TACO:
  python ml/prepare_dataset.py --taco-dir ./raw_data/TACO/data --roboflow-key YOUR_KEY

  # 3) Merge an already-downloaded Roboflow YOLOv8 export folder:
  python ml/prepare_dataset.py --yolo-dirs ./raw_data/Plastic-Waste-2
"""

import argparse
import json
import os
import random
import shutil
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import yaml
from PIL import Image

UNIFIED_CLASSES: List[str] = [
    "plastic_bottle",  # 0
    "plastic_bag",     # 1
    "polythene_bag",   # 2
    "wrapper",         # 3
    "straw",           # 4
    "styrofoam",       # 5
    "other_plastic",   # 6
    "fishing_net",     # 7
    "bottle_cap",      # 8
]
CLASS_TO_ID: Dict[str, int] = {name: idx for idx, name in enumerate(UNIFIED_CLASSES)}

# Mapping from TACO 60 fine-grained categories & common Roboflow/TrashNet names
# into the 9 unified plastic classes. Return None to drop non-plastic items (glass, metal, paper).
RAW_NAME_TO_UNIFIED: Dict[str, Optional[str]] = {
    # Bottles
    "clear plastic bottle": "plastic_bottle",
    "other plastic bottle": "plastic_bottle",
    "plastic bottle": "plastic_bottle",
    "pet bottle": "plastic_bottle",
    "water bottle": "plastic_bottle",
    "bottle": "plastic_bottle",
    "plastic_bottle": "plastic_bottle",
    # Carrier bags
    "single-use carrier bag": "plastic_bag",
    "plastic bag": "plastic_bag",
    "carrier bag": "plastic_bag",
    "garbage bag": "plastic_bag",
    "trash bag": "plastic_bag",
    "plastic_bag": "plastic_bag",
    "bag": "plastic_bag",
    # Polythene / thin film bags
    "polypropylene bag": "polythene_bag",
    "plastic film": "polythene_bag",
    "polythene bag": "polythene_bag",
    "polythene_bag": "polythene_bag",
    "polythene": "polythene_bag",
    "produce bag": "polythene_bag",
    # Wrappers & sachets
    "crisp packet": "wrapper",
    "other plastic wrapper": "wrapper",
    "plastic wrapper": "wrapper",
    "food wrapper": "wrapper",
    "snack wrapper": "wrapper",
    "wrapper": "wrapper",
    "sachet": "wrapper",
    "candy wrapper": "wrapper",
    # Straws
    "plastic straw": "straw",
    "straw": "straw",
    "drinking straw": "straw",
    # Styrofoam / EPS
    "styrofoam piece": "styrofoam",
    "foam cup": "styrofoam",
    "foam food container": "styrofoam",
    "styrofoam": "styrofoam",
    "expanded polystyrene": "styrofoam",
    "eps": "styrofoam",
    "polystyrene": "styrofoam",
    # Fishing gear
    "rope & strings": "fishing_net",
    "fishing net": "fishing_net",
    "fishing_net": "fishing_net",
    "fishing line": "fishing_net",
    "net": "fishing_net",
    # Bottle caps & lids
    "plastic bottle cap": "bottle_cap",
    "plastic lid": "bottle_cap",
    "bottle cap": "bottle_cap",
    "bottle_cap": "bottle_cap",
    "cap": "bottle_cap",
    # Other plastics
    "other plastic": "other_plastic",
    "other_plastic": "other_plastic",
    "disposable plastic cup": "other_plastic",
    "other plastic cup": "other_plastic",
    "plastic cup": "other_plastic",
    "plastic utensils": "other_plastic",
    "disposable food container": "other_plastic",
    "other plastic container": "other_plastic",
    "plastic glooves": "other_plastic",
    "plastic gloves": "other_plastic",
    "tupperware": "other_plastic",
    "spread tub": "other_plastic",
    "six pack rings": "other_plastic",
    "squeeze tube": "other_plastic",
    "cigarette": None,  # Exclude non-macro-plastic categories
    "glass bottle": None,
    "broken glass": None,
    "drink can": None,
    "food can": None,
    "aluminium foil": None,
    "cardboard": None,
    "paper": None,
    "paper cup": None,
    "metal bottle cap": None,
    "unlabeled litter": None,
}


def map_class_name(raw_name: str) -> Optional[int]:
    """Map a source dataset label string to a unified class ID (0..8) or None if non-plastic."""
    key = raw_name.strip().lower().replace("_", " ")
    if key in RAW_NAME_TO_UNIFIED:
        target = RAW_NAME_TO_UNIFIED[key]
        return CLASS_TO_ID[target] if target is not None else None

    key_underscore = raw_name.strip().lower()
    if key_underscore in RAW_NAME_TO_UNIFIED:
        target = RAW_NAME_TO_UNIFIED[key_underscore]
        return CLASS_TO_ID[target] if target is not None else None

    # Keyword fallbacks for unknown plastic-only datasets
    if "glass" in key or "metal" in key or "paper" in key or "cardboard" in key or "alum" in key:
        return None
    if "cap" in key or "lid" in key:
        return CLASS_TO_ID["bottle_cap"]
    if "bottle" in key:
        return CLASS_TO_ID["plastic_bottle"]
    if "poly" in key or "film" in key:
        return CLASS_TO_ID["polythene_bag"]
    if "bag" in key:
        return CLASS_TO_ID["plastic_bag"]
    if "wrap" in key or "packet" in key or "pouch" in key:
        return CLASS_TO_ID["wrapper"]
    if "straw" in key:
        return CLASS_TO_ID["straw"]
    if "styro" in key or "foam" in key or "eps" in key:
        return CLASS_TO_ID["styrofoam"]
    if "net" in key or "fishing" in key or "rope" in key:
        return CLASS_TO_ID["fishing_net"]
    if "plastic" in key or "cup" in key or "container" in key or "utensil" in key:
        return CLASS_TO_ID["other_plastic"]
    return None


def _clamp_box(cx: float, cy: float, w: float, h: float) -> Optional[Tuple[float, float, float, float]]:
    """Validate and clamp normalized YOLO box coordinates."""
    if w <= 0.002 or h <= 0.002:
        return None
    cx = max(0.0, min(1.0, cx))
    cy = max(0.0, min(1.0, cy))
    w = max(0.002, min(1.0, w))
    h = max(0.002, min(1.0, h))
    # Ensure box stays inside [0, 1]
    x1 = max(0.0, cx - w / 2.0)
    y1 = max(0.0, cy - h / 2.0)
    x2 = min(1.0, cx + w / 2.0)
    y2 = min(1.0, cy + h / 2.0)
    nw, nh = x2 - x1, y2 - y1
    if nw <= 0.002 or nh <= 0.002:
        return None
    return ((x1 + x2) / 2.0, (y1 + y2) / 2.0, nw, nh)


def parse_yolo_label_file(
    label_path: Path,
    source_names: Dict[int, str],
) -> List[Tuple[int, float, float, float, float]]:
    """
    Parse a YOLO label file, converting any polygon segmentation rows (>5 values)
    into clean bounding boxes and remapping class IDs.
    """
    boxes: List[Tuple[int, float, float, float, float]] = []
    if not label_path.exists():
        return boxes

    for line in label_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        parts = line.strip().split()
        if len(parts) < 5:
            continue
        try:
            src_cls_id = int(float(parts[0]))
        except ValueError:
            continue

        raw_name = source_names.get(src_cls_id, "")
        target_id = map_class_name(raw_name)
        if target_id is None:
            continue

        coords = [float(v) for v in parts[1:]]
        if len(coords) == 4:
            cx, cy, w, h = coords
        elif len(coords) >= 6 and len(coords) % 2 == 0:
            # Convert polygon segmentation points (x1 y1 x2 y2 ...) to tight bbox
            xs = coords[0::2]
            ys = coords[1::2]
            x1, x2 = min(xs), max(xs)
            y1, y2 = min(ys), max(ys)
            cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
            w, h = x2 - x1, y2 - y1
        else:
            continue

        clamped = _clamp_box(cx, cy, w, h)
        if clamped is not None:
            boxes.append((target_id, *clamped))

    return boxes


def collect_taco_samples(taco_dir: Path) -> List[Tuple[Path, List[Tuple[int, float, float, float, float]]]]:
    """Convert TACO COCO annotations.json into (image_path, yolo_boxes) pairs."""
    ann_path = taco_dir / "annotations.json"
    if not ann_path.exists():
        raise FileNotFoundError(f"TACO annotations.json not found at {ann_path}")

    with ann_path.open("r", encoding="utf-8") as f:
        coco = json.load(f)

    cat_map: Dict[int, Optional[int]] = {}
    for cat in coco.get("categories", []):
        cat_map[cat["id"]] = map_class_name(cat["name"])

    img_info = {img["id"]: img for img in coco.get("images", [])}
    anns_by_img: Dict[int, List[dict]] = {}
    for ann in coco.get("annotations", []):
        anns_by_img.setdefault(ann["image_id"], []).append(ann)

    samples: List[Tuple[Path, List[Tuple[int, float, float, float, float]]]] = []
    for img_id, info in img_info.items():
        img_path = taco_dir / info["file_name"]
        if not img_path.exists():
            continue

        w_img = float(info.get("width") or 0)
        h_img = float(info.get("height") or 0)
        if w_img <= 0 or h_img <= 0:
            try:
                with Image.open(img_path) as im:
                    w_img, h_img = im.size
            except Exception:
                continue

        yolo_boxes: List[Tuple[int, float, float, float, float]] = []
        for ann in anns_by_img.get(img_id, []):
            target_id = cat_map.get(ann["category_id"])
            if target_id is None:
                continue
            bx, by, bw, bh = ann.get("bbox", [0, 0, 0, 0])
            cx = (bx + bw / 2.0) / w_img
            cy = (by + bh / 2.0) / h_img
            nw = bw / w_img
            nh = bh / h_img
            clamped = _clamp_box(cx, cy, nw, nh)
            if clamped is not None:
                yolo_boxes.append((target_id, *clamped))

        samples.append((img_path, yolo_boxes))

    return samples


def collect_yolo_dir_samples(yolo_dir: Path) -> List[Tuple[Path, List[Tuple[int, float, float, float, float]]]]:
    """Load an existing YOLOv8-formatted dataset directory and remap/clean its annotations."""
    data_yaml = yolo_dir / "data.yaml"
    if not data_yaml.exists():
        raise FileNotFoundError(f"data.yaml not found in {yolo_dir}")

    cfg = yaml.safe_load(data_yaml.read_text(encoding="utf-8"))
    raw_names = cfg.get("names", {})
    if isinstance(raw_names, list):
        source_names = {i: name for i, name in enumerate(raw_names)}
    else:
        source_names = {int(k): v for k, v in raw_names.items()}

    samples: List[Tuple[Path, List[Tuple[int, float, float, float, float]]]] = []
    img_exts = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}

    for split_dir in [yolo_dir / "train", yolo_dir / "valid", yolo_dir / "val", yolo_dir / "test"]:
        images_dir = split_dir / "images"
        labels_dir = split_dir / "labels"
        if not images_dir.exists():
            continue

        for img_path in images_dir.iterdir():
            if img_path.suffix.lower() not in img_exts:
                continue
            label_path = labels_dir / f"{img_path.stem}.txt"
            boxes = parse_yolo_label_file(label_path, source_names)
            samples.append((img_path, boxes))

    return samples


def download_roboflow_dataset(api_key: str, workspace: str, project: str, version: int, out_dir: Path) -> Path:
    """Download a Roboflow dataset in YOLOv8 format."""
    from roboflow import Roboflow

    rf = Roboflow(api_key=api_key)
    ds = rf.workspace(workspace).project(project).version(version).download(
        "yolov8", location=str(out_dir)
    )
    return Path(ds.location)


def build_unified_dataset(
    samples: List[Tuple[Path, List[Tuple[int, float, float, float, float]]]],
    output_dir: Path,
    train_ratio: float = 0.80,
    val_ratio: float = 0.15,
    max_background_ratio: float = 0.08,
    seed: int = 42,
) -> None:
    """Write clean train/val/test split with validated images, labels, and data.yaml."""
    rng = random.Random(seed)

    positive = [(p, b) for p, b in samples if len(b) > 0]
    background = [(p, b) for p, b in samples if len(b) == 0]

    max_bg = int(len(positive) * max_background_ratio)
    rng.shuffle(background)
    kept_bg = background[:max_bg]

    all_samples = positive + kept_bg
    rng.shuffle(all_samples)

    if not all_samples:
        raise RuntimeError("No valid training samples found after filtering.")

    n_total = len(all_samples)
    n_train = int(n_total * train_ratio)
    n_val = int(n_total * val_ratio)

    splits = {
        "train": all_samples[:n_train],
        "val": all_samples[n_train : n_train + n_val],
        "test": all_samples[n_train + n_val :],
    }

    if output_dir.exists():
        shutil.rmtree(output_dir)

    class_counter: Counter = Counter()

    for split_name, items in splits.items():
        img_out = output_dir / split_name / "images"
        lbl_out = output_dir / split_name / "labels"
        img_out.mkdir(parents=True, exist_ok=True)
        lbl_out.mkdir(parents=True, exist_ok=True)

        for idx, (src_img, boxes) in enumerate(items):
            # Verify image is readable before copying
            try:
                with Image.open(src_img) as im:
                    im.verify()
            except Exception:
                continue

            unique_stem = f"{split_name}_{idx:06d}_{src_img.stem[:32]}"
            dst_img = img_out / f"{unique_stem}{src_img.suffix.lower()}"
            dst_lbl = lbl_out / f"{unique_stem}.txt"

            shutil.copy2(src_img, dst_img)
            with dst_lbl.open("w", encoding="utf-8") as f:
                for cls_id, cx, cy, w, h in boxes:
                    f.write(f"{cls_id} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}\n")
                    class_counter[UNIFIED_CLASSES[cls_id]] += 1

    # Write dataset-local data.yaml
    yaml_cfg = {
        "path": str(output_dir.resolve()),
        "train": "train/images",
        "val": "val/images",
        "test": "test/images",
        "nc": len(UNIFIED_CLASSES),
        "names": {i: name for i, name in enumerate(UNIFIED_CLASSES)},
    }
    with (output_dir / "data.yaml").open("w", encoding="utf-8") as f:
        yaml.safe_dump(yaml_cfg, f, sort_keys=False)

    print(f"\nUnified dataset built at: {output_dir.resolve()}")
    print(f"Total images: {n_total} (positive={len(positive)}, background={len(kept_bg)})")
    print(f"Splits -> train: {len(splits['train'])}, val: {len(splits['val'])}, test: {len(splits['test'])}")
    print("Class instance distribution:")
    for name in UNIFIED_CLASSES:
        print(f"  - {name:16s}: {class_counter.get(name, 0)}")


def main():
    parser = argparse.ArgumentParser(description="Prepare unified 9-class plastic waste YOLOv8 dataset")
    parser.add_argument("--taco-dir", type=Path, default=None, help="Path to TACO data directory containing annotations.json")
    parser.add_argument("--yolo-dirs", type=Path, nargs="*", default=[], help="One or more YOLOv8 dataset folders to merge")
    parser.add_argument("--roboflow-key", type=str, default=os.getenv("ROBOFLOW_API_KEY"), help="Optional Roboflow API key to download plastic-waste dataset")
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parent / "dataset", help="Output dataset directory")
    args = parser.parse_args()

    all_samples: List[Tuple[Path, List[Tuple[int, float, float, float, float]]]] = []

    if args.taco_dir:
        print(f"Loading TACO dataset from {args.taco_dir} ...")
        taco_samples = collect_taco_samples(args.taco_dir)
        print(f"  Loaded {len(taco_samples)} TACO images.")
        all_samples.extend(taco_samples)

    for ydir in args.yolo_dirs:
        print(f"Loading YOLOv8 dataset from {ydir} ...")
        ysamples = collect_yolo_dir_samples(ydir)
        print(f"  Loaded {len(ysamples)} images.")
        all_samples.extend(ysamples)

    if args.roboflow_key:
        rf_dir = Path(__file__).resolve().parent / "raw_roboflow"
        print("Downloading Roboflow Plastic Waste dataset...")
        loc = download_roboflow_dataset(
            api_key=args.roboflow_key,
            workspace="edwin-daza-saavedra-s-workspace",
            project="plastic-waste-ag4eg",
            version=2,
            out_dir=rf_dir,
        )
        all_samples.extend(collect_yolo_dir_samples(loc))

    if not all_samples:
        parser.error("Provide at least one source via --taco-dir, --yolo-dirs, or --roboflow-key.")

    build_unified_dataset(all_samples, args.output_dir)


if __name__ == "__main__":
    main()
