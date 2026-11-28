"""
FloodGuard AI - FastAPI Application Server
Entrypoint for the flood prediction and early warning REST API service.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.core.config import settings
from backend.app.database.init_db import init_db
from backend.app.services.prediction_service import get_prediction_service
from backend.app.api.endpoints import router as api_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: ensure database tables & seeds exist, and pre-warm ML model/SHAP
    print("[*] HydroPulse AI backend initializing...")
    init_db()
    try:
        get_prediction_service()
    except Exception as e:
        print(f"[!] Warning: ML pre-warm deferred ({e}).")
    print("[+] HydroPulse AI backend ready.")
    yield
    print("[*] HydroPulse AI backend shutting down.")

app = FastAPI(
    title="HydroPulse AI API",
    description="Real-Time Geospatial Flood Risk Prediction & Explainable Weather Intelligence System",
    version=settings.VERSION,
    lifespan=lifespan
)

# CORS configuration (standard wildcard without credentials for Vercel <-> Render compatibility)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API endpoints
app.include_router(api_router, prefix=settings.API_V1_STR)

@app.get("/")
def root():
    return {
        "message": "Welcome to HydroPulse AI API",
        "documentation": "/docs",
        "health_check": f"{settings.API_V1_STR}/health",
        "status": "operational"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.app.main:app", host="0.0.0.0", port=8000, reload=True)
