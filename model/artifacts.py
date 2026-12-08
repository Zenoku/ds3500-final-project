"""Canonical artifact locations shared by Boston training and serving."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARTIFACT_DIR = ROOT / 'model' / 'boston'
MODEL_PATH = ARTIFACT_DIR / 'model.joblib'
METRICS_PATH = ARTIFACT_DIR / 'metrics.json'
REPORT_PATH = ARTIFACT_DIR / 'model_info.json'
SPLIT_PATH = ARTIFACT_DIR / 'split_manifest.csv'
