"""Stooq : historiques quotidiens forex et indices (public, sans clé)."""
from __future__ import annotations

import io

import pandas as pd
import requests

from .base import MarketDataProvider, ProviderError, ProviderInfo, normalize

SYMBOLS = {
    "EURUSD": "eurusd", "GBPUSD": "gbpusd", "USDJPY": "usdjpy", "USDCHF": "usdchf",
    "AUDUSD": "audusd", "NZDUSD": "nzdusd", "USDCAD": "usdcad", "EURJPY": "eurjpy",
    "GBPJPY": "gbpjpy", "XAUUSD": "xauusd",
    "NAS100": "^ndx", "SPX500": "^spx", "US30": "^dji",
    "GER40": "^dax", "UK100": "^ftse", "FRA40": "^cac", "JPN225": "^nkx",
}


class StooqProvider(MarketDataProvider):
    info = ProviderInfo(
        name="stooq",
        markets=("forex", "indices"),
        timeframes=("1d", "1w"),
        requires_key=False,
        note="Quotidien uniquement. Gratuit, sans clé.",
    )

    def default_symbol(self) -> str:
        return "EURUSD"

    def fetch_ohlcv(self, symbol, timeframe="1d", limit=2000, start=None, end=None) -> pd.DataFrame:
        if timeframe not in ("1d", "1w"):
            raise ProviderError("stooq: seuls 1d et 1w sont disponibles")
        ticker = SYMBOLS.get(symbol.upper())
        if not ticker:
            raise ProviderError(f"stooq: symbole inconnu {symbol}")
        interval = "d" if timeframe == "1d" else "w"
        resp = requests.get(
            "https://stooq.com/q/d/l/", params={"s": ticker, "i": interval}, timeout=20
        )
        if resp.status_code != 200 or "Date" not in resp.text[:200]:
            raise ProviderError(f"stooq {resp.status_code}: réponse inattendue pour {symbol}")
        df = pd.read_csv(io.StringIO(resp.text))
        df.columns = [c.strip().lower() for c in df.columns]
        df["date"] = pd.to_datetime(df["date"], utc=True)
        df = df.set_index("date")
        if "volume" not in df.columns:
            df["volume"] = 0.0
        return normalize(df.tail(limit), "stooq", symbol)
