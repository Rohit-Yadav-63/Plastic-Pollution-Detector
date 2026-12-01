# PlastiScan AI — Plastic Pollution Analyzer 🌊♻️

An end-to-end computer vision web application that detects and classifies plastic waste from imagery using a fine-tuned **YOLOv8** model, computes a multi-factor **Severity Score (0–100)**, renders OpenCV bounding-box annotations, and persists results in **MySQL** (with automatic local SQLite fallback for zero-setup development).

---

## 🏗️ Architecture

- **Frontend**: React 18, Vite, Tailwind CSS, Lucide Icons, Recharts (Port `5173`)
- **Backend**: FastAPI, Uvicorn, SQLAlchemy ORM, PyMySQL, OpenCV (Port `8000`)
- **Computer Vision & ML**: Ultralytics YOLOv8 (`ml/model/best.pt`) with strict plastic-only class filtering supporting 9 unified classes:
  - `plastic_bottle`, `plastic_bag`, `polythene_bag`, `wrapper`, `straw`, `styrofoam`, `other_plastic`, `fishing_net`, `bottle_cap`
- **Database**: MySQL (`mysql+pymysql://...` via `backend/.env`) with automatic local SQLite fallback (`backend/data/plastic_analyzer.db`)

---

## 🚀 Quick Start Guide

### 1. Configure Environment & Database (MySQL or SQLite)
Copy `backend/.env.example` to `backend/.env` and set your MySQL credentials (or leave unset to use local SQLite automatically):
```sql
CREATE DATABASE IF NOT EXISTS plastiscan_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```
Install backend dependencies:
```powershell
pip install -r backend/requirements.txt
```

### 2. Start the Backend (FastAPI + YOLOv8)
```powershell
python backend/run.py
```
> API runs at **http://localhost:8000** · Swagger docs at **http://localhost:8000/docs**

### 3. Start the Frontend (React + Vite)
```powershell
cd frontend
npm.cmd run dev
```
> Open **http://localhost:5173**

---

## 🧠 Train the 9-Class Plastic Waste Model (`ml/`)

See [ml/DATASET.md](ml/DATASET.md) for full details. Quick commands:
```powershell
# 1. Prepare unified 9-class dataset from TACO + Roboflow Plastic Waste
python ml/prepare_dataset.py --taco-dir raw_data/TACO/data --roboflow-key YOUR_API_KEY

# 2. Fine-tune YOLOv8s and deploy new ml/model/best.pt
python ml/train.py --data ml/dataset/data.yaml --model yolov8s.pt --epochs 80 --imgsz 640

# 3. Verify plastic bottle / debris detections
python ml/evaluate.py --image path/to/plastic_bottles.jpg --conf 0.25
```

---

## 📡 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/analyze` (and `/analyze`) | Upload image; returns filtered plastic detections, severity score, recommendations, annotated JPEG base64, and saves to DB |
| `POST` | `/api/analyze/visual` | Returns raw annotated JPEG binary |
| `GET` | `/api/health` | Health status, model type check, database backend, and loaded classes |
| `GET` | `/api/history` | List saved analyses from MySQL/SQLite |
| `GET` | `/api/history/{id}` | Retrieve a specific analysis record |
| `DELETE` | `/api/history/{id}` | Delete an analysis record |
| `GET` | `/docs` | Interactive Swagger API documentation |
