import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from data_pipeline import (
    CATEGORICAL_FEATURES, FEATURES, NUMERIC_FEATURES, TARGET, clean_ames, load_ames,
)

ROOT = Path(__file__).resolve().parent.parent
MODEL_PATH = ROOT / "model" / "model.joblib"
METRICS_PATH = ROOT / "model" / "metrics.json"


def make_model(regressor):
    prep = ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
        ("num", "passthrough", NUMERIC_FEATURES),
    ])
    return Pipeline([("prep", prep), ("reg", regressor)])


def evaluate(model, df):
    pred = model.predict(df[FEATURES])
    y = df[TARGET]
    return {
        "mae": float(mean_absolute_error(y, pred)),
        "rmse": float(np.sqrt(mean_squared_error(y, pred))),
        "r2": float(r2_score(y, pred)),
        "n": int(len(df)),
    }


def main():
    df = clean_ames(load_ames())

    # 60% train / 20% validation / 20% test
    train, rest = train_test_split(df, test_size=0.4, random_state=42)
    val, test = train_test_split(rest, test_size=0.5, random_state=42)
    print(f"rows: train={len(train)} val={len(val)} test={len(test)}")

    candidates = {
        "linear_regression": make_model(LinearRegression()),
        "random_forest": make_model(RandomForestRegressor(n_estimators=100, random_state=42, n_jobs=-1)),
    }

    results = {}
    for name, model in candidates.items():
        model.fit(train[FEATURES], train[TARGET])
        results[name] = {"validation": evaluate(model, val)}
        print(name, "validation:", results[name]["validation"])

    best_name = min(results, key=lambda n: results[n]["validation"]["mae"])
    best = candidates[best_name]
    test_metrics = evaluate(best, test)
    print(f"best on validation: {best_name}\ntest: {test_metrics}")

    metrics = {
        "best_model": best_name,
        "all_models": results,
        "test": test_metrics,
        "numeric_features": NUMERIC_FEATURES,
        "categorical_features": CATEGORICAL_FEATURES,
        "features": FEATURES,
        "categories": {c: sorted(df[c].astype(str).unique().tolist()) for c in CATEGORICAL_FEATURES},
        "price_range": [float(df[TARGET].min()), float(df[TARGET].max())],
    }

    # Refit the winner on train+validation before saving (test stays untouched for reporting).
    both = pd.concat([train, val])
    best.fit(both[FEATURES], both[TARGET])
    joblib.dump(best, MODEL_PATH)
    METRICS_PATH.write_text(json.dumps(metrics, indent=2))
    print(f"saved {MODEL_PATH.name} and {METRICS_PATH.name}")


if __name__ == "__main__":
    main()
