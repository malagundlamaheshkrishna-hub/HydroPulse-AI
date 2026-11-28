# HydroPulse AI
### Real-Time Geospatial Flood Risk Prediction & Explainable Weather Intelligence System

[![Live App](https://img.shields.io/badge/Live%20Web%20App-hydropulse--ai--smoky.vercel.app-4CAF4F?style=for-the-badge)](https://hydropulse-ai-smoky.vercel.app/)
[![Backend API](https://img.shields.io/badge/API%20Docs-Render%20FastAPI-0f172a?style=for-the-badge)](https://floodguard-ai-backend-spam.onrender.com/docs)

**HydroPulse AI** is a real-time, location-aware flood risk monitoring web application. It automatically detects your GPS location (or lets you search any city worldwide), retrieves live atmospheric, rainfall history, soil moisture, and river discharge telemetry, visualizes live precipitation radar on an interactive map, and predicts localized flood probability using a calibrated **Random Forest** model explained with **SHAP** (Explainable AI).

---

## Live Links

- **Live Web Application:** https://hydropulse-ai-smoky.vercel.app/
- **Backend REST API (FastAPI):** https://floodguard-ai-backend-spam.onrender.com
- **Interactive API Docs (Swagger):** https://floodguard-ai-backend-spam.onrender.com/docs

> **Note:** The backend runs on Render's free tier, so the first visit after inactivity may take ~30 seconds to wake up while the ML model initializes.

---

## Key Features

- **Automatic Location Detection & Global Search:** Uses browser GPS (with IP fallback) on page load and provides instant city autocomplete worldwide via Open-Meteo Geocoding.
- **Real-Time Weather & Hydrological Telemetry:** Displays current temperature, humidity, wind speed, elevation above sea level, river streamflow discharge (GloFAS), past 24h/72h/7-day observed rainfall, and soil moisture.
- **7-Day & Hourly Weather Forecast:** Shows daily temperature min/max, expected rainfall totals, and a 12-hour outlook aligned to the location's local time.
- **Real-Time Conditions Map:** Interactive OpenStreetMap view with live RainViewer precipitation radar overlay, 2 km / 5 km / 10 km hydrological risk zones, pulsing location marker, and monitored Indian river basin stations.
- **Calibrated ML Flood Risk Scoring:** Evaluates environmental and hydrological inputs through a Sigmoid-calibrated Random Forest classifier (trained across 18 engineered features and 17,532 hydrological monitoring records) into **Low**, **Moderate**, **High**, or **Critical** risk tiers.
- **Explainable AI (SHAP):** Uses `SHAP TreeExplainer` on every prediction to clearly show the top **risk drivers** and **protective factors** behind the probability score.

---

## How It Works

1. **Detect or Search Location:** Captures exact coordinates via GPS, IP fallback, or manual city search.
2. **Gather Live Telemetry:** Fetches real-time weather, historical rainfall, soil moisture, elevation, and river flow from Open-Meteo APIs (with MET Norway fallback) plus address details from OpenStreetMap Nominatim.
3. **Predict & Explain Risk:** Applies feature engineering and runs the calibrated Random Forest + SHAP pipeline via FastAPI (`POST /api/location/analyze-exact`).
4. **Visualize Results:** Presents the risk probability gauge, weather metrics, 7-day forecast, live radar map, and actionable safety guidance on a single clean page.

---

## Tech Stack

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Leaflet, Lucide Icons
- **Backend:** Python, FastAPI, Pydantic, SQLAlchemy, Uvicorn
- **Machine Learning & XAI:** Scikit-learn, SHAP (`TreeExplainer`), Pandas, NumPy, Joblib
- **Data Sources:** Open-Meteo Forecast API, Open-Meteo GloFAS Flood API, Open-Meteo Elevation & Geocoding APIs, MET Norway API, OpenStreetMap Nominatim, RainViewer Radar
- **Hosting & Database:** Vercel (Frontend), Render (Backend), SQLite / Supabase PostgreSQL, Docker

---

## Project Structure

```text
├── backend/
│   ├── app/
│   │   ├── api/endpoints.py          # FastAPI REST endpoints
│   │   ├── core/config.py            # Environment & CORS config
│   │   ├── database/                 # SQLAlchemy models, session & seed data
│   │   ├── ml/                       # Feature engineering & SHAP explainer
│   │   ├── schemas/flood.py          # Pydantic request/response models
│   │   ├── services/                 # ML prediction & live weather services
│   │   └── main.py                   # FastAPI entrypoint & ML pre-warming
│   ├── tests/test_api.py             # Automated pytest suite (11 tests)
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── services/api.ts           # Live telemetry & backend API client
│   │   ├── types/index.ts            # TypeScript types
│   │   ├── App.tsx                   # Single-page UI, forecast & radar map
│   │   └── index.css                 # Tailwind & Leaflet styles
│   ├── index.html
│   └── package.json
├── models/                           # Trained Random Forest, pipeline & SHAP metadata
├── datasets/                         # Hydrological dataset & documentation
├── scripts/                          # Dataset generation & model training scripts
├── render.yaml                       # Render backend deployment config
├── vercel.json                       # Vercel frontend + /api proxy config
└── docker-compose.yml                # Full-stack local container setup
```

---

## Run Locally

### Prerequisites
- Python 3.11+
- Node.js 18+

### 1. Backend
```bash
git clone https://github.com/malagundlamaheshkrishna-hub/HydroPulse-AI.git
cd HydroPulse-AI

pip install -r backend/requirements.txt
pytest backend/tests/test_api.py -v
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 2. Frontend
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.

### Docker (Alternative)
```bash
docker compose up --build
```

---

## Important Notice & Disclaimer

HydroPulse AI is an educational and portfolio project providing ML-assisted hydrological risk estimates for situational awareness only. It must **not** be used as an official government flood warning. Always follow official advisories from the **Central Water Commission (CWC)**, **National Disaster Management Authority (NDMA)**, and local disaster management authorities.
