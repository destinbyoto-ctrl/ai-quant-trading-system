"""Entraînement complet : splits temporels, comparaison, sauvegarde versionnée."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import pandas as pd

from .dataset import make_dataset, time_series_split
from .models import train_and_compare

MODEL_DIR = Path("models")


def train_models(df: pd.DataFrame, horizon: int = 3, threshold: float = 0.0) -> dict:
    X, y = make_dataset(df, horizon=horizon, threshold=threshold)
    if len(X) < 500:
        raise ValueError(f"pas assez d'échantillons pour entraîner ({len(X)} < 500)")
    train, val, test = time_series_split(len(X))
    report = train_and_compare(
        X.iloc[train], y.iloc[train],
        X.iloc[val], y.iloc[val],
        X.iloc[test], y.iloc[test],
    )
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    version = f"{report['best']}_{stamp}"
    path = MODEL_DIR / f"{version}.joblib"
    report["version"] = version
    report["dataset"] = {
        "samples": int(len(X)),
        "features": list(X.columns),
        "horizon": horizon,
        "threshold": threshold,
        "positive_rate": round(float(y.mean()), 4),
    }
    (MODEL_DIR / f"{version}.json").write_text(json.dumps(report, indent=2))
    # Le modèle retenu n'est jamais promu automatiquement : il reste un candidat.
    return report


def save_model(model, name: str) -> Path:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    path = MODEL_DIR / f"{name}.joblib"
    joblib.dump(model, path)
    return path
