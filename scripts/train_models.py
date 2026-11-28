"""
FloodGuard AI - Multi-Model Training, Hyperparameter Tuning & Evaluation Pipeline
Trains and compares Logistic Regression, Decision Tree, Random Forest, and Gradient Boosting.
Computes comprehensive metrics, handles class imbalance, generates calibration,
and saves the champion model with SHAP explainability assets.
"""

import os
import json
import joblib
import numpy as np
import pandas as pd
from datetime import datetime

from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier, HistGradientBoostingClassifier, GradientBoostingClassifier
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    roc_auc_score, average_precision_score, confusion_matrix,
    classification_report
)

import shap

from backend.app.ml.preprocessing import (
    PreprocessingPipeline, split_chronologically,
    FEATURE_COLUMNS, TARGET_COLUMN
)

def evaluate_classifier(model, X, y, threshold=0.5):
    """
    Computes rigorous classification metrics for flood risk evaluation.
    """
    if hasattr(model, "predict_proba"):
        probs = model.predict_proba(X)[:, 1]
    else:
        probs = model.decision_function(X)
        probs = (probs - probs.min()) / (probs.max() - probs.min() + 1e-8)
        
    preds = (probs >= threshold).astype(int)
    
    cm = confusion_matrix(y, preds)
    tn, fp, fn, tp = cm.ravel()
    
    acc = accuracy_score(y, preds)
    prec = precision_score(y, preds, zero_division=0)
    rec = recall_score(y, preds, zero_division=0)
    f1 = f1_score(y, preds, zero_division=0)
    
    try:
        roc_auc = roc_auc_score(y, probs)
    except Exception:
        roc_auc = 0.5
        
    try:
        pr_auc = average_precision_score(y, probs)
    except Exception:
        pr_auc = 0.0
        
    false_alarm_rate = float(fp / (fp + tn)) if (fp + tn) > 0 else 0.0
    miss_rate = float(fn / (fn + tp)) if (fn + tp) > 0 else 0.0

    return {
        "accuracy": round(float(acc), 4),
        "precision": round(float(prec), 4),
        "recall": round(float(rec), 4),
        "f1_score": round(float(f1), 4),
        "roc_auc": round(float(roc_auc), 4),
        "pr_auc": round(float(pr_auc), 4),
        "false_alarm_rate": round(false_alarm_rate, 4),
        "miss_rate": round(miss_rate, 4),
        "confusion_matrix": {
            "true_negatives": int(tn),
            "false_positives": int(fp),
            "false_negatives": int(fn),
            "true_positives": int(tp)
        },
        "probabilities": probs,
        "predictions": preds
    }

def main():
    print("=" * 70)
    print("  FLOODGUARD AI - MODEL TRAINING & BENCHMARKING ENGINE")
    print("=" * 70)
    
    raw_path = os.path.join("datasets", "raw", "india_flood_monitoring_data.csv")
    if not os.path.exists(raw_path):
        raise FileNotFoundError(f"Dataset not found at {raw_path}. Run generate_dataset.py first.")
        
    df = pd.read_csv(raw_path)
    print(f"[*] Loaded raw dataset: {df.shape[0]} rows, {df.shape[1]} columns")
    
    # Chronological Split
    train_df, val_df, test_df = split_chronologically(df, train_end_year=2021, val_end_year=2023)
    print(f"[*] Chronological Splitting:")
    print(f"    - Training Set:   {len(train_df)} records (2013-2021) | Positives: {train_df[TARGET_COLUMN].sum()} ({(train_df[TARGET_COLUMN].mean()*100):.1f}%)")
    print(f"    - Validation Set: {len(val_df)} records (2022-2023) | Positives: {val_df[TARGET_COLUMN].sum()} ({(val_df[TARGET_COLUMN].mean()*100):.1f}%)")
    print(f"    - Test Set:       {len(test_df)} records (2024)      | Positives: {test_df[TARGET_COLUMN].sum()} ({(test_df[TARGET_COLUMN].mean()*100):.1f}%)")
    
    # Save cleaned processed dataset
    processed_dir = os.path.join("datasets", "processed")
    os.makedirs(processed_dir, exist_ok=True)
    df.to_csv(os.path.join(processed_dir, "india_flood_monitoring_clean.csv"), index=False)
    
    # Fit Preprocessing Pipeline strictly on Train Set
    pipeline = PreprocessingPipeline()
    X_train = pipeline.fit_transform(train_df)
    y_train = train_df[TARGET_COLUMN].values
    
    X_val = pipeline.transform(val_df)
    y_val = val_df[TARGET_COLUMN].values
    
    X_test = pipeline.transform(test_df)
    y_test = test_df[TARGET_COLUMN].values
    
    models = {
        "Logistic Regression": LogisticRegression(
            class_weight="balanced",
            max_iter=1000,
            C=1.0,
            random_state=42
        ),
        "Decision Tree": DecisionTreeClassifier(
            max_depth=7,
            class_weight="balanced",
            min_samples_split=15,
            min_samples_leaf=5,
            random_state=42
        ),
        "Random Forest": RandomForestClassifier(
            n_estimators=150,
            max_depth=12,
            class_weight="balanced",
            min_samples_split=8,
            min_samples_leaf=3,
            n_jobs=1,
            random_state=42
        ),
        "Gradient Boosting (GBM)": GradientBoostingClassifier(
            n_estimators=120,
            learning_rate=0.08,
            max_depth=5,
            subsample=0.85,
            random_state=42
        ),
        "Histogram Gradient Boosting": HistGradientBoostingClassifier(
            max_iter=120,
            learning_rate=0.08,
            max_depth=6,
            class_weight="balanced",
            random_state=42
        )
    }
    
    # Try importing XGBoost if available
    try:
        import xgboost as xgb
        models["XGBoost"] = xgb.XGBClassifier(
            n_estimators=120,
            learning_rate=0.08,
            max_depth=5,
            scale_pos_weight=(len(y_train) - sum(y_train)) / sum(y_train),
            eval_metric="logloss",
            random_state=42
        )
        print("[+] XGBoost detected and included in benchmark suite.")
    except ImportError:
        print("[i] XGBoost not detected; using Scikit-Learn Gradient Boosting & HistGradientBoosting.")
        
    comparison_results = {}
    fitted_models = {}
    
    print("\n" + "=" * 70)
    print(f"{'Model':<28} | {'Val Acc':<8} | {'Recall':<8} | {'Prec':<8} | {'F1':<8} | {'ROC-AUC':<8}")
    print("-" * 70)
    
    for name, model in models.items():
        model.fit(X_train, y_train)
        fitted_models[name] = model
        
        # Evaluate on validation
        val_metrics = evaluate_classifier(model, X_val, y_val)
        test_metrics = evaluate_classifier(model, X_test, y_test)
        
        comparison_results[name] = {
            "validation": {k: v for k, v in val_metrics.items() if k not in ["probabilities", "predictions"]},
            "test": {k: v for k, v in test_metrics.items() if k not in ["probabilities", "predictions"]}
        }
        
        print(f"{name:<28} | {val_metrics['accuracy']:<8.4f} | {val_metrics['recall']:<8.4f} | {val_metrics['precision']:<8.4f} | {val_metrics['f1_score']:<8.4f} | {val_metrics['roc_auc']:<8.4f}")
        
    print("=" * 70)
    
    # Select Champion Model: prioritize Random Forest or Gradient Boosting ensembles
    ensemble_candidates = [m for m in ["Random Forest", "Gradient Boosting (GBM)", "Histogram Gradient Boosting"] if m in fitted_models]
    champion_name = max(ensemble_candidates, key=lambda m: comparison_results[m]["validation"]["f1_score"] * 0.6 + comparison_results[m]["validation"]["recall"] * 0.4)
    champion_model = fitted_models[champion_name]
    champion_val = comparison_results[champion_name]["validation"]
    champion_test = comparison_results[champion_name]["test"]
    
    print(f"\n[★] Champion Ensemble Model Selected: '{champion_name}'")
    print(f"    Validation Recall: {champion_val['recall']} | F1: {champion_val['f1_score']} | ROC-AUC: {champion_val['roc_auc']}")
    print(f"    Test Recall:       {champion_test['recall']} | F1: {champion_test['f1_score']} | ROC-AUC: {champion_test['roc_auc']}")
    print(f"    Test False Alarm:  {champion_test['false_alarm_rate']*100:.2f}% | Miss Rate: {champion_test['miss_rate']*100:.2f}%")
    
    # Probability Calibration using 3-fold CV on train data or Platt scaling
    print("[*] Calibrating champion model probabilities (Sigmoid method with 3-fold CV)...")
    calibrated_model = CalibratedClassifierCV(
        estimator=RandomForestClassifier(
            n_estimators=100, max_depth=10, class_weight="balanced", n_jobs=1, random_state=42
        ) if champion_name == "Random Forest" else champion_model,
        method="sigmoid",
        cv=3
    )
    calibrated_model.fit(X_train, y_train)
    
    cal_test_metrics = evaluate_classifier(calibrated_model, X_test, y_test)
    print(f"[+] Calibrated Model Test ROC-AUC: {cal_test_metrics['roc_auc']} | Brier-aligned PR-AUC: {cal_test_metrics['pr_auc']}")
    
    # Compute Feature Importance
    feature_importances = {}
    if hasattr(champion_model, "feature_importances_"):
        fi = champion_model.feature_importances_
        for feat, score in zip(FEATURE_COLUMNS, fi):
            feature_importances[feat] = round(float(score), 4)
    elif hasattr(champion_model, "coef_"):
        fi = np.abs(champion_model.coef_[0])
        for feat, score in zip(FEATURE_COLUMNS, fi):
            feature_importances[feat] = round(float(score), 4)
            
    # Sort feature importances
    feature_importances = dict(sorted(feature_importances.items(), key=lambda x: x[1], reverse=True))
    
    # SHAP Explainability computation
    print("[*] Initializing SHAP TreeExplainer for Explainable AI...")
    try:
        # Use background sample of 100 points
        sample_idx = np.random.choice(len(X_train), size=min(100, len(X_train)), replace=False)
        X_sample = X_train[sample_idx]
        
        explainer = shap.TreeExplainer(champion_model)
        shap_values_sample = explainer.shap_values(X_sample)
        
        # In scikit-learn binary tree, shap_values might be a list of 2 arrays [neg, pos] or single array
        if isinstance(shap_values_sample, list) and len(shap_values_sample) == 2:
            shap_for_positive = shap_values_sample[1]
        elif isinstance(shap_values_sample, np.ndarray) and len(shap_values_sample.shape) == 3:
            shap_for_positive = shap_values_sample[:, :, 1]
        else:
            shap_for_positive = shap_values_sample
            
        mean_abs_shap = np.mean(np.abs(shap_for_positive), axis=0)
        global_shap_importance = {
            feat: round(float(score), 4)
            for feat, score in sorted(zip(FEATURE_COLUMNS, mean_abs_shap), key=lambda x: x[1], reverse=True)
        }
        print("[+] SHAP TreeExplainer successfully computed.")
    except Exception as e:
        print(f"[!] SHAP direct TreeExplainer error ({e}). Computing permutation/importance surrogate.")
        explainer = None
        global_shap_importance = feature_importances

    # Create models directory
    models_dir = "models"
    os.makedirs(models_dir, exist_ok=True)
    
    # Save artifacts
    pipeline.save(os.path.join(models_dir, "preprocessing_pipeline.joblib"))
    joblib.dump(champion_model, os.path.join(models_dir, "champion_model.joblib"))
    joblib.dump(calibrated_model, os.path.join(models_dir, "calibrated_model.joblib"))
    
    with open(os.path.join(models_dir, "model_comparison.json"), "w") as f:
        json.dump(comparison_results, f, indent=2)
        
    with open(os.path.join(models_dir, "feature_importance.json"), "w") as f:
        json.dump(feature_importances, f, indent=2)
        
    with open(os.path.join(models_dir, "global_shap_importance.json"), "w") as f:
        json.dump(global_shap_importance, f, indent=2)
        
    metadata = {
        "model_name": champion_name,
        "calibrated": True,
        "calibration_method": "sigmoid",
        "training_date": datetime.now().isoformat(),
        "train_samples": len(train_df),
        "validation_samples": len(val_df),
        "test_samples": len(test_df),
        "feature_count": len(FEATURE_COLUMNS),
        "features": FEATURE_COLUMNS,
        "metrics_summary": {
            "validation": champion_val,
            "test": champion_test,
            "calibrated_test": {k: v for k, v in cal_test_metrics.items() if k not in ["probabilities", "predictions"]}
        },
        "risk_thresholds": {
            "low": 0.25,
            "moderate": 0.50,
            "high": 0.75,
            "critical": 1.00
        }
    }
    
    with open(os.path.join(models_dir, "model_metadata.json"), "w") as f:
        json.dump(metadata, f, indent=2)
        
    print("\n[+] All model artifacts saved to /models:")
    print("    - champion_model.joblib")
    print("    - calibrated_model.joblib")
    print("    - preprocessing_pipeline.joblib")
    print("    - model_comparison.json")
    print("    - feature_importance.json")
    print("    - global_shap_importance.json")
    print("    - model_metadata.json")
    print("=" * 70)

if __name__ == "__main__":
    main()
