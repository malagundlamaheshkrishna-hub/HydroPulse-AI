"""
FloodGuard AI - FastAPI REST API Router
Provides endpoints for predictions, weather telemetry, location intelligence,
model performance metrics, SHAP explanations, and early-warning alerts.
"""

from datetime import datetime
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.app.database.session import get_db
from backend.app.database.models import Location, PredictionHistory, Alert
from backend.app.schemas.flood import (
    PredictionRequest, PredictionResponse,
    LocationSchema, AlertSchema, AlertUpdateStatusRequest,
    DashboardStatistics, UserLocationRequest, UserLocationAnalysisResponse
)
from backend.app.services.prediction_service import get_prediction_service
from backend.app.services.weather_service import get_weather_service, PREDEFINED_LOCATIONS

router = APIRouter()

@router.get("/health", tags=["System"])
def health_check():
    """System health check and operational status."""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "HydroPulse AI Real-Time Hydrological Risk Engine",
        "version": "1.0.0"
    }

@router.get("/weather", tags=["Weather"])
def get_live_weather(
    latitude: float = Query(26.1445, description="Geographic latitude"),
    longitude: float = Query(91.7362, description="Geographic longitude")
):
    """Retrieves real-time atmospheric conditions from Open-Meteo Forecast API."""
    weather_svc = get_weather_service()
    return weather_svc.get_current_weather(latitude, longitude)

@router.get("/weather/forecast", tags=["Weather"])
def get_weather_forecast(
    latitude: float = Query(26.1445, description="Geographic latitude"),
    longitude: float = Query(91.7362, description="Geographic longitude")
):
    """Retrieves 7-day weather forecast and river discharge streamflow telemetry."""
    weather_svc = get_weather_service()
    weather_data = weather_svc.get_current_weather(latitude, longitude)
    discharge_data = weather_svc.get_river_discharge(latitude, longitude)
    return {
        "weather": weather_data,
        "hydrology": discharge_data
    }

@router.get("/locations", response_model=List[LocationSchema], tags=["Locations"])
def list_locations(db: Session = Depends(get_db)):
    """Lists all monitored hydrological stations with current real-time risk status."""
    db_locations = db.query(Location).all()
    if not db_locations:
        # Fallback to predefined if DB empty
        from backend.app.database.init_db import init_db
        init_db()
        db_locations = db.query(Location).all()

    pred_svc = get_prediction_service()
    results = []

    for loc in db_locations:
        # Query most recent prediction for this station if available
        last_pred = db.query(PredictionHistory)\
                      .filter(PredictionHistory.location_id == loc.id)\
                      .order_by(PredictionHistory.timestamp.desc())\
                      .first()

        if last_pred:
            risk_tier = last_pred.risk_level
            risk_score = last_pred.flood_probability
        else:
            # Evaluate baseline risk score based on station attributes
            baseline_inputs = {
                "rainfall_24h": 25.0 if loc.state in ["Assam", "Kerala", "Maharashtra"] else 5.0,
                "water_level_above_danger": -0.4 if loc.state == "Assam" else -1.2,
                "soil_moisture": 62.0 if loc.state == "Kerala" else 42.0,
                "elevation": loc.elevation,
                "slope": loc.slope,
                "distance_to_river": loc.distance_to_river,
                "drainage_capacity_index": loc.drainage_capacity_index,
                "urban_density_imperviousness": loc.urban_density_imperviousness
            }
            res = pred_svc.predict(baseline_inputs)
            risk_tier = res["risk_level"]
            risk_score = res["flood_probability"]

        color_map = {
            "Critical": "#ef4444",
            "High": "#f97316",
            "Moderate": "#eab308",
            "Low": "#10b981"
        }

        results.append(LocationSchema(
            id=loc.id,
            name=loc.name,
            state=loc.state,
            river_basin=loc.river_basin,
            latitude=loc.latitude,
            longitude=loc.longitude,
            elevation=loc.elevation,
            slope=loc.slope,
            distance_to_river=loc.distance_to_river,
            drainage_capacity_index=loc.drainage_capacity_index,
            urban_density_imperviousness=loc.urban_density_imperviousness,
            historical_flood_frequency=loc.historical_flood_frequency,
            current_risk_level=risk_tier,
            current_risk_color=color_map.get(risk_tier, "#10b981"),
            current_probability=round(float(risk_score), 3)
        ))

    return results

@router.get("/locations/search", tags=["Locations"])
def search_locations(query: str = Query(..., min_length=2)):
    """Searches geographic locations using Open-Meteo Geocoding API."""
    weather_svc = get_weather_service()
    return weather_svc.search_locations(query)

def _num(val: Any, default: float) -> float:
    """Safely converts numeric API fields while preserving 0.0 and falling back on None."""
    return float(default if val is None else val)

@router.post("/location/analyze-exact", response_model=UserLocationAnalysisResponse, tags=["Location Intelligence"])
def analyze_user_exact_location(req: UserLocationRequest, db: Session = Depends(get_db)):
    """
    Detects the user's exact place details via OpenStreetMap reverse geocoding,
    fetches live atmospheric weather & GloFAS river flow for those exact coordinates,
    and runs the ML model to produce real-time localized flood risk prediction.
    """
    weather_svc = get_weather_service()
    pred_svc = get_prediction_service()

    # 1. Reverse geocoding for exact address details (prefer browser-resolved location if provided)
    geo = (
        req.location_override
        if isinstance(req.location_override, dict) and req.location_override.get("city")
        else weather_svc.reverse_geocode(req.latitude, req.longitude)
    )
    
    # 2. Exact Elevation ASL in meters (prefer live browser override if available)
    elevation = (
        float(req.elevation_override)
        if req.elevation_override is not None
        else weather_svc.get_elevation(req.latitude, req.longitude)
    )

    # 3. Live Weather Telemetry for exact coordinates
    weather_data = (
        req.weather_override
        if isinstance(req.weather_override, dict) and req.weather_override.get("status") == "live"
        else weather_svc.get_current_weather(req.latitude, req.longitude)
    )

    # 4. Live River Discharge Telemetry
    discharge_data = (
        req.hydrology_override
        if isinstance(req.hydrology_override, dict) and req.hydrology_override.get("status") == "live"
        else weather_svc.get_river_discharge(req.latitude, req.longitude)
    )

    # 5. Extract precipitation and environmental parameters safely
    rain_24h = _num(weather_data.get("estimated_rainfall_24h"), 0.0)
    rain_72h = _num(weather_data.get("estimated_rainfall_72h"), rain_24h * 1.8)
    rain_7d = _num(weather_data.get("estimated_rainfall_7d"), rain_72h * 1.4)
    discharge_m3s = _num(discharge_data.get("current_discharge_m3s"), 0.0)
    humidity = _num(weather_data.get("humidity"), 65.0)
    temp_c = _num(weather_data.get("temperature"), 28.0)
    
    # Use live land-surface soil saturation if available, else estimate from 72h rainfall
    soil_moisture = float(min(98.0, max(5.0, _num(
        weather_data.get("soil_moisture"),
        min(95.0, max(15.0, 32.0 + rain_72h * 0.45))
    ))))

    # Estimate river stage relative to danger level
    water_level_above_danger = float(round(-1.5 + (rain_24h / 90.0) * 1.8 + (discharge_m3s / 10000.0), 2))

    # 6. Execute ML prediction for user's exact coordinates
    input_payload = {
        "rainfall_24h": rain_24h,
        "rainfall_72h": rain_72h,
        "rainfall_7d": rain_7d,
        "river_discharge": discharge_m3s,
        "water_level_above_danger": water_level_above_danger,
        "soil_moisture": soil_moisture,
        "humidity": humidity,
        "temperature": temp_c,
        "elevation": elevation,
        "slope": 2.0,
        "distance_to_river": 0.8,
        "drainage_capacity_index": 0.45,
        "urban_density_imperviousness": 0.65,
        "historical_flood_frequency": 5
    }

    clean_name = ", ".join(
        p for p in [geo.get("city"), geo.get("state") or geo.get("country")] if p
    ) or "Current Location"

    location_info = {
        "location_id": "USER_GPS",
        "location_name": clean_name,
        "full_address": geo.get("full_address"),
        "accuracy_m": req.accuracy_m
    }

    pred_res = pred_svc.predict(input_payload, location_info=location_info)

    # Log to history (non-fatal if ephemeral storage or DB is read-only)
    try:
        record = PredictionHistory(
            timestamp=datetime.utcnow(),
            location_id="USER_GPS",
            location_name=clean_name,
            rainfall_24h=rain_24h,
            rainfall_72h=rain_72h,
            river_discharge=discharge_m3s,
            water_level_above_danger=water_level_above_danger,
            soil_moisture=soil_moisture,
            humidity=humidity,
            temperature=temp_c,
            elevation=elevation,
            flood_probability=pred_res["flood_probability"],
            prediction=pred_res["prediction"],
            risk_level=pred_res["risk_level"],
            risk_score_percent=pred_res["risk_score_percent"],
            explanation=pred_res["explanation"],
            top_risk_drivers=pred_res["top_risk_drivers"],
            feature_contributions=pred_res["feature_contributions"]
        )
        db.add(record)
        db.commit()
    except Exception as db_err:
        db.rollback()
        print(f"[!] Warning: Could not persist location analysis record ({db_err}).")

    return UserLocationAnalysisResponse(
        latitude=req.latitude,
        longitude=req.longitude,
        elevation_m=round(elevation, 1),
        full_address=geo.get("full_address", "Current Location"),
        city=geo.get("city", "Local Area"),
        district=geo.get("district", ""),
        state=geo.get("state", ""),
        country=geo.get("country", "India"),
        postcode=geo.get("postcode"),
        weather=weather_data,
        hydrology=discharge_data,
        flood_risk={
            "prediction": pred_res["prediction"],
            "flood_probability": pred_res["flood_probability"],
            "risk_score_percent": pred_res["risk_score_percent"],
            "risk_level": pred_res["risk_level"],
            "risk_color": pred_res["risk_color"],
            "recommendation": pred_res["recommendation"],
            "explanation": pred_res["explanation"],
            "top_risk_drivers": pred_res["top_risk_drivers"],
            "top_protective_factors": pred_res["top_protective_factors"]
        }
    )

@router.post("/predict", response_model=PredictionResponse, tags=["Predictions"])
def generate_prediction(request: PredictionRequest, db: Session = Depends(get_db)):
    """
    Executes trained ML inference, computes calibrated flood probability,
    generates SHAP attributions, persists history, and creates alerts when thresholds cross.
    """
    pred_svc = get_prediction_service()
    raw_dict = request.model_dump()
    
    location_info = {
        "location_id": request.location_id,
        "location_name": request.location_name
    }
    
    result = pred_svc.predict(raw_dict, location_info=location_info)
    timestamp = datetime.utcnow()

    # Log to prediction_history table
    record = PredictionHistory(
        timestamp=timestamp,
        location_id=request.location_id,
        location_name=request.location_name or "Custom Coordinates",
        rainfall_24h=result["sanitized_inputs"]["rainfall_24h"],
        rainfall_72h=result["sanitized_inputs"]["rainfall_72h"],
        rainfall_7d=result["sanitized_inputs"].get("rainfall_7d"),
        river_discharge=result["sanitized_inputs"]["river_discharge"],
        water_level_above_danger=result["sanitized_inputs"]["water_level_above_danger"],
        soil_moisture=result["sanitized_inputs"]["soil_moisture"],
        humidity=result["sanitized_inputs"]["humidity"],
        temperature=result["sanitized_inputs"]["temperature"],
        elevation=result["sanitized_inputs"].get("elevation"),
        slope=result["sanitized_inputs"].get("slope"),
        distance_to_river=result["sanitized_inputs"].get("distance_to_river"),
        drainage_capacity_index=result["sanitized_inputs"].get("drainage_capacity_index"),
        urban_density_imperviousness=result["sanitized_inputs"].get("urban_density_imperviousness"),
        flood_probability=result["flood_probability"],
        prediction=result["prediction"],
        risk_level=result["risk_level"],
        risk_score_percent=result["risk_score_percent"],
        explanation=result["explanation"],
        top_risk_drivers=result["top_risk_drivers"],
        feature_contributions=result["feature_contributions"],
        engineered_features=result["engineered_features"]
    )
    db.add(record)
    
    # Automatically generate an alert if High or Critical risk
    if result["risk_level"] in ["High", "Critical"]:
        alert = Alert(
            timestamp=timestamp,
            location_id=request.location_id,
            location_name=request.location_name or f"Zone ({request.rainfall_24h}mm rain)",
            risk_level=result["risk_level"],
            flood_probability=result["flood_probability"],
            message=f"{result['risk_level']} flood risk warning: {result['explanation']}",
            recommendation=result["recommendation"],
            status="active",
            notification_dispatched=True
        )
        db.add(alert)
        
    db.commit()
    db.refresh(record)

    return PredictionResponse(
        id=record.id,
        timestamp=timestamp.isoformat(),
        prediction=result["prediction"],
        flood_probability=result["flood_probability"],
        risk_level=result["risk_level"],
        risk_score_percent=result["risk_score_percent"],
        risk_color=result["risk_color"],
        recommendation=result["recommendation"],
        explanation=result["explanation"],
        top_risk_drivers=result["top_risk_drivers"],
        top_protective_factors=result["top_protective_factors"],
        feature_contributions=result["feature_contributions"],
        sanitized_inputs=result["sanitized_inputs"],
        engineered_features=result["engineered_features"],
        location_info=location_info,
        model_metadata=result["model_metadata"]
    )

@router.get("/predictions", tags=["Predictions"])
@router.get("/predictions/history", tags=["Predictions"])
def get_prediction_history(
    limit: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """Retrieves recent prediction log history with explainability details."""
    records = db.query(PredictionHistory)\
                .order_by(PredictionHistory.timestamp.desc())\
                .limit(limit)\
                .all()

    return [
        {
            "id": r.id,
            "timestamp": r.timestamp.isoformat(),
            "location_name": r.location_name,
            "rainfall_24h": r.rainfall_24h,
            "river_discharge": r.river_discharge,
            "water_level_above_danger": r.water_level_above_danger,
            "soil_moisture": r.soil_moisture,
            "flood_probability": r.flood_probability,
            "risk_level": r.risk_level,
            "risk_score_percent": r.risk_score_percent,
            "explanation": r.explanation,
            "top_risk_drivers": r.top_risk_drivers
        }
        for r in records
    ]

@router.get("/models/performance", tags=["Model Analytics"])
def get_model_performance():
    """Returns evaluation benchmarks across all candidate models and champion ensemble."""
    pred_svc = get_prediction_service()
    return {
        "champion_model": pred_svc.metadata.get("model_name", "Random Forest Classifier"),
        "training_date": pred_svc.metadata.get("training_date"),
        "metrics_summary": pred_svc.metadata.get("metrics_summary", {}),
        "model_comparison": pred_svc.comparison_data,
        "risk_thresholds": pred_svc.metadata.get("risk_thresholds", {
            "low": 0.25, "moderate": 0.50, "high": 0.75, "critical": 1.00
        })
    }

@router.get("/models/feature-importance", tags=["Model Analytics"])
def get_feature_importance():
    """Returns global feature importances and SHAP values."""
    pred_svc = get_prediction_service()
    
    # Load global SHAP importance if available
    global_shap = {}
    shap_path = "models/global_shap_importance.json"
    import os, json
    if os.path.exists(shap_path):
        with open(shap_path, "r") as f:
            global_shap = json.load(f)
            
    return {
        "model_feature_importance": pred_svc.feature_importance,
        "global_shap_importance": global_shap or pred_svc.feature_importance
    }

@router.get("/alerts", response_model=List[AlertSchema], tags=["Alerts"])
def list_alerts(
    status: Optional[str] = Query(None, description="Filter by status: active, acknowledged, resolved"),
    db: Session = Depends(get_db)
):
    """Retrieves operational early-warning flood alerts."""
    query = db.query(Alert).order_by(Alert.timestamp.desc())
    if status:
        query = query.filter(Alert.status == status)
    alerts = query.limit(50).all()

    return [
        AlertSchema(
            id=a.id,
            timestamp=a.timestamp.isoformat(),
            location_id=a.location_id,
            location_name=a.location_name,
            risk_level=a.risk_level,
            flood_probability=a.flood_probability,
            message=a.message,
            recommendation=a.recommendation,
            status=a.status,
            notification_dispatched=a.notification_dispatched
        )
        for a in alerts
    ]

@router.patch("/alerts/{alert_id}", tags=["Alerts"])
def update_alert_status(
    alert_id: int,
    req: AlertUpdateStatusRequest,
    db: Session = Depends(get_db)
):
    """Updates operational alert state (e.g., acknowledging or resolving an incident)."""
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
        
    if req.status not in ["active", "acknowledged", "resolved"]:
        raise HTTPException(status_code=400, detail="Invalid status value")
        
    alert.status = req.status
    db.commit()
    return {"message": "Alert status updated", "id": alert_id, "status": req.status}

@router.get("/statistics", response_model=DashboardStatistics, tags=["System"])
def get_dashboard_statistics(db: Session = Depends(get_db)):
    """Computes high-level overview metrics and KPI aggregations for the main dashboard."""
    locations = db.query(Location).all()
    total_locations = len(locations)
    active_alerts = db.query(Alert).filter(Alert.status == "active").count()
    total_predictions = db.query(PredictionHistory).count()
    
    # Calculate current risk profile across stations
    locations_data = list_locations(db)
    critical_count = sum(1 for l in locations_data if l.current_risk_level == "Critical")
    high_count = sum(1 for l in locations_data if l.current_risk_level == "High")
    avg_risk = sum(l.current_probability or 0.0 for l in locations_data) / max(1, len(locations_data))

    pred_svc = get_prediction_service()
    champion_name = pred_svc.metadata.get("model_name", "Random Forest Classifier")

    return DashboardStatistics(
        total_monitored_locations=total_locations,
        active_alerts_count=active_alerts,
        critical_locations_count=critical_count,
        high_risk_locations_count=high_count,
        average_risk_score=round(float(avg_risk), 3),
        total_predictions_logged=total_predictions,
        system_status="Nominal Monitoring Active",
        champion_model=champion_name
    )
