"""Yahoo Finance : forex, indices, crypto (public, sans clé).

Nécessite un User-Agent navigateur ; l'API applique un quota par IP.
"""
from __future__ import annotations

import pandas as pd
import requests

from .base import MarketDataProvider, ProviderError, ProviderInfo, normalize

SYMBOLS = {
    "EURUSD": "EURUSD=X", "GBPUSD": "GBPUSD=X", "USDJPY": "USDJPY=X", "USDCHF": "USDCHF=X",
    "AUDUSD": "AUDUSD=X", "NZDUSD": "NZDUSD=X", "USDCAD": "USDCAD=X", "EURJPY": "EURJPY=X",
    "GBPJPY": "GBPJPY=X", "XAUUSD": "GC=F",
    "NAS100": "^NDX", "SPX500": "^GSPC", "US30": "^DJI", "GER40": "^GDAXI",
    "UK100": "^FTSE", "FRA40": "^FCHI", "JPN225": "^N225",
    "BTC": "BTC-USD", "ETH": "ETH-USD", "SOL": "SOL-USD", "XRP": "XRP-USD",
    "ADA": "ADA-USD", "DOGE": "DOGE-USD", "LTC": "LTC-USD", "BNB": "BNB-USD",
}
INTERVALS = {"1m": "1m", "5m": "5m", "15m": "15m", "30m": "30m", "1h": "60m", "1d": "1d", "1w": "1wk"}
RANGES = {"1m": "7d", "5m": "1mo", "15m": "3mo", "30m": "6mo", "1h": "2y", "1d": "10y", "1w": "max"}


class YahooProvider(MarketDataProvider):
    info = ProviderInfo(
        name="yahoo",
        markets=("forex", "indices", "crypto"),
        timeframes=("1m", "5m", "15m", "30m", "1h", "1d", "1w"),
        requires_key=False,
        note="Public, sans clé. Quota par IP ; User-Agent navigateur requis.",
    )
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/125.0 Safari/537.36"
        )
    }

    def default_symbol(self) -> str:
        return "EURUSD"

    def fetch_ohlcv(self, symbol, timeframe="1d", limit=2000, start=None, end=None) -> pd.DataFrame:
        ticker = SYMBOLS.get(symbol.upper(), symbol)
        interval = INTERVALS.get(timeframe)
        if interval is None:
            raise ProviderError(f"yahoo: intervalle non supporté {timeframe}")
        params = {
            "range": RANGES[timeframe],
            "interval": interval,
            "includePrePost": "false",
            "events": "div,splits",
        }
        resp = requests.get(
            f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}",
            params=params, headers=self.headers, timeout=25,
        )
        if resp.status_code == 429:
            raise ProviderError("yahoo: quota dépassé (HTTP 429)")
        if resp.status_code != 200:
            raise ProviderError(f"yahoo {resp.status_code}: {resp.text[:120]}")
        payload = resp.json().get("chart", {})
        if payload.get("error"):
            raise ProviderError(f"yahoo: {payload['error']}")
        result = (payload.get("result") or [None])[0]
        if not result:
            raise ProviderError(f"yahoo: aucune donnée pour {ticker}")
        timestamps = result.get("timestamp") or []
        quote = (result.get("indicators", {}).get("quote") or [{}])[0]
        df = pd.DataFrame({
            "open": quote.get("open", []),
            "high": quote.get("high", []),
            "low": quote.get("low", []),
            "close": quote.get("close", []),
            "volume": quote.get("volume", []),
        }, index=pd.to_datetime(timestamps, unit="s", utc=True))
        df = df.dropna(subset=["open", "high", "low", "close"])
        return normalize(df.tail(limit), "yahoo", ticker)
