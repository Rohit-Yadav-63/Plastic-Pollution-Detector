# PlastiScan AI — Dataset & Model Training Guide

## Unified 9-Class Taxonomy (`ml/data.yaml`)

| Class ID | Class Name | Description & Source Mapping |
|---|---|---|
| `0` | `plastic_bottle` | PET water/soda bottles (`Clear plastic bottle`, `Other plastic bottle`, `plastic bottle`) |
| `1` | `plastic_bag` | Shopping/carrier bags (`Single-use carrier bag`, `garbage bag`, `plastic bag`) |
| `2` | `polythene_bag` | Thin-film polythene bags & wrap (`Polypropylene bag`, `Plastic film`, `polythene`) |
| `3` | `wrapper` | Food/snack/crisp wrappers & sachets (`Crisp packet`, `Other plastic wrapper`) |
| `4` | `straw` | Drinking straws & stirrers (`Plastic straw`) |
| `5` | `styrofoam` | Expanded polystyrene / foam cups & containers (`Styrofoam piece`, `Foam cup`) |
| `6` | `other_plastic` | Cups, utensils, tubs, rigid containers (`Plastic cup`, `Disposable food container`, `Other plastic`) |
| `7` | `fishing_net` | Ghost nets, ropes, fishing lines (`Rope & strings`, `Fishing net`) |
| `8` | `bottle_cap` | Plastic bottle caps & lids (`Plastic bottle cap`, `Plastic lid`) |

---

## Why the Previous Model Failed
1. Trained with `yolov8n.pt` (nano) for only `15` epochs on `fraction=0.5` (50% of the data) at `512x512`.
2. Source labels mixed polygon segmentation rows (`2737`) with detection bounding boxes (`9420`), causing Ultralytics to drop annotations and produce low bottle recall (`mAP50 = 0.62` on `plastic bottle`).
3. Inference threshold was set to `0.08` (with `0.05` fallback), causing heavy background false positives on grass, water, and sky.

---

## Step-by-Step Training Instructions

### 1. Download TACO Dataset
```bash
git clone https://github.com/pedropro/TACO.git raw_data/TACO
cd raw_data/TACO
python download.py
cd ../..
```

### 2. Build Unified 9-Class Dataset
Combine TACO + Roboflow Plastic Waste (automatically cleans mixed segment/box labels and removes non-plastic classes):
```bash
python ml/prepare_dataset.py \
  --taco-dir raw_data/TACO/data \
  --roboflow-key YOUR_ROBOFLOW_API_KEY
```
Or if you already downloaded a YOLOv8 dataset folder locally:
```bash
python ml/prepare_dataset.py \
  --taco-dir raw_data/TACO/data \
  --yolo-dirs raw_data/Plastic-Waste-2
```

### 3. Fine-Tune YOLOv8s
Run on a CUDA GPU (local or Google Colab T4/A100):
```bash
python ml/train.py --data ml/dataset/data.yaml --model yolov8s.pt --epochs 80 --imgsz 640 --batch 16
```
When training completes, `ml/train.py` automatically:
- Evaluates on the `test` split
- Backs up any existing `ml/model/best.pt` to `ml/model/best.pt.bak`
- Copies the newly trained weights to `ml/model/best.pt`
- Saves `results.png`, `confusion_matrix.png`, and PR curves into `ml/results/`

### 4. Verify Model Predictions
```bash
python ml/evaluate.py --image path/to/plastic_bottles.jpg --conf 0.25
```
