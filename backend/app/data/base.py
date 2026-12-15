"""Contrat commun à tous les fournisseurs de données.

Aucun connecteur ne doit inventer de données : en cas d'échec, il lève
ProviderError et l'appelant décide (repli sur un autre fournisseur).
"""
from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass

import pandas as pd

OHLCV_COLUMNS = ["open", "high", "low", "close", "volume"]


class ProviderError(RuntimeError):
    """Erreur d'un fournisseur de données (réseau, quota, symbole inconnu)."""


@dataclass(frozen=True)
class ProviderInfo:
    name: str
    markets: tuple[str, ...]          # forex, indices, crypto, synthetics
    timeframes: tuple[str, ...]       # 1m, 5m, 1h, 1d ...
    requires_key: bool
    note: str = ""


class MarketDataProvider(ABC):
    info: ProviderInfo

    @abstractmethod
    def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str = "1h",
        limit: int = 500,
        start: int | None = None,
        end: int | None = None,
    ) -> pd.DataFrame:
        """Retourne un DataFrame indexé par timestamp UTC (colonnes OHLCV)."""

    def health(self) -> bool:
        try:
            df = self.fetch_ohlcv(self.default_symbol(), limit=5)
            return not df.empty
        except Exception:  # noqa: BLE001 - un health check ne doit jamais lever
            return False

    def default_symbol(self) -> str:
        raise NotImplementedError


def normalize(df: pd.DataFrame, provider: str, symbol: str) -> pd.DataFrame:
    """Normalise, trie, déduplique et détecte les trous de données."""
    if df.empty:
        raise ProviderError(f"{provider}: aucune donnée pour {symbol}")
    missing = [c for c in OHLCV_COLUMNS if c not in df.columns]
    if missing:
        raise ProviderError(f"{provider}: colonnes manquantes {missing}")
    df = df[OHLCV_COLUMNS].copy()
    for col in OHLCV_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["open", "high", "low", "close"])
    df = df[~df.index.duplicated(keep="last")].sort_index()
    df["volume"] = df["volume"].fillna(0.0)
    if df.empty:
        raise ProviderError(f"{provider}: données vides après nettoyage ({symbol})")
    return df


def retry(times: int = 3, delay: float = 1.0):
    """Petit décorateur de réessai pour les appels réseau."""
    def decorator(fn):
        def wrapper(*args, **kwargs):
            last = None
            for attempt in range(times):
                try:
                    return fn(*args, **kwargs)
                except Exception as exc:  # noqa: BLE001
                    last = exc
                    time.sleep(delay * (attempt + 1))
            raise ProviderError(str(last)) from last
        return wrapper
    return decorator


TIMEFRAME_SECONDS = {
    "1m": 60, "5m": 300, "15m": 900, "30m": 1800,
    "1h": 3600, "4h": 14400, "1d": 86400, "1w": 604800,
}


def timeframe_seconds(timeframe: str) -> int:
    if timeframe not in TIMEFRAME_SECONDS:
        raise ProviderError(f"timeframe non supporté: {timeframe}")
    return TIMEFRAME_SECONDS[timeframe]


def find_gaps(index: pd.DatetimeIndex, timeframe: str) -> list[tuple]:
    """Retourne les intervalles manquants dans une série régulière."""
    if len(index) < 2:
        return []
    step = pd.Timedelta(seconds=timeframe_seconds(timeframe))
    diffs = index.to_series().diff().dropna()
    gaps = []
    for ts, delta in diffs.items():
        if delta > step * 1.5:
            gaps.append((ts - delta + step, ts - step))
    return gaps
