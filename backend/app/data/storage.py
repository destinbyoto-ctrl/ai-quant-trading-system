"""Cache local des historiques + contrôle qualité (trous, doublons, timestamps)."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .base import find_gaps

CACHE_DIR = Path("data_cache")


def cache_path(provider: str, symbol: str, timeframe: str) -> Path:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    return CACHE_DIR / f"{provider}_{symbol}_{timeframe}.csv.gz"


def save(df: pd.DataFrame, provider: str, symbol: str, timeframe: str) -> Path:
    path = cache_path(provider, symbol, timeframe)
    df.to_csv(path, compression="gzip")
    return path


def load(provider: str, symbol: str, timeframe: str) -> pd.DataFrame | None:
    path = cache_path(provider, symbol, timeframe)
    if not path.exists():
        return None
    df = pd.read_csv(path, index_col=0, parse_dates=True)
    df.index = pd.to_datetime(df.index, utc=True)
    return df.sort_index()


def quality_report(df: pd.DataFrame, timeframe: str) -> dict:
    gaps = find_gaps(df.index, timeframe)
    return {
        "bars": int(len(df)),
        "start": df.index.min().isoformat() if len(df) else None,
        "end": df.index.max().isoformat() if len(df) else None,
        "duplicates": int(df.index.duplicated().sum()),
        "nan_rows": int(df.isna().any(axis=1).sum()),
        "gaps": len(gaps),
        "gap_examples": [(str(a), str(b)) for a, b in gaps[:5]],
    }
