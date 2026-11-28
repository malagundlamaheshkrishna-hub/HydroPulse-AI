"""
FloodGuard AI - Pydantic Request & Response Schemas
Type-safe data validation contracts for all REST API endpoints.
"""

from typing import List, Dict, Any, Optional
from datetime import datetime
from pydantic import BaseModel, Field

class PredictionRequest(BaseModel):
    rainfall_24h: float = Field(..., ge=0.0, le=600.0, description="24-hour rainfall in mm")
    rainfall_72h: Optional[float] = Field(None, ge=0.0, le=1200.0, description="72-hour cumulative rainfall in mm")
    rainfall_7d: Optional[float] = Field(None, ge=0.0, le=2000.0, description="7-day cumulative rainfall in mm")
    river_discharge: Optional[float] = Field(None, ge=0.0, le=60000.0, description="River discharge in m3/s")
    water_level_above_danger: Optional[float] = Field(None, ge=-10.0, le=15.0, description="River stage relative to danger level in meters")
    soil_moisture: Optional[float] = Field(None, ge=0.0, le=100.0, description="Topsoil moisture saturation percentage")
    humidity: Optional[float] = Field(None, ge=0.0, le=100.0, description="Relative humidity percentage")
    temperature: Optional[float] = Field(None, ge=-20.0, le=60.0, description="Ambient surface temperature in C")
    elevation: Optional[float] = Field(None, ge=-50.0, le=5000.0, description="Elevation in meters")
    slope: Optional[float] = Field(None, ge=0.0, le=80.0, description="Slope gradient in degrees")
    distance_to_river: Optional[float] = Field(None, ge=0.01, le=100.0, description="Distance to river channel in km")
    drainage_capacity_index: Optional[float] = Field(None, ge=0.0, le=1.0, description="Drainage capacity score (0-1)")
    urban_density_imperviousness: Optional[float] = Field(None, ge=0.0, le=1.0, description="Impervious surface fraction (0-1)")
    historical_flood_frequency: Optional[int] = Field(None, ge=0, le=50, description="Historical flood frequency in past decade")
    location_id: Optional[str] = Field(None, description="Station identifier if known")
    location_name: Optional[str] = Field(None, description="Location name or label")

class FeatureContribution(BaseModel):
    feature: str
    shap_value: float
    actual_value: Optional[float] = None
    direction: str

class PredictionResponse(BaseModel):
    id: Optional[int] = None
    timestamp: str
    prediction: int
    flood_probability: float
    risk_level: str
    risk_score_percent: float
    risk_color: str
    recommendation: str
    explanation: str
    top_risk_drivers: List[FeatureContribution]
    top_protective_factors: List[FeatureContribution]
    feature_contributions: List[FeatureContribution]
    sanitized_inputs: Dict[str, float]
    engineered_features: Dict[str, float]
    location_info: Dict[str, Any] = {}
    model_metadata: Dict[str, Any] = {}

class LocationSchema(BaseModel):
    id: str
    name: str
    state: str
    river_basin: str
    latitude: float
    longitude: float
    elevation: float
    slope: float
    distance_to_river: float
    drainage_capacity_index: float
    urban_density_imperviousness: float
    historical_flood_frequency: int
    current_risk_level: Optional[str] = "Low"
    current_risk_color: Optional[str] = "#10b981"
    current_probability: Optional[float] = 0.12

class AlertSchema(BaseModel):
    id: int
    timestamp: str
    location_id: Optional[str] = None
    location_name: str
    risk_level: str
    flood_probability: float
    message: str
    recommendation: Optional[str] = None
    status: str
    notification_dispatched: bool

class AlertUpdateStatusRequest(BaseModel):
    status: str  # active, acknowledged, resolved

class DashboardStatistics(BaseModel):
    total_monitored_locations: int
    active_alerts_count: int
    critical_locations_count: int
    high_risk_locations_count: int
    average_risk_score: float
    total_predictions_logged: int
    system_status: str
    champion_model: str

class UserLocationRequest(BaseModel):
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    accuracy_m: Optional[float] = None
    weather_override: Optional[Dict[str, Any]] = None
    hydrology_override: Optional[Dict[str, Any]] = None
    elevation_override: Optional[float] = Field(None, ge=-100.0, le=9000.0)
    location_override: Optional[Dict[str, Any]] = None

class UserLocationAnalysisResponse(BaseModel):
    latitude: float
    longitude: float
    elevation_m: float
    full_address: str
    city: str
    district: str
    state: str
    country: str
    postcode: Optional[str] = None
    weather: Dict[str, Any]
    hydrology: Dict[str, Any]
    flood_risk: Dict[str, Any]
