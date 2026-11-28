"""
FloodGuard AI - SQLAlchemy Database Models
Schema definitions for monitoring locations, prediction history,
early-warning alerts, and model metadata.
"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime, Text, JSON, Boolean
from backend.app.database.session import Base

class Location(Base):
    __tablename__ = "locations"

    id = Column(String(50), primary_key=True, index=True)
    name = Column(String(100), nullable=False, index=True)
    state = Column(String(100), nullable=False)
    river_basin = Column(String(100), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    elevation = Column(Float, nullable=False)
    slope = Column(Float, default=2.0)
    distance_to_river = Column(Float, default=0.5)
    drainage_capacity_index = Column(Float, default=0.45)
    urban_density_imperviousness = Column(Float, default=0.65)
    historical_flood_frequency = Column(Integer, default=5)
    created_at = Column(DateTime, default=datetime.utcnow)

class PredictionHistory(Base):
    __tablename__ = "prediction_history"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    location_id = Column(String(50), nullable=True, index=True)
    location_name = Column(String(100), nullable=True)
    
    # Input environmental parameters
    rainfall_24h = Column(Float, nullable=False)
    rainfall_72h = Column(Float, nullable=False)
    rainfall_7d = Column(Float, nullable=True)
    river_discharge = Column(Float, nullable=False)
    water_level_above_danger = Column(Float, nullable=False)
    soil_moisture = Column(Float, nullable=False)
    humidity = Column(Float, nullable=False)
    temperature = Column(Float, nullable=False)
    elevation = Column(Float, nullable=True)
    slope = Column(Float, nullable=True)
    distance_to_river = Column(Float, nullable=True)
    drainage_capacity_index = Column(Float, nullable=True)
    urban_density_imperviousness = Column(Float, nullable=True)
    
    # ML Outputs
    flood_probability = Column(Float, nullable=False)
    prediction = Column(Integer, nullable=False)  # 0 or 1
    risk_level = Column(String(20), nullable=False, index=True)  # Low, Moderate, High, Critical
    risk_score_percent = Column(Float, nullable=False)
    
    # Explainable AI
    explanation = Column(Text, nullable=True)
    top_risk_drivers = Column(JSON, nullable=True)
    feature_contributions = Column(JSON, nullable=True)
    engineered_features = Column(JSON, nullable=True)

class Alert(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    location_id = Column(String(50), nullable=True, index=True)
    location_name = Column(String(100), nullable=False)
    risk_level = Column(String(20), nullable=False)  # Moderate, High, Critical
    flood_probability = Column(Float, nullable=False)
    message = Column(Text, nullable=False)
    recommendation = Column(Text, nullable=True)
    status = Column(String(20), default="active", index=True)  # active, acknowledged, resolved
    notification_dispatched = Column(Boolean, default=False)

class ModelRecord(Base):
    __tablename__ = "model_records"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    model_name = Column(String(100), nullable=False)
    training_date = Column(DateTime, default=datetime.utcnow)
    is_active = Column(Boolean, default=True)
    validation_accuracy = Column(Float, nullable=True)
    validation_recall = Column(Float, nullable=True)
    validation_f1 = Column(Float, nullable=True)
    validation_roc_auc = Column(Float, nullable=True)
    metrics_summary = Column(JSON, nullable=True)
    feature_importance = Column(JSON, nullable=True)
