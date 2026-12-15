"""Binance : crypto OHLCV. Fonctionne depuis une IP autorisée.

Depuis certains serveurs (Europe/US), Binance renvoie HTTP 451
(restricted location). Le connecteur le signale explicitement au lieu
de renvoyer des données inventées : l'appelant bascule sur Kraken/Coinbase.
"""
from __future__ import annotations

import pandas as pd
import requests

from .base import MarketDataProvider, ProviderError, ProviderInfo, normalize

BASE = "https://api.binance.com"


class BinanceProvider(MarketDataProvider):
    info = ProviderInfo(
        name="binance",
        markets=("crypto",),
        timeframes=("1m", "5m", "15m", "30m", "1h", "4h", "1d", "1w"),
        requires_key=False,
        note="Public pour les klines ; clé requise pour les ordres. HTTP 451 depuis les IP restreintes.",
    )

    def default_symbol(self) -> str:
        return "BTC"

    def fetch_ohlcv(self, symbol, timeframe="1h", limit=1000, start=None, end=None) -> pd.DataFrame:
        params = {"symbol": f"{symbol.upper()}USDT", "interval": timeframe, "limit": min(limit, 1000)}
        if start:
            params["startTime"] = int(start * 1000)
        if end:
            params["endTime"] = int(end * 1000)
        resp = requests.get(f"{BASE}/api/v3/klines", params=params, timeout=20)
        if resp.status_code == 451:
            raise ProviderError("binance: HTTP 451 (région bloquée) — utiliser Kraken/Coinbase")
        if resp.status_code != 200:
            raise ProviderError(f"binance {resp.status_code}: {resp.text[:120]}")
        rows = resp.json()
        if not rows:
            raise ProviderError(f"binance: pas de bougies pour {symbol}")
        df = pd.DataFrame(rows, columns=[
            "ts", "open", "high", "low", "close", "volume",
            "close_time", "quote_volume", "trades", "taker_base", "taker_quote", "ignore",
        ])
        df["ts"] = pd.to_datetime(df["ts"], unit="ms", utc=True)
        df = df.set_index("ts")
        return normalize(df, "binance", symbol)
