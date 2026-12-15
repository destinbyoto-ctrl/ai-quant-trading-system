"""Construction du jeu de données supervisé, sans fuite temporelle."""
from __future__ import annotations

import pandas as pd

from ..features.engine import FEATURE_COLUMNS, build_features


def make_dataset(df: pd.DataFrame, horizon: int = 3, threshold: float = 0.0) -> tuple[pd.DataFrame, pd.Series]:
    """X = features à t, y = 1 si le rendement futur (t -> t+horizon) > threshold.

    Le label utilise le futur, mais il est construit par décalage : aucune
    feature de X ne contient d'information postérieure à t.
    """
    feats = build_features(df)
    future_return = feats["close"].shift(-horizon) / feats["close"] - 1.0
    label = (future_return > threshold).astype(int)
    data = feats[FEATURE_COLUMNS].copy()
    mask = data.notna().all(axis=1) & future_return.notna()
    return data[mask], label[mask]


def time_series_split(n: int, train_ratio: float = 0.7, val_ratio: float = 0.15) -> tuple[slice, slice, slice]:
    train_end = int(n * train_ratio)
    val_end = int(n * (train_ratio + val_ratio))
    return slice(0, train_end), slice(train_end, val_end), slice(val_end, n)
