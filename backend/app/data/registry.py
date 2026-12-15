"""Routeur de données : choisit le fournisseur disponible pour un marché donné."""
from __future__ import annotations

import pandas as pd

from .base import MarketDataProvider, ProviderError
from .binance import BinanceProvider
from .coinbase import CoinbaseProvider
from .deriv import DerivProvider
from .kraken import KrakenProvider
from .stooq import StooqProvider
from .twelvedata import TwelveDataProvider
from .yahoo import YahooProvider

DEFAULT_CHAIN = {
    "crypto": ["binance", "kraken", "coinbase", "yahoo", "twelvedata"],
    "forex": ["yahoo", "twelvedata", "stooq"],
    "indices": ["yahoo", "twelvedata", "stooq"],
    "synthetics": ["deriv"],
}

PROVIDERS: dict[str, MarketDataProvider] = {
    "binance": BinanceProvider(),
    "kraken": KrakenProvider(),
    "coinbase": CoinbaseProvider(),
    "stooq": StooqProvider(),
    "twelvedata": TwelveDataProvider(),
    "yahoo": YahooProvider(),
    "deriv": DerivProvider(),
}


class DataRouter:
    """Essaie les fournisseurs dans l'ordre et journalise les échecs."""

    def __init__(self, chain: dict[str, list[str]] | None = None):
        self.chain = chain or DEFAULT_CHAIN

    def providers_for(self, market: str) -> list[str]:
        return self.chain.get(market, [])

    def fetch(self, market: str, symbol: str, timeframe: str, limit: int = 500) -> tuple[pd.DataFrame, str, list[str]]:
        errors: list[str] = []
        for name in self.providers_for(market):
            provider = PROVIDERS.get(name)
            if provider is None:
                continue
            try:
                df = provider.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)
                return df, name, errors
            except Exception as exc:  # noqa: BLE001 - on essaie le suivant
                errors.append(f"{name}: {exc}")
        raise ProviderError(
            f"Aucun fournisseur disponible pour {market}:{symbol} {timeframe}. "
            + " | ".join(errors)
        )

    def catalog(self) -> dict:
        return {
            name: {
                "markets": list(p.info.markets),
                "timeframes": list(p.info.timeframes),
                "requires_key": p.info.requires_key,
                "note": p.info.note,
            }
            for name, p in PROVIDERS.items()
        }
