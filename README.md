# Plastic Pollution Analyzer 🌊♻️

An end-to-end environmental computer vision application that detects and classifies plastic debris from imagery, assesses environmental risk severity, and generates actionable ecological remediation reports.

---

## 🏗️ Architecture

- **Frontend**: React 18, Vite, Tailwind CSS, Lucide Icons, Recharts (Port `5173`)
- **Backend**: FastAPI, Uvicorn, Python 3.13, Pydantic v2 (Port `8000`)
- **Computer Vision & ML**: Custom-trained Ultralytics YOLOv8 (`ml/model/best.pt`) detecting:
  - `plastic bag` (Polyethylene carrier bags)
  - `plastic bottle` (PET drink bottles)
  - `plastic cup` (Single-use cups & food plastics)
- **Visual Generator**: Automated OpenCV annotation pipeline generating color-coded bounding boxes, badges, and confidence tags directly on the output image.
- **Database**: Embedded SQLite database (`backend/data/plastic_analyzer.db`) storing analysis records, detection coordinates, and history without heavy external database services.

---

## 🚀 Quick Start Guide

Open **two terminal windows** (one for backend, one for frontend).

### 1. Start the Backend (FastAPI + YOLOv8)

In Terminal 1:
```powershell
cd c:\Users\rohit\OneDrive\Desktop\PRJ1_PROJECT
python backend/run.py
```
> The API server starts on **http://localhost:8000**.  
> Interactive Swagger API docs are available at **http://localhost:8000/docs**.

---

### 2. Start the Frontend (Vite + React)

In Terminal 2:
```powershell
cd c:\Users\rohit\OneDrive\Desktop\PRJ1_PROJECT\frontend
npm run dev
```
*(If on Windows PowerShell where script execution is restricted, run: `npm.cmd run dev`)*

> Open your browser at **http://localhost:5173**.

---

## 📡 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/analyze` | Upload an image; returns YOLO detections, coordinates, counts, severity score, and annotated base64 image |
| `POST` | `/api/analyze/visual` | Returns the raw annotated JPEG image binary directly |
| `GET` | `/api/health` | Health status and loaded model info |
| `GET` | `/api/history` | List recent saved analyses from the SQLite database |
| `GET` | `/api/history/{id}` | Retrieve a specific analysis record |
| `DELETE` | `/api/history/{id}` | Delete an analysis record |
| `GET` | `/docs` | Interactive Swagger API documentation |
