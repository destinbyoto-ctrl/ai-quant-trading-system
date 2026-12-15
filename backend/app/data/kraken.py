"""Kraken : crypto OHLCV (public, sans clé)."""
from __future__ import annotations

import pandas as pd
import requests

from .base import MarketDataProvider, ProviderError, ProviderInfo, normalize

PAIRS = {
    "BTC": "XBTUSD", "ETH": "ETHUSD", "SOL": "SOLUSD", "XRP": "XRPUSD",
    "ADA": "ADAUSD", "DOGE": "XDGUSD", "LTC": "LTCUSD", "BNB": "BNBUSD",
}
INTERVALS = {"1m": 1, "5m": 5, "15m": 15, "30m": 30, "1h": 60, "4h": 240, "1d": 1440, "1w": 10080}


class KrakenProvider(MarketDataProvider):
    info = ProviderInfo(
        name="kraken",
        markets=("crypto",),
        timeframes=("1m", "5m", "15m", "30m", "1h", "4h", "1d", "1w"),
        requires_key=False,
        note="Public, sans clé. Repli fiable quand Binance est bloqué.",
    )
    base = "https://api.kraken.com/0/public"

    def default_symbol(self) -> str:
        return "BTC"

    def fetch_ohlcv(self, symbol, timeframe="1h", limit=500, start=None, end=None) -> pd.DataFrame:
        pair = PAIRS.get(symbol.upper(), symbol.upper())
        interval = INTERVALS.get(timeframe)
        if interval is None:
            raise ProviderError(f"kraken: intervalle non supporté {timeframe}")
        params = {"pair": pair, "interval": interval}
        if start:
            params["since"] = int(start)
        resp = requests.get(f"{self.base}/OHLC", params=params, timeout=20)
        if resp.status_code != 200:
            raise ProviderError(f"kraken {resp.status_code}: {resp.text[:120]}")
        payload = resp.json()
        if payload.get("error"):
            raise ProviderError(f"kraken: {payload['error']}")
        result = {k: v for k, v in payload["result"].items() if k != "last"}
        if not result:
            raise ProviderError(f"kraken: pas de données pour {pair}")
        rows = next(iter(result.values()))
        df = pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close", "vwap", "volume", "count"])
        df["ts"] = pd.to_datetime(df["ts"], unit="s", utc=True)
        df = df.set_index("ts").sort_index()
        return normalize(df.tail(limit), "kraken", pair)
