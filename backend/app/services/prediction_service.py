"""
FloodGuard AI - Reusable Prediction Service
Validates environmental inputs, executes preprocessing pipeline,
generates calibrated flood probabilities, risk tier classification,
and SHAP Explainable AI attributions.
"""

import os
import json
import joblib
import numpy as np
import pandas as pd
from typing import Dict, Any, Optional

from backend.app.ml.preprocessing import PreprocessingPipeline, engineer_features, FEATURE_COLUMNS
from backend.app.ml.explainer import ModelExplainer

# Default physical bounds for validation
FEATURE_BOUNDS = {
    "rainfall_24h": (0.0, 600.0),
    "rainfall_72h": (0.0, 1200.0),
    "rainfall_7d": (0.0, 2000.0),
    "river_discharge": (0.0, 60000.0),
    "water_level_above_danger": (-10.0, 15.0),
    "soil_moisture": (0.0, 100.0),
    "humidity": (0.0, 100.0),
    "temperature": (-15.0, 60.0),
    "elevation": (-10.0, 5000.0),
    "slope": (0.0, 80.0),
    "distance_to_river": (0.01, 100.0),
    "drainage_capacity_index": (0.0, 1.0),
    "urban_density_imperviousness": (0.0, 1.0),
    "historical_flood_frequency": (0, 50)
}

DEFAULT_VALUES = {
    "rainfall_24h": 0.0,
    "rainfall_72h": 0.0,
    "rainfall_7d": 0.0,
    "river_discharge": 2500.0,
    "water_level_above_danger": -1.5,
    "soil_moisture": 35.0,
    "humidity": 65.0,
    "temperature": 28.0,
    "elevation": 35.0,
    "slope": 2.0,
    "distance_to_river": 1.0,
    "drainage_capacity_index": 0.45,
    "urban_density_imperviousness": 0.65,
    "historical_flood_frequency": 6
}

RISK_THRESHOLDS = {
    "low": 0.25,
    "moderate": 0.50,
    "high": 0.75
}

class PredictionService:
    def __init__(self, models_dir: str = "models"):
        self.models_dir = models_dir
        self.pipeline: Optional[PreprocessingPipeline] = None
        self.champion_model = None
        self.calibrated_model = None
        self.explainer: Optional[ModelExplainer] = None
        self.metadata = {}
        self.feature_importance = {}
        self.comparison_data = {}
        self.load_artifacts()

    def load_artifacts(self):
        pipeline_path = os.path.join(self.models_dir, "preprocessing_pipeline.joblib")
        champion_path = os.path.join(self.models_dir, "champion_model.joblib")
        calibrated_path = os.path.join(self.models_dir, "calibrated_model.joblib")
        meta_path = os.path.join(self.models_dir, "model_metadata.json")
        fi_path = os.path.join(self.models_dir, "feature_importance.json")
        comp_path = os.path.join(self.models_dir, "model_comparison.json")

        if not os.path.exists(pipeline_path) or not os.path.exists(calibrated_path):
            raise FileNotFoundError("Trained model artifacts not found. Please run train_models.py first.")

        self.pipeline = PreprocessingPipeline.load(pipeline_path)
        self.champion_model = joblib.load(champion_path)
        self.calibrated_model = joblib.load(calibrated_path)
        self.explainer = ModelExplainer(champion_path)

        if os.path.exists(meta_path):
            with open(meta_path, "r") as f:
                self.metadata = json.load(f)

        if os.path.exists(fi_path):
            with open(fi_path, "r") as f:
                self.feature_importance = json.load(f)

        if os.path.exists(comp_path):
            with open(comp_path, "r") as f:
                self.comparison_data = json.load(f)

    def validate_and_sanitize(self, raw_inputs: Dict[str, Any]) -> Dict[str, float]:
        """
        Validates incoming environmental inputs against physical bounds and fills sensible defaults.
        """
        sanitized = {}
        for feat, (low, high) in FEATURE_BOUNDS.items():
            val = raw_inputs.get(feat, None)
            if val is None or not isinstance(val, (int, float)) or np.isnan(val):
                sanitized[feat] = DEFAULT_VALUES[feat]
            else:
                sanitized[feat] = float(np.clip(val, low, high))
        return sanitized

    def classify_risk(self, probability: float) -> Dict[str, Any]:
        """
        Maps calibrated probability into operational risk tiers with standardized action guidance.
        """
        if probability >= RISK_THRESHOLDS["high"]:
            tier = "Critical"
            color = "#ef4444"  # Red
            recommendation = "Imminent severe inundation risk. Activate emergency municipal drainage, trigger catchment warning sirens, and advise low-lying perimeter evacuation."
        elif probability >= RISK_THRESHOLDS["moderate"]:
            tier = "High"
            color = "#f97316"  # Orange
            recommendation = "High flood vulnerability. Close sluice gates, mobilize emergency response teams, and monitor river gauging telemetry continuously."
        elif probability >= RISK_THRESHOLDS["low"]:
            tier = "Moderate"
            color = "#eab308"  # Amber
            recommendation = "Elevated runoff conditions. Inspect stormwater culverts, prepare retention reservoirs, and issue advisories to flood-prone neighborhoods."
        else:
            tier = "Low"
            color = "#10b981"  # Emerald Green
            recommendation = "Normal hydrological conditions. Standard catchment monitoring active with no acute flood warnings."

        return {
            "risk_tier": tier,
            "risk_color": color,
            "recommendation": recommendation,
            "risk_score_percent": round(probability * 100, 1)
        }

    def predict(self, raw_inputs: Dict[str, Any], location_info: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        End-to-end inference execution: input validation, feature engineering,
        calibrated probability prediction, and SHAP Explainable AI attribution.
        """
        sanitized = self.validate_and_sanitize(raw_inputs)
        
        # Build DataFrame for feature engineering
        input_df = pd.DataFrame([sanitized])
        
        # Transform through trained pipeline
        X_transformed = self.pipeline.transform(input_df)
        
        # Generate prediction and calibrated probability
        # Calibrated model provides well-calibrated posterior probabilities
        if hasattr(self.calibrated_model, "predict_proba"):
            probs = self.calibrated_model.predict_proba(X_transformed)[0]
            flood_prob = float(probs[1])
        else:
            probs = self.champion_model.predict_proba(X_transformed)[0]
            flood_prob = float(probs[1])
            
        flood_occurred_pred = 1 if flood_prob >= 0.50 else 0
        risk_info = self.classify_risk(flood_prob)
        
        # Compute engineered features for full explanation transparency
        engineered_df = engineer_features(input_df)
        all_feature_values = {col: round(float(engineered_df[col].iloc[0]), 2) for col in FEATURE_COLUMNS}
        
        # SHAP Explainability
        explanation = self.explainer.explain_instance(X_transformed, all_feature_values)

        return {
            "prediction": flood_occurred_pred,
            "flood_probability": round(flood_prob, 4),
            "risk_level": risk_info["risk_tier"],
            "risk_score_percent": risk_info["risk_score_percent"],
            "risk_color": risk_info["risk_color"],
            "recommendation": risk_info["recommendation"],
            "explanation": explanation["summary"],
            "top_risk_drivers": explanation["top_risk_drivers"],
            "top_protective_factors": explanation["top_protective_factors"],
            "feature_contributions": explanation["contributions"],
            "sanitized_inputs": sanitized,
            "engineered_features": {
                "antecedent_rain_index": all_feature_values["antecedent_rain_index"],
                "runoff_potential_index": all_feature_values["runoff_potential_index"],
                "topographic_wetness_proxy": all_feature_values["topographic_wetness_proxy"],
                "inundation_exposure_index": all_feature_values["inundation_exposure_index"]
            },
            "location_info": location_info or {},
            "model_metadata": {
                "model_name": self.metadata.get("model_name", "Random Forest Classifier"),
                "calibration": "Sigmoid (Platt Scaling)",
                "feature_count": len(FEATURE_COLUMNS)
            }
        }

# Singleton instance
_prediction_service_instance = None

def get_prediction_service() -> PredictionService:
    global _prediction_service_instance
    if _prediction_service_instance is None:
        _prediction_service_instance = PredictionService()
    return _prediction_service_instance
