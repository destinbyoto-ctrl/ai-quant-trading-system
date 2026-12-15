"""Feature engineering vectorisé, sans look-ahead.

Chaque fonction n'utilise que les bougies présentes ou passées. Les colonnes
produites à la bougie t ne contiennent aucune information de t+1.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def sma(series: pd.Series, window: int) -> pd.Series:
    return series.rolling(window, min_periods=window).mean()


def ema(series: pd.Series, span: int) -> pd.Series:
    return series.ewm(span=span, adjust=False, min_periods=span).mean()


def rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    out = 100 - (100 / (1 + rs))
    return out.fillna(50.0)


def macd(series: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9):
    line = ema(series, fast) - ema(series, slow)
    sig = line.ewm(span=signal, adjust=False, min_periods=signal).mean()
    return line, sig, line - sig


def true_range(df: pd.DataFrame) -> pd.Series:
    prev_close = df["close"].shift(1)
    ranges = pd.concat([
        df["high"] - df["low"],
        (df["high"] - prev_close).abs(),
        (df["low"] - prev_close).abs(),
    ], axis=1)
    return ranges.max(axis=1)


def atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    return true_range(df).ewm(alpha=1 / period, adjust=False, min_periods=period).mean()


def bollinger(series: pd.Series, window: int = 20, num_std: float = 2.0):
    mid = sma(series, window)
    std = series.rolling(window, min_periods=window).std(ddof=0)
    return mid - num_std * std, mid, mid + num_std * std


def donchian(df: pd.DataFrame, window: int = 20):
    upper = df["high"].rolling(window, min_periods=window).max()
    lower = df["low"].rolling(window, min_periods=window).min()
    return lower, upper


def roc(series: pd.Series, period: int = 10) -> pd.Series:
    return series.pct_change(period)


def zscore(series: pd.Series, window: int = 20) -> pd.Series:
    mean = series.rolling(window, min_periods=window).mean()
    std = series.rolling(window, min_periods=window).std(ddof=0)
    return (series - mean) / std.replace(0.0, np.nan)


def volume_zscore(volume: pd.Series, window: int = 20) -> pd.Series:
    """Z-score du volume ; 0 quand le volume est absent (forex hors séance)."""
    base = volume.replace(0, np.nan)
    z = zscore(base, window)
    return z.fillna(0.0)


def vwap(df: pd.DataFrame, window: int | None = None) -> pd.Series:
    """VWAP cumulé (par session de données) ou glissant sur `window` bougies."""
    typical = (df["high"] + df["low"] + df["close"]) / 3
    vol = df["volume"].replace(0, np.nan)
    if window is None:
        pv = (typical * vol).cumsum()
        vv = vol.cumsum()
        return (pv / vv).fillna(typical)
    pv = (typical * vol).rolling(window, min_periods=window).sum()
    vv = vol.rolling(window, min_periods=window).sum()
    return (pv / vv).fillna(typical)


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    """Table de features complète pour les modèles ML (aucune fuite temporelle)."""
    out = df.copy()
    close = out["close"]
    out["ret_1"] = close.pct_change(1)
    out["ret_3"] = close.pct_change(3)
    out["ret_12"] = close.pct_change(12)
    out["ema_9"] = ema(close, 9)
    out["ema_21"] = ema(close, 21)
    out["ema_50"] = ema(close, 50)
    out["ema_ratio"] = out["ema_9"] / out["ema_21"] - 1
    out["rsi_14"] = rsi(close, 14)
    macd_line, macd_sig, macd_hist = macd(close)
    out["macd_hist"] = macd_hist
    out["atr_14"] = atr(out, 14)
    out["atr_pct"] = out["atr_14"] / close
    low_b, mid_b, up_b = bollinger(close)
    out["bb_width"] = (up_b - low_b) / mid_b
    out["bb_pos"] = (close - low_b) / (up_b - low_b).replace(0, np.nan)
    out["zscore_20"] = zscore(close, 20)
    out["vol_z"] = volume_zscore(out["volume"], 20)
    out["roc_10"] = roc(close, 10)
    out["hour"] = out.index.hour
    out["dow"] = out.index.dayofweek
    return out


FEATURE_COLUMNS = [
    "ret_1", "ret_3", "ret_12", "ema_ratio", "rsi_14", "macd_hist",
    "atr_pct", "bb_width", "bb_pos", "zscore_20", "vol_z", "roc_10",
]
