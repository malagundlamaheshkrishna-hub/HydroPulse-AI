"""
FloodGuard AI - Data Preprocessing & Feature Engineering Pipeline
Handles data cleaning, feature engineering, physical consistency validation,
and chronological train/validation/test splitting without data leakage.
"""

import os
import json
import joblib
import numpy as np
import pandas as pd
from typing import Tuple, Dict, Any, List
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer

# Features used for model training and prediction
FEATURE_COLUMNS = [
    "rainfall_24h",
    "rainfall_72h",
    "rainfall_7d",
    "river_discharge",
    "water_level_above_danger",
    "soil_moisture",
    "humidity",
    "temperature",
    "elevation",
    "slope",
    "distance_to_river",
    "drainage_capacity_index",
    "urban_density_imperviousness",
    "historical_flood_frequency",
    # Engineered features
    "antecedent_rain_index",
    "runoff_potential_index",
    "topographic_wetness_proxy",
    "inundation_exposure_index"
]

TARGET_COLUMN = "flood_occurred"

def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Derives physically grounded hydrological features from raw inputs.
    """
    df = df.copy()
    
    # 1. Antecedent Precipitation Index (API): decaying memory of previous rain
    rain_24 = df["rainfall_24h"].clip(lower=0.0)
    rain_72 = df["rainfall_72h"].clip(lower=0.0)
    rain_7d = df.get("rainfall_7d", rain_72 * 1.5).clip(lower=0.0)
    
    df["antecedent_rain_index"] = (
        0.50 * rain_24 +
        0.35 * (rain_72 - rain_24).clip(lower=0.0) +
        0.15 * (rain_7d - rain_72).clip(lower=0.0)
    )
    
    # 2. Runoff Potential: interaction between rainfall intensity, soil saturation, and imperviousness
    sm_ratio = (df["soil_moisture"].clip(0.0, 100.0) / 100.0)
    impervious = df["urban_density_imperviousness"].clip(0.0, 1.0)
    df["runoff_potential_index"] = (rain_24 / 50.0) * sm_ratio * (0.3 + 0.7 * impervious)
    
    # 3. Topographic Wetness Proxy: rainfall over slope tangent
    slope_rad = np.radians(df["slope"].clip(lower=0.5, upper=60.0))
    df["topographic_wetness_proxy"] = np.log((rain_72 + 5.0) / (np.tan(slope_rad) + 0.05))
    
    # 4. Inundation Exposure Index: water level surge relative to river distance
    dist = df["distance_to_river"].clip(lower=0.1)
    water_surge = (df["water_level_above_danger"] + 2.5).clip(lower=0.0)
    df["inundation_exposure_index"] = water_surge / (dist ** 0.5)
    
    return df

class PreprocessingPipeline:
    """
    End-to-end preprocessing, scaling, and validation pipeline.
    """
    def __init__(self):
        self.imputer = SimpleImputer(strategy="median")
        self.scaler = StandardScaler()
        self.feature_columns = FEATURE_COLUMNS
        self.target_column = TARGET_COLUMN
        self.is_fitted = False
        self.feature_stats = {}

    def fit(self, X: pd.DataFrame) -> "PreprocessingPipeline":
        X_eng = engineer_features(X)
        X_subset = X_eng[self.feature_columns]
        
        # Calculate stats for input validation and fallback
        self.feature_stats = {
            col: {
                "mean": float(X_subset[col].mean()),
                "std": float(X_subset[col].std()),
                "min": float(X_subset[col].min()),
                "max": float(X_subset[col].max()),
                "median": float(X_subset[col].median())
            }
            for col in self.feature_columns
        }
        
        X_imputed = self.imputer.fit_transform(X_subset)
        self.scaler.fit(X_imputed)
        self.is_fitted = True
        return self

    def transform(self, X: pd.DataFrame) -> np.ndarray:
        if not self.is_fitted:
            raise ValueError("Pipeline must be fitted before transforming data.")
        X_eng = engineer_features(X)
        X_subset = X_eng[self.feature_columns]
        X_imputed = self.imputer.transform(X_subset)
        return self.scaler.transform(X_imputed)

    def fit_transform(self, X: pd.DataFrame) -> np.ndarray:
        return self.fit(X).transform(X)

    def save(self, filepath: str):
        joblib.dump(self, filepath)

    @classmethod
    def load(cls, filepath: str) -> "PreprocessingPipeline":
        return joblib.load(filepath)

def split_chronologically(df: pd.DataFrame, 
                          train_end_year: int = 2021, 
                          val_end_year: int = 2023) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Performs chronological splitting to rigorously evaluate temporal generalization
    and prevent future information leakage.
    """
    df["year"] = pd.to_datetime(df["date"]).dt.year
    train_df = df[df["year"] <= train_end_year].copy()
    val_df = df[(df["year"] > train_end_year) & (df["year"] <= val_end_year)].copy()
    test_df = df[df["year"] > val_end_year].copy()
    
    return train_df, val_df, test_df
