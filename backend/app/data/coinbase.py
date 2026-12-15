"""Coinbase Exchange : crypto OHLCV (public, sans clé)."""
from __future__ import annotations

import pandas as pd
import requests

from .base import MarketDataProvider, ProviderError, ProviderInfo, normalize, timeframe_seconds

PAIRS = {
    "BTC": "BTC-USD", "ETH": "ETH-USD", "SOL": "SOL-USD", "XRP": "XRP-USD",
    "ADA": "ADA-USD", "DOGE": "DOGE-USD", "LTC": "LTC-USD", "BNB": "BNB-USD",
}


class CoinbaseProvider(MarketDataProvider):
    info = ProviderInfo(
        name="coinbase",
        markets=("crypto",),
        timeframes=("1m", "5m", "15m", "1h", "6h", "1d"),
        requires_key=False,
        note="Public, sans clé. 300 bougies max par requête.",
    )
    base = "https://api.exchange.coinbase.com"

    def default_symbol(self) -> str:
        return "BTC"

    def fetch_ohlcv(self, symbol, timeframe="1h", limit=300, start=None, end=None) -> pd.DataFrame:
        pair = PAIRS.get(symbol.upper(), symbol.upper())
        gran = timeframe_seconds(timeframe)
        if gran not in (60, 300, 900, 3600, 21600, 86400):
            raise ProviderError(f"coinbase: granularité non supportée {timeframe}")
        params = {"granularity": gran}
        if start:
            params["start"] = pd.Timestamp(start, unit="s", tz="UTC").isoformat()
        if end:
            params["end"] = pd.Timestamp(end, unit="s", tz="UTC").isoformat()
        resp = requests.get(f"{self.base}/products/{pair}/candles", params=params, timeout=20)
        if resp.status_code != 200:
            raise ProviderError(f"coinbase {resp.status_code}: {resp.text[:120]}")
        rows = resp.json()
        if not rows:
            raise ProviderError(f"coinbase: pas de bougies pour {pair}")
        df = pd.DataFrame(rows, columns=["ts", "low", "high", "open", "close", "volume"])
        df["ts"] = pd.to_datetime(df["ts"], unit="s", utc=True)
        df = df.set_index("ts").sort_index()
        return normalize(df.tail(limit), "coinbase", pair)
