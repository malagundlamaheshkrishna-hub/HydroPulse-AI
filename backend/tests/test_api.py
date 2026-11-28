"""
FloodGuard AI - Automated Backend & ML Test Suite
Directly tests preprocessing, ML inference, SHAP explanations,
and API endpoint handler logic with database transactions.
"""

import pytest
import numpy as np
import pandas as pd

from backend.app.database.session import SessionLocal, engine, Base
from backend.app.database.init_db import init_db
from backend.app.ml.preprocessing import (
    PreprocessingPipeline, engineer_features, FEATURE_COLUMNS
)
from backend.app.services.prediction_service import get_prediction_service
from backend.app.services.weather_service import get_weather_service
from backend.app.schemas.flood import PredictionRequest, AlertUpdateStatusRequest, UserLocationRequest
from backend.app.api.endpoints import (
    health_check, generate_prediction, list_locations,
    get_prediction_history, list_alerts, update_alert_status,
    get_dashboard_statistics, get_model_performance, get_feature_importance,
    analyze_user_exact_location, _num
)

@pytest.fixture(scope="session", autouse=True)
def setup_db():
    init_db()

@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()

# 1. Feature Engineering Test
def test_feature_engineering():
    raw_data = {
        "rainfall_24h": [50.0],
        "rainfall_72h": [120.0],
        "rainfall_7d": [180.0],
        "soil_moisture": [70.0],
        "urban_density_imperviousness": [0.8],
        "slope": [2.5],
        "distance_to_river": [0.5],
        "water_level_above_danger": [0.5]
    }
    df = pd.DataFrame(raw_data)
    engineered = engineer_features(df)
    
    assert "antecedent_rain_index" in engineered.columns
    assert "runoff_potential_index" in engineered.columns
    assert "topographic_wetness_proxy" in engineered.columns
    assert "inundation_exposure_index" in engineered.columns
    assert engineered["antecedent_rain_index"].iloc[0] > 0
    assert engineered["runoff_potential_index"].iloc[0] > 0

# 2. Prediction Engine & SHAP Explanation Tests
def test_prediction_service():
    svc = get_prediction_service()
    
    # Normal / Low Risk Scenario
    low_risk_input = {
        "rainfall_24h": 0.0,
        "rainfall_72h": 2.0,
        "river_discharge": 500.0,
        "water_level_above_danger": -2.5,
        "soil_moisture": 25.0,
        "humidity": 45.0,
        "temperature": 29.0
    }
    low_res = svc.predict(low_risk_input)
    assert 0.0 <= low_res["flood_probability"] <= 1.0
    assert low_res["risk_level"] in ["Low", "Moderate"]
    assert "explanation" in low_res
    assert len(low_res["feature_contributions"]) > 0

    # High / Critical Flood Scenario
    high_risk_input = {
        "rainfall_24h": 220.0,
        "rainfall_72h": 450.0,
        "river_discharge": 24000.0,
        "water_level_above_danger": 2.8,
        "soil_moisture": 92.0,
        "humidity": 95.0,
        "elevation": 12.0,
        "distance_to_river": 0.2
    }
    high_res = svc.predict(high_risk_input)
    assert high_res["flood_probability"] > 0.60
    assert high_res["risk_level"] in ["High", "Critical"]
    assert len(high_res["top_risk_drivers"]) > 0

# 3. Health Endpoint Test
def test_health_endpoint():
    res = health_check()
    assert res["status"] == "healthy"
    assert "timestamp" in res

# 4. Generate Prediction API & DB Persistence Test
def test_generate_prediction_endpoint(db):
    req = PredictionRequest(
        rainfall_24h=140.0,
        rainfall_72h=280.0,
        river_discharge=8500.0,
        water_level_above_danger=1.2,
        soil_moisture=84.0,
        humidity=90.0,
        temperature=26.5,
        location_id="IND_AS_01",
        location_name="Guwahati Hydrological Station"
    )
    res = generate_prediction(req, db)
    assert res.prediction in [0, 1]
    assert res.flood_probability > 0.50
    assert res.risk_level in ["High", "Critical"]
    assert len(res.top_risk_drivers) > 0
    assert res.sanitized_inputs["rainfall_24h"] == 140.0

# 5. Prediction History Retrieval Test
def test_prediction_history(db):
    history = get_prediction_history(limit=10, db=db)
    assert isinstance(history, list)
    assert len(history) > 0
    assert "flood_probability" in history[0]

# 6. Locations Endpoint Test
def test_list_locations(db):
    locs = list_locations(db)
    assert isinstance(locs, list)
    assert len(locs) >= 12
    assert locs[0].name != ""
    assert locs[0].current_risk_level in ["Low", "Moderate", "High", "Critical"]

# 7. Alerts Management Tests
def test_alerts_workflow(db):
    alerts = list_alerts(status=None, db=db)
    assert isinstance(alerts, list)
    assert len(alerts) > 0
    
    # Test updating alert status
    first_id = alerts[0].id
    update_res = update_alert_status(first_id, AlertUpdateStatusRequest(status="acknowledged"), db)
    assert update_res["status"] == "acknowledged"

# 8. Model Performance & Feature Importance Tests
def test_model_analytics():
    perf = get_model_performance()
    assert "champion_model" in perf
    assert "model_comparison" in perf
    assert len(perf["model_comparison"]) > 0

    fi = get_feature_importance()
    assert "model_feature_importance" in fi
    assert len(fi["model_feature_importance"]) == len(FEATURE_COLUMNS)

# 9. Dashboard Statistics Test
def test_dashboard_statistics(db):
    stats = get_dashboard_statistics(db)
    assert stats.total_monitored_locations >= 12
    assert stats.total_predictions_logged >= 1
    assert 0.0 <= stats.average_risk_score <= 1.0

# 10. Weather Service Fallback Test
def test_weather_fallback():
    weather_svc = get_weather_service()
    data = weather_svc._generate_fallback_weather(26.14, 91.73)
    assert data["status"] == "demo_fallback"
    assert data["temperature"] > 0
    assert "units" in data

# 11. Exact Location Analysis Resilience Test (handles None/zero telemetry safely)
def test_analyze_exact_location_resilience(db, monkeypatch):
    assert _num(0.0, 28.0) == 0.0
    assert _num(None, 28.0) == 28.0

    weather_svc = get_weather_service()
    monkeypatch.setattr(weather_svc, "reverse_geocode", lambda lat, lon: {
        "full_address": "Singapore",
        "city": "Singapore",
        "district": "",
        "state": "",
        "country": "Singapore",
        "postcode": None,
        "source": "mock"
    })
    monkeypatch.setattr(weather_svc, "get_elevation", lambda lat, lon: 15.0)
    monkeypatch.setattr(weather_svc, "get_current_weather", lambda lat, lon: {
        "temperature": 0.0,
        "humidity": None,
        "wind_speed": 10.0,
        "current_precipitation": 0.0,
        "estimated_rainfall_24h": None,
        "estimated_rainfall_72h": 5.0,
        "daily_forecast": [],
        "hourly_forecast": []
    })
    monkeypatch.setattr(weather_svc, "get_river_discharge", lambda lat, lon: {
        "current_discharge_m3s": None,
        "status": "mock"
    })

    res = analyze_user_exact_location(UserLocationRequest(latitude=1.3521, longitude=103.8198), db)
    assert res.city == "Singapore"
    assert 0.0 <= res.flood_risk["flood_probability"] <= 1.0
    assert res.flood_risk["risk_level"] in ["Low", "Moderate", "High", "Critical"]

    # Verify live browser override telemetry takes precedence cleanly
    res_override = analyze_user_exact_location(UserLocationRequest(
        latitude=1.3521,
        longitude=103.8198,
        elevation_override=22.5,
        location_override={
            "city": "Chennai",
            "district": "Chennai District",
            "state": "Tamil Nadu",
            "country": "India",
            "full_address": "Chennai, Tamil Nadu, India"
        },
        weather_override={
            "status": "live",
            "source": "Open-Meteo Forecast API (Live)",
            "temperature": 31.2,
            "humidity": 78.0,
            "wind_speed": 14.0,
            "current_precipitation": 0.0,
            "estimated_rainfall_24h": 4.2,
            "estimated_rainfall_72h": 9.8,
            "estimated_rainfall_7d": 18.0,
            "soil_moisture": 52.0,
        },
        hydrology_override={
            "status": "live",
            "source": "Open-Meteo GloFAS Flood API (Live)",
            "current_discharge_m3s": 120.5,
        },
    ), db)
    assert res_override.city == "Chennai"
    assert res_override.elevation_m == 22.5
    assert res_override.weather["temperature"] == 31.2
    assert res_override.hydrology["current_discharge_m3s"] == 120.5
