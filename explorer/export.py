"""Export genuine held-out model results. Call this AFTER fitting a model."""
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import tempfile
import numpy as np
from sklearn.inspection import permutation_importance
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from data_pipeline.boston import DATASET
from explorer.schemas import ModelInfo


def export_model_info(model, X_test, y_test, output_path, *, model_id,
                      model_name, split_description, dataset=DATASET, dataset_notes=None):
    """Accept a fitted sklearn estimator/pipeline and its untouched held-out inputs.

    X_test must be a DataFrame in the SAME raw-feature schema consumed by model.
    This function never trains the model and cannot verify that the caller kept
    these rows out of training. Supply the exact split used for final evaluation.
    """
    if len(X_test) != len(y_test) or len(X_test) < 2:
        raise ValueError("Need at least two matching held-out input and target rows.")
    if len(X_test.columns) == 0 or not X_test.columns.is_unique:
        raise ValueError("Held-out feature names must be nonempty and unique.")
    actual = np.asarray(y_test, dtype=float).reshape(-1)
    predicted = np.asarray(model.predict(X_test), dtype=float).reshape(-1)
    if len(predicted) != len(actual) or not np.isfinite(predicted).all() or not np.isfinite(actual).all():
        raise ValueError("Targets and predictions must be finite and have equal length.")
    if (actual <= 0).any() or np.var(actual) == 0:
        raise ValueError("Sale prices must be positive and nonconstant for R² evaluation.")
    importance = permutation_importance(model, X_test, actual,
        scoring="r2", n_repeats=5, random_state=3500, n_jobs=1)
    features = sorted([
        {"feature": str(feature), "importance": float(mean), "std": float(std)}
        for feature, mean, std in zip(X_test.columns, importance.importances_mean, importance.importances_std)
    ], key=lambda item: item["importance"], reverse=True)
    # Cap only the plot, not metrics or feature importance calculations.
    indices = np.linspace(0, len(actual)-1, min(len(actual), 2000), dtype=int)
    report = ModelInfo.model_validate({
        "schema_version": 1, "model_id": model_id, "model_name": model_name,
        "generated_at": datetime.now(timezone.utc).isoformat(), "dataset": dataset,
        "split_description": split_description, "test_rows": len(actual),
        "metrics": {"mae": float(mean_absolute_error(actual, predicted)),
                    "rmse": float(np.sqrt(mean_squared_error(actual, predicted))),
                    "r2": float(r2_score(actual, predicted))},
        "importance_method": "Held-out permutation importance: decrease in R², 5 repeats, seed 3500",
        "feature_importances": features,
        "evaluation_points": [{"actual": float(actual[i]), "predicted": float(predicted[i])} for i in indices],
        "notes": (list(dataset_notes) if dataset_notes is not None else ["Prices reflect recorded Boston sales (2023–2025), not today's market."]) + [
                  "MAE and RMSE are in USD; MAE is not an individual confidence interval.",
                  "Permutation importance measures this model's reliance on a feature, not causal effects.",
                  "Correlated inputs can share importance; negative estimates can occur.",
                  "The chart displays at most 2,000 held-out rows; metrics use every held-out row."]})
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Avoid exposing a partially written JSON file to concurrent API readers.
    name = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False, encoding="utf-8") as f:
            name = f.name
            json.dump(report.model_dump(), f, indent=2, allow_nan=False)
        os.replace(name, path)
    finally:
        if name and Path(name).exists():
            Path(name).unlink()
    return report.model_dump()
