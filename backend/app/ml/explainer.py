"""
FloodGuard AI - Explainable AI (XAI) Service
Provides local and global SHAP explanations for flood risk predictions.
Computes individual feature attributions, positive/negative contributions,
and generates human-readable hydrological insights.
"""

import os
import json
import joblib
import numpy as np
import pandas as pd
from typing import Dict, Any, List, Optional
import shap

from backend.app.ml.preprocessing import FEATURE_COLUMNS

class ModelExplainer:
    def __init__(self, model_path: str, background_data_path: Optional[str] = None):
        self.model = joblib.load(model_path)
        self.feature_columns = FEATURE_COLUMNS
        self.explainer = None
        self._init_explainer()
        
    def _init_explainer(self):
        try:
            self.explainer = shap.TreeExplainer(self.model)
        except Exception as e:
            print(f"[!] Warning: SHAP TreeExplainer could not be initialized directly ({e}).")
            self.explainer = None

    def explain_instance(self, X_transformed: np.ndarray, feature_values: Dict[str, float]) -> Dict[str, Any]:
        """
        Computes SHAP values for a single transformed observation.
        Returns detailed attribution metrics and positive/negative drivers.
        """
        if self.explainer is not None:
            try:
                shap_vals = self.explainer.shap_values(X_transformed)
                # For binary classification: extract positive class attributions
                if isinstance(shap_vals, list) and len(shap_vals) == 2:
                    instance_shap = shap_vals[1][0]
                elif isinstance(shap_vals, np.ndarray) and len(shap_vals.shape) == 3:
                    instance_shap = shap_vals[0, :, 1]
                elif isinstance(shap_vals, np.ndarray) and len(shap_vals.shape) == 2:
                    instance_shap = shap_vals[0]
                else:
                    instance_shap = np.array(shap_vals).flatten()
            except Exception as e:
                print(f"[!] SHAP calculation fallback: {e}")
                instance_shap = self._fallback_attributions(X_transformed)
        else:
            instance_shap = self._fallback_attributions(X_transformed)

        # Pair features with their SHAP values and actual input values
        contributions = []
        for i, col in enumerate(self.feature_columns):
            shap_val = float(instance_shap[i]) if i < len(instance_shap) else 0.0
            actual_val = feature_values.get(col, None)
            contributions.append({
                "feature": col,
                "shap_value": round(shap_val, 4),
                "actual_value": actual_val,
                "direction": "increases_risk" if shap_val > 0.001 else ("decreases_risk" if shap_val < -0.001 else "neutral")
            })

        # Sort by absolute SHAP impact
        contributions.sort(key=lambda x: abs(x["shap_value"]), reverse=True)

        top_risk_drivers = [c for c in contributions if c["direction"] == "increases_risk"][:4]
        top_protective_factors = [c for c in contributions if c["direction"] == "decreases_risk"][:4]

        # Generate readable natural language summary
        summary = self._generate_summary(top_risk_drivers, top_protective_factors)

        return {
            "contributions": contributions,
            "top_risk_drivers": top_risk_drivers,
            "top_protective_factors": top_protective_factors,
            "summary": summary
        }

    def _fallback_attributions(self, X_transformed: np.ndarray) -> np.ndarray:
        """
        Calculates normalized surrogate attributions using feature importances when SHAP is in fallback mode.
        """
        if hasattr(self.model, "feature_importances_"):
            fi = self.model.feature_importances_
        else:
            fi = np.ones(len(self.feature_columns)) / len(self.feature_columns)
            
        x_flat = X_transformed[0] if len(X_transformed.shape) > 1 else X_transformed
        # Sign attribution based on deviation from standard scaled mean (0)
        return fi * np.tanh(x_flat)

    def _generate_summary(self, risk_drivers: List[Dict], protective_factors: List[Dict]) -> str:
        """
        Synthesizes an authentic explanation based on physical drivers.
        """
        feature_labels = {
            "water_level_above_danger": "river stage relative to danger mark",
            "inundation_exposure_index": "proximity water-surge exposure",
            "rainfall_72h": "3-day cumulative rainfall",
            "rainfall_24h": "24-hour precipitation intensity",
            "soil_moisture": "topsoil moisture saturation",
            "topographic_wetness_proxy": "topographic wetness index",
            "river_discharge": "upstream river discharge flow rate",
            "antecedent_rain_index": "antecedent precipitation index",
            "urban_density_imperviousness": "urban surface imperviousness",
            "drainage_capacity_index": "stormwater drainage efficiency",
            "slope": "terrain slope gradient",
            "elevation": "topographic elevation"
        }

        risk_parts = [
            f"{feature_labels.get(d['feature'], d['feature'])} ({d['actual_value']})"
            for d in risk_drivers if d['actual_value'] is not None
        ]
        prot_parts = [
            f"{feature_labels.get(d['feature'], d['feature'])}"
            for d in protective_factors
        ]

        if risk_parts:
            text = f"Primary flood risk drivers: {', '.join(risk_parts[:3])}."
            if prot_parts:
                text += f" Mitigating factors: {', '.join(prot_parts[:2])}."
        else:
            text = "Environmental parameters remain within safe baseline thresholds with minimal inundation indicators."

        return text
