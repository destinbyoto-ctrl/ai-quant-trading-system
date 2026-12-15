"""Deriv : indices synthétiques via WebSocket (ticks_history).

Contrainte réelle : Deriv bloque les connexions WebSocket depuis certaines
IP de datacenter (Cloudflare). Le connecteur échoue alors proprement avec
ProviderError ; il doit être exécuté depuis une IP autorisée.
"""
from __future__ import annotations

import asyncio
import json

import pandas as pd

from .base import MarketDataProvider, ProviderError, ProviderInfo, normalize
from ..config import get_settings

GRANULARITY = {"1m": 60, "5m": 300, "15m": 900, "30m": 1800, "1h": 3600, "4h": 14400, "1d": 86400}
SYMBOLS = {
    "VOL10": "R_10", "VOL25": "R_25", "VOL50": "R_50", "VOL75": "R_75", "VOL100": "R_100",
    "VOL10_1S": "1HZ10V", "VOL25_1S": "1HZ25V", "VOL50_1S": "1HZ50V",
    "VOL75_1S": "1HZ75V", "VOL100_1S": "1HZ100V",
}


class DerivProvider(MarketDataProvider):
    info = ProviderInfo(
        name="deriv",
        markets=("synthetics",),
        timeframes=("1m", "5m", "15m", "30m", "1h", "4h", "1d"),
        requires_key=False,
        note="WebSocket public (app_id 1089). Bloqué depuis certaines IP de datacenter.",
    )

    def default_symbol(self) -> str:
        return "VOL75"

    def fetch_ohlcv(self, symbol, timeframe="1m", limit=500, start=None, end=None) -> pd.DataFrame:
        deriv_symbol = SYMBOLS.get(symbol.upper(), symbol.upper())
        gran = GRANULARITY.get(timeframe)
        if gran is None:
            raise ProviderError(f"deriv: granularité non supportée {timeframe}")
        app_id = get_settings().deriv_app_id or "1089"
        try:
            rows = asyncio.run(self._fetch(deriv_symbol, gran, limit, app_id))
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(
                f"deriv: connexion WebSocket impossible ({type(exc).__name__}: {exc}). "
                "Deriv bloque souvent les IP de datacenter."
            ) from exc
        df = pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close"])
        df["volume"] = 0.0
        df["ts"] = pd.to_datetime(df["ts"], unit="s", utc=True)
        df = df.set_index("ts")
        return normalize(df, "deriv", deriv_symbol)

    async def _fetch(self, symbol: str, granularity: int, limit: int, app_id: str):
        import websockets  # import local : optionnel si le fournisseur n'est pas utilisé

        url = f"wss://ws.derivws.com/websockets/v3?app_id={app_id}"
        request = {
            "ticks_history": symbol,
            "style": "candles",
            "granularity": granularity,
            "count": min(limit, 5000),
            "end": "latest",
            "subscribe": 0,
        }
        async with websockets.connect(url, open_timeout=15) as ws:
            await ws.send(json.dumps(request))
            raw = await asyncio.wait_for(ws.recv(), timeout=20)
            payload = json.loads(raw)
            if "error" in payload:
                raise ProviderError(payload["error"].get("message", "erreur Deriv"))
            candles = payload.get("candles") or []
            return [
                (int(c["epoch"]), float(c["open"]), float(c["high"]), float(c["low"]), float(c["close"]))
                for c in candles
            ]
