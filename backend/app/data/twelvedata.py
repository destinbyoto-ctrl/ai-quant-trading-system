"""Twelve Data : forex, indices, crypto (clé API requise, palier gratuit limité)."""
from __future__ import annotations

import pandas as pd
import requests

from .base import MarketDataProvider, ProviderError, ProviderInfo, normalize
from ..config import get_settings

PAIRS = {
    "EURUSD": "EUR/USD", "GBPUSD": "GBP/USD", "USDJPY": "USD/JPY", "USDCHF": "USD/CHF",
    "AUDUSD": "AUD/USD", "NZDUSD": "NZD/USD", "USDCAD": "USD/CAD", "EURJPY": "EUR/JPY",
    "GBPJPY": "GBP/JPY", "XAUUSD": "XAU/USD",
    "NAS100": "NDX", "SPX500": "SPX", "US30": "DJI", "GER40": "DAX", "UK100": "FTSE",
    "FRA40": "CAC", "JPN225": "N225",
    "BTC": "BTC/USD", "ETH": "ETH/USD", "SOL": "SOL/USD",
}


class TwelveDataProvider(MarketDataProvider):
    info = ProviderInfo(
        name="twelvedata",
        markets=("forex", "indices", "crypto"),
        timeframes=("1m", "5m", "15m", "30m", "1h", "4h", "1d", "1w"),
        requires_key=True,
        note="Clé gratuite limitée (8 requêtes/min, 800/jour).",
    )

    def default_symbol(self) -> str:
        return "EURUSD"

    def fetch_ohlcv(self, symbol, timeframe="1h", limit=500, start=None, end=None) -> pd.DataFrame:
        key = get_settings().twelvedata_api_key
        if not key:
            raise ProviderError("twelvedata: clé API absente (TWELVEDATA_API_KEY)")
        params = {
            "symbol": PAIRS.get(symbol.upper(), symbol),
            "interval": timeframe,
            "outputsize": min(limit, 5000),
            "apikey": key,
        }
        resp = requests.get("https://api.twelvedata.com/time_series", params=params, timeout=25)
        payload = resp.json()
        if payload.get("status") == "error":
            raise ProviderError(f"twelvedata: {payload.get('message')}")
        values = payload.get("values") or []
        if not values:
            raise ProviderError(f"twelvedata: aucune valeur pour {symbol}")
        df = pd.DataFrame(values)
        df["datetime"] = pd.to_datetime(df["datetime"], utc=True)
        df = df.set_index("datetime")
        for col in ("open", "high", "low", "close", "volume"):
            if col not in df.columns:
                df[col] = 0.0
        return normalize(df.sort_index(), "twelvedata", symbol)
