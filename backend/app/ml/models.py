"""Modèles de Machine Learning comparés sur les mêmes splits."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, precision_score, recall_score, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


def candidate_models(random_state: int = 42) -> dict:
    return {
        "random_forest": RandomForestClassifier(
            n_estimators=300, max_depth=6, min_samples_leaf=50,
            random_state=random_state, n_jobs=-1, class_weight="balanced_subsample",
        ),
        "gradient_boosting": HistGradientBoostingClassifier(
            max_depth=4, learning_rate=0.05, max_iter=300, random_state=random_state,
        ),
        "logistic_regression": Pipeline([
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(max_iter=2000, class_weight="balanced")),
        ]),
    }


@dataclass
class TrainedModel:
    name: str
    model: object
    metrics: dict


def _evaluate(model, X: pd.DataFrame, y: pd.Series) -> dict:
    if len(X) == 0:
        return {"samples": 0}
    proba = model.predict_proba(X)[:, 1]
    pred = (proba >= 0.5).astype(int)
    metrics = {
        "samples": int(len(X)),
        "accuracy": round(float(accuracy_score(y, pred)), 4),
        "precision": round(float(precision_score(y, pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y, pred, zero_division=0)), 4),
        "base_rate": round(float(np.mean(y)), 4),
    }
    if len(np.unique(y)) > 1:
        metrics["roc_auc"] = round(float(roc_auc_score(y, proba)), 4)
    return metrics


def train_and_compare(X_train, y_train, X_val, y_val, X_test, y_test, random_state: int = 42) -> dict:
    results: dict[str, TrainedModel] = {}
    for name, model in candidate_models(random_state).items():
        model.fit(X_train, y_train)
        results[name] = TrainedModel(
            name=name,
            model=model,
            metrics={
                "train": _evaluate(model, X_train, y_train),
                "validation": _evaluate(model, X_val, y_val),
                "test": _evaluate(model, X_test, y_test),
            },
        )
    ranked = sorted(
        results.values(),
        key=lambda m: m.metrics.get("validation", {}).get("roc_auc", 0.0),
        reverse=True,
    )
    return {
        "models": {m.name: m.metrics for m in ranked},
        "best": ranked[0].name if ranked else None,
        "best_validation_auc": ranked[0].metrics["validation"].get("roc_auc") if ranked else None,
    }
