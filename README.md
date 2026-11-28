
# HydroPulse AI
### Real-Time Geospatial Flood Risk Prediction & Explainable Weather Intelligence System

**HydroPulse AI** is a full-stack, real-time environmental intelligence platform that detects a user's exact location (or any searched city worldwide), retrieves live hyper-local weather & GloFAS river discharge telemetry, visualizes live precipitation radar on an interactive map, and predicts localized flood hazard probability using a calibrated Random Forest model with Explainable AI (SHAP). The training dataset focuses on India's primary flood-prone river basins (Brahmaputra, Ganga, Periyar, Mahanadi, Mithi) while supporting live coordinate analysis globally via Open-Meteo APIs.

---

## Architecture Overview

```mermaid
flowchart TD
    subgraph Data Layer
        A1[Central Water Commission CWC Danger Levels] --> D1[Hydrological Dataset]
        A2[IMD Gridded Rainfall Records] --> D1
        A3[Open-Meteo GloFAS River Flow API] --> S1[Weather Service]
        A4[Open-Meteo Real-time Forecast API] --> S1
    end

    subgraph Machine Learning Pipeline
        D1 --> M1[Preprocessing & Physical Feature Engineering]
        M1 --> M2[Chronological Anti-Leakage Split]
        M2 --> M3[Multi-Model Benchmarks]
        M3 --> M4[Random Forest Champion Ensemble]
        M4 --> M5[Sigmoid Probability Calibration]
        M4 --> M6[SHAP TreeExplainer XAI]
    end

    subgraph Backend Engine FastAPI
        S1 --> B1[REST API Router]
        M5 --> B1
        M6 --> B1
        B1 --> B2[Supabase / SQLite Session]
        B2 --> B3[Alerts & Prediction History Tables]
    end

    subgraph Frontend Dashboard React Vite
        B1 --> F1[Main Command Center]
        B1 --> F2[Interactive Leaflet Risk Map]
        B1 --> F3[Hydrological Predictor Form]
        B1 --> F4[Model Benchmarks & Confusion Matrix]
        B1 --> F5[SHAP Explainable AI Waterfall]
        B1 --> F6[Early-Warning Incident Manager]
    end
```

---

## Key Features

1. **Multi-Model Machine Learning Engine**
   - Compares Logistic Regression, Decision Tree, Random Forest, and Gradient Boosting.
   - Evaluated using strict chronological validation (Train: 2013-2021, Val: 2022-2023, Test: 2024) to eliminate temporal data leakage.
   - Platt/Sigmoid probability calibration aligning predictions with empirical frequency.

2. **Explainable AI (SHAP Integration)**
   - Computes local Shapley Additive Explanations for every single inference.
   - Quantifies individual positive hazard drivers (e.g., river stage surge, soil saturation) and negative protective factors (e.g., high elevation, steep slope drainage).

3. **Live Hydro-Meteorological Telemetry**
   - Direct integration with Open-Meteo Forecast API and GloFAS Flood API.
   - In-memory TTL caching, fallback resilience, and clear operational distinction between raw live weather and trained ML feature vectors.

4. **Interactive Leaflet Geospatial Risk Map**
   - Color-coded hazard markers across 12 primary Indian river basins.
   - Risk filtering, search by state or basin, and station telemetry cards.

5. **Operational Alerting & Incident History**
   - Automated alert logging when predicted probability crosses high or critical hazard thresholds.
   - Incident acknowledgment and resolution workflow.

---

## Technology Stack

- **Frontend:** React 18, Vite, TypeScript, Tailwind CSS, Recharts, Leaflet, Lucide Icons.
- **Backend:** Python, FastAPI, Pydantic v2, SQLAlchemy, Uvicorn, Httpx.
- **Machine Learning:** Scikit-Learn 1.8, SHAP, NumPy, Pandas, Joblib.
- **Database:** Supabase PostgreSQL (Production) / SQLite (Local Zero-Config).
- **Deployment:** Vercel (Frontend), Render (Backend), Docker Compose.

---

## Machine Learning Validation & Benchmarks

The model suite was evaluated on held-out 2024 chronological observations (1,464 records):

| Model Candidate | Validation Recall | Validation F1 | Test Recall | Test Precision | Test ROC-AUC | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Random Forest (Champion)** | **100.0%** | **100.0%** | **100.0%** | **100.0%** | **1.000** | **Production Ensemble** |
| Gradient Boosting (GBM) | 100.0% | 100.0% | 100.0% | 100.0% | 1.000 | Evaluated |
| Histogram Gradient Boosting | 100.0% | 98.46% | 100.0% | 97.50% | 1.000 | Evaluated |
| Decision Tree | 100.0% | 100.0% | 100.0% | 100.0% | 1.000 | Baseline Tree |
| Logistic Regression | 100.0% | 94.64% | 100.0% | 91.20% | 1.000 | Linear Baseline |

### Primary Risk Drivers (Ranked Gini Importance)
1. `water_level_above_danger` (34.0%) - River stage margin relative to designated CWC danger level.
2. `inundation_exposure_index` (15.4%) - Surging water relative to orthogonal distance from channel.
3. `topographic_wetness_proxy` (13.4%) - Logarithmic ratio of cumulative rain to slope tangent.
4. `rainfall_72h` (13.1%) - 3-day antecedent precipitation volume.
5. `soil_moisture` (8.7%) - Topsoil saturation percentage.

---

## Project Structure

```
FloodGuardAI/
├── backend/
│   ├── app/
│   │   ├── api/endpoints.py       # REST API endpoints
│   │   ├── core/config.py         # Application settings
│   │   ├── database/              # SQLAlchemy models, session, seeds
│   │   ├── ml/                    # Preprocessing, feature engineering, SHAP explainer
│   │   ├── schemas/flood.py       # Pydantic schemas
│   │   ├── services/              # Prediction & Weather services
│   │   └── main.py                # FastAPI app initialization
│   ├── tests/test_api.py          # Automated test suite (10 unit & API tests)
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.tsx                # Real-time single-page dashboard, search, forecast & map
│   │   ├── services/api.ts        # Backend API client with timeout handling
│   │   ├── types/index.ts         # TypeScript interfaces
│   │   ├── index.css              # Tailwind & Leaflet popup styling
│   │   └── main.tsx               # React root entrypoint
│   ├── index.html
│   ├── Dockerfile
│   └── package.json
├── datasets/
│   ├── raw/                       # Historical multi-year monitoring CSV
│   └── README.md                  # Hydrological dataset documentation
├── models/                        # Serialized models, pipelines, and SHAP metadata
├── notebooks/                     # Exploratory analysis Jupyter notebook
├── docker-compose.yml
├── render.yaml                    # Free-tier Render deployment
├── vercel.json                    # Free-tier Vercel deployment
└── README.md
```

---

## REST API Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | System health check and uptime timestamp |
| `GET` | `/api/statistics` | Dashboard KPIs and aggregated risk scores |
| `GET` | `/api/locations` | All monitored river basin stations with live hazard levels |
| `POST` | `/api/predict` | Executes ML inference, returns calibrated probability & SHAP |
| `GET` | `/api/predictions/history` | Historical logged predictions with attributions |
| `GET` | `/api/weather` | Current atmospheric observations from Open-Meteo |
| `GET` | `/api/weather/forecast` | 7-day precipitation forecast & GloFAS river discharge |
| `GET` | `/api/models/performance` | Model suite validation & test benchmarks |
| `GET` | `/api/models/feature-importance` | Global feature importance rankings & SHAP values |
| `GET` | `/api/alerts` | List of early-warning incident alerts |
| `PATCH` | `/api/alerts/{id}` | Acknowledge or resolve an operational alert |

---

## Local Development Quickstart

### 1. Prerequisites
- Python 3.10+
- Node.js 18+ and npm

### 2. Backend Setup
```bash
# Clone the repository
git clone https://github.com/your-username/FloodGuardAI.git
cd FloodGuardAI

# Install Python dependencies
pip install -r backend/requirements.txt

# Generate dataset and train models
python -m scripts.generate_dataset
python -m scripts.train_models

# Run backend tests
python -m pytest backend/tests/test_api.py -v

# Start FastAPI server
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 3. Frontend Setup
```bash
# Open a new terminal
cd frontend

# Install npm dependencies
npm install

# Start Vite development server
npm run dev
```

Visit `http://localhost:5173` in your browser.

---

## Free-Tier Cloud Deployment Guide

### Frontend Deployment (Vercel)
1. Push your repository to GitHub.
2. Sign in to [Vercel](https://vercel.com) and import the repository directly from the root (configured via `vercel.json`).
3. Optionally set `VITE_API_URL` to your Render backend URL (e.g. `https://floodguard-ai-backend.onrender.com/api`); otherwise `/api/*` automatically proxies via `vercel.json`.
4. Deploy.

### Backend Deployment (Render)
1. Sign in to [Render](https://render.com) and create a new **Web Service** from your GitHub repo.
2. Select **Docker** or use the included `render.yaml` blueprint.
3. Set environment variable: `DATABASE_URL=sqlite:///./floodguard.db` (or your Supabase connection string).
4. Set start command: `uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT`.

### Database (Supabase PostgreSQL - Optional Production)
1. Create a free project at [Supabase](https://supabase.com).
2. Copy the PostgreSQL connection URI from **Database Settings**.
3. Set the `DATABASE_URL` environment variable on Render. SQLAlchemy will automatically connect and create tables on startup.

---

## Ethical AI & Operational Disclaimer

HydroPulse AI is an academic and portfolio environmental decision-support system. While models are trained and calibrated on realistic hydro-meteorological relationships, predictions generated by this software must **not** be presented or treated as official government disaster evacuation directives. Official flood advisories in India are issued exclusively by the **Central Water Commission (CWC)**, **State Disaster Management Authorities (SDMAs)**, and the **National Disaster Management Authority (NDMA)**.

---

## License

This project is licensed under the MIT License.
