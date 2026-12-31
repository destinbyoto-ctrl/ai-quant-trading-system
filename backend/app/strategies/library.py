"""Bibliothèque de stratégies à règles explicites et testables."""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..features import engine as f
from .base import Strategy, StrategyMeta


class EMACross(Strategy):
    meta = StrategyMeta(
        key="ema_cross",
        name="EMA Cross 9/21",
        family="trend",
        description="Long quand EMA rapide > EMA lente et prix au-dessus, short sinon.",
        default_params={"fast": 9, "slow": 21},
        param_grid={"fast": [5, 9, 12], "slow": [21, 34, 50]},
    )

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        fast = f.ema(df["close"], int(self.params["fast"]))
        slow = f.ema(df["close"], int(self.params["slow"]))
        sig = pd.Series(0, index=df.index, dtype=int)
        sig[(fast > slow) & (df["close"] > fast)] = 1
        sig[(fast < slow) & (df["close"] < fast)] = -1
        sig[fast.isna() | slow.isna()] = 0
        return sig


class RSIReversal(Strategy):
    meta = StrategyMeta(
        key="rsi_reversal",
        name="RSI Reversal",
        family="mean_reversion",
        description="Achète sous 30, vend au-dessus de 70, sort au retour vers 50.",
        default_params={"period": 14, "low": 30, "high": 70, "exit_mid": 50},
        param_grid={"period": [7, 14, 21], "low": [25, 30, 35], "high": [65, 70, 75]},
    )

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        rsi = f.rsi(df["close"], int(self.params["period"]))
        low, high, mid = float(self.params["low"]), float(self.params["high"]), float(self.params["exit_mid"])
        sig = pd.Series(0, index=df.index, dtype=int)
        pos = 0
        values = []
        for value in rsi:
            if pos == 0 and value < low:
                pos = 1
            elif pos == 0 and value > high:
                pos = -1
            elif pos == 1 and value >= mid:
                pos = 0
            elif pos == -1 and value <= mid:
                pos = 0
            values.append(pos)
        sig[:] = values
        return sig


class MACDMomentum(Strategy):
    meta = StrategyMeta(
        key="macd_momentum",
        name="MACD Momentum",
        family="trend",
        description="Long quand l'histogramme MACD croise au-dessus de zéro, short en dessous.",
        default_params={"fast": 12, "slow": 26, "signal": 9},
        param_grid={"fast": [8, 12], "slow": [21, 26, 34], "signal": [9, 12]},
    )

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        _, _, hist = f.macd(df["close"], int(self.params["fast"]), int(self.params["slow"]), int(self.params["signal"]))
        sig = pd.Series(0, index=df.index, dtype=int)
        sig[hist > 0] = 1
        sig[hist < 0] = -1
        sig[hist.isna()] = 0
        return sig


class BollingerReversion(Strategy):
    meta = StrategyMeta(
        key="bollinger_reversion",
        name="Bollinger Reversion",
        family="mean_reversion",
        description="Achète sous la bande basse, vend au-dessus de la bande haute, sort à la moyenne.",
        default_params={"window": 20, "num_std": 2.0},
        param_grid={"window": [15, 20, 30], "num_std": [1.5, 2.0, 2.5]},
    )

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        low, mid, up = f.bollinger(df["close"], int(self.params["window"]), float(self.params["num_std"]))
        sig = pd.Series(0, index=df.index, dtype=int)
        pos, values = 0, []
        for price, lo, mi, hi in zip(df["close"], low, mid, up):
            if pd.isna(lo):
                values.append(0)
                continue
            if pos == 0 and price < lo:
                pos = 1
            elif pos == 0 and price > hi:
                pos = -1
            elif pos == 1 and price >= mi:
                pos = 0
            elif pos == -1 and price <= mi:
                pos = 0
            values.append(pos)
        sig[:] = values
        return sig


class DonchianBreakout(Strategy):
    meta = StrategyMeta(
        key="donchian_breakout",
        name="Donchian Breakout",
        family="breakout",
        description="Long à la cassure du plus haut de N bougies, short à la cassure du plus bas.",
        default_params={"window": 20, "exit_window": 10},
        param_grid={"window": [10, 20, 40, 55], "exit_window": [5, 10, 20]},
    )

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        window = int(self.params["window"])
        exit_window = int(self.params["exit_window"])
        upper = df["high"].rolling(window, min_periods=window).max().shift(1)
        lower = df["low"].rolling(window, min_periods=window).min().shift(1)
        exit_high = df["high"].rolling(exit_window, min_periods=exit_window).max().shift(1)
        exit_low = df["low"].rolling(exit_window, min_periods=exit_window).min().shift(1)
        sig, pos, values = 0, 0, []
        for price, up, lo, eh, el in zip(df["close"], upper, lower, exit_high, exit_low):
            if pd.isna(up):
                values.append(0)
                continue
            if pos == 0 and price > up:
                pos = 1
            elif pos == 0 and price < lo:
                pos = -1
            elif pos == 1 and price < el:
                pos = 0
            elif pos == -1 and price > eh:
                pos = 0
            values.append(pos)
        sig = pd.Series(values, index=df.index, dtype=int)
        return sig


class ATRBreakout(Strategy):
    meta = StrategyMeta(
        key="atr_breakout",
        name="ATR Breakout",
        family="breakout",
        description="Cassure de la veille élargie de k×ATR, sortie sur retour à l'EMA rapide.",
        default_params={"atr_period": 14, "mult": 0.5, "ema_exit": 9},
        param_grid={"atr_period": [10, 14, 20], "mult": [0.25, 0.5, 0.75]},
    )

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        atr = f.atr(df, int(self.params["atr_period"]))
        mult = float(self.params["mult"])
        prev_high = df["high"].shift(1)
        prev_low = df["low"].shift(1)
        ema_exit = f.ema(df["close"], int(self.params["ema_exit"]))
        sig, pos, values = 0, 0, []
        for price, hi, lo, a, em in zip(df["close"], prev_high, prev_low, atr, ema_exit):
            if pd.isna(a) or pd.isna(hi) or pd.isna(em):
                values.append(0)
                continue
            if pos == 0 and price > hi + mult * a:
                pos = 1
            elif pos == 0 and price < lo - mult * a:
                pos = -1
            elif pos == 1 and price < em:
                pos = 0
            elif pos == -1 and price > em:
                pos = 0
            values.append(pos)
        return pd.Series(values, index=df.index, dtype=int)


class MeanReversionZ(Strategy):
    meta = StrategyMeta(
        key="mean_reversion_z",
        name="Mean Reversion Z-Score",
        family="mean_reversion",
        description="Achète un z-score très négatif, vend un z-score très positif, sort à z≈0.",
        default_params={"window": 20, "entry": 2.0, "exit": 0.3},
        param_grid={"window": [15, 20, 30], "entry": [1.5, 2.0, 2.5]},
    )

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        z = f.zscore(df["close"], int(self.params["window"]))
        entry, exit_z = float(self.params["entry"]), float(self.params["exit"])
        pos, values = 0, []
        for value in z:
            if pd.isna(value):
                values.append(0)
                continue
            if pos == 0 and value <= -entry:
                pos = 1
            elif pos == 0 and value >= entry:
                pos = -1
            elif abs(value) <= exit_z:
                pos = 0
            values.append(pos)
        return pd.Series(values, index=df.index, dtype=int)


class VWAPReversion(Strategy):
    meta = StrategyMeta(
        key="vwap_reversion",
        name="VWAP Reversion",
        family="intraday",
        description="Achète les écarts sous le VWAP glissant, vend les écarts au-dessus, sort au VWAP.",
        default_params={"window": 30, "threshold_pct": 0.4},
        param_grid={"window": [20, 30, 60], "threshold_pct": [0.2, 0.4, 0.6]},
    )

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        vw = f.vwap(df, int(self.params["window"]))
        thr = float(self.params["threshold_pct"]) / 100.0
        pos, values = 0, []
        for price, v in zip(df["close"], vw):
            if pd.isna(v):
                values.append(0)
                continue
            dev = (price - v) / v
            if pos == 0 and dev <= -thr:
                pos = 1
            elif pos == 0 and dev >= thr:
                pos = -1
            elif pos == 1 and dev >= 0:
                pos = 0
            elif pos == -1 and dev <= 0:
                pos = 0
            values.append(pos)
        return pd.Series(values, index=df.index, dtype=int)


class TrendBreakout(Strategy):
    """Méthode reprise du pack trader-skill : cassure confirmée par la clôture.

    Long : la clôture dépasse le plus haut des N bougies précédentes, le prix
    est au-dessus de l'EMA lente, et le volume (si disponible) est au-dessus
    de sa moyenne. Short : symétrique. Sortie : clôture de l'autre côté de
    l'EMA rapide.
    """
    meta = StrategyMeta(
        key="trend_breakout",
        name="Trend Breakout (clôture confirmée)",
        family="breakout",
        description="Cassure du canal de N bougies confirmée en clôture, filtre EMA lente, sortie sur EMA rapide.",
        default_params={"lookback": 20, "ema_fast": 9, "ema_slow": 50, "vol_mult": 0.0},
        param_grid={"lookback": [10, 20, 40], "ema_slow": [50, 100]},
    )

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        lb = int(self.params["lookback"])
        ema_fast = f.ema(df["close"], int(self.params["ema_fast"]))
        ema_slow = f.ema(df["close"], int(self.params["ema_slow"]))
        upper = df["high"].rolling(lb, min_periods=lb).max().shift(1)
        lower = df["low"].rolling(lb, min_periods=lb).min().shift(1)
        vol_mult = float(self.params.get("vol_mult", 0.0))
        vol_ok = pd.Series(True, index=df.index)
        if vol_mult > 0 and df["volume"].sum() > 0:
            vol_ma = df["volume"].rolling(lb, min_periods=lb).mean()
            vol_ok = df["volume"] >= vol_ma * vol_mult
        pos, values = 0, []
        for price, up, lo, ef, es, vok in zip(df["close"], upper, lower, ema_fast, ema_slow, vol_ok):
            if pd.isna(up) or pd.isna(es):
                values.append(0)
                continue
            if pos == 0 and price > up and price > es and vok:
                pos = 1
            elif pos == 0 and price < lo and price < es and vok:
                pos = -1
            elif pos == 1 and price < ef:
                pos = 0
            elif pos == -1 and price > ef:
                pos = 0
            values.append(pos)
        return pd.Series(values, index=df.index, dtype=int)


STRATEGY_CLASSES = [
    EMACross, RSIReversal, MACDMomentum, BollingerReversion,
    DonchianBreakout, ATRBreakout, MeanReversionZ, VWAPReversion, TrendBreakout,
]

REGISTRY = {cls.meta.key: cls for cls in STRATEGY_CLASSES}


def get_strategy(key: str, **params) -> Strategy:
    if key not in REGISTRY:
        raise KeyError(f"stratégie inconnue: {key}")
    return REGISTRY[key](**params)


def catalog() -> list[dict]:
    return [cls(**{}).describe() for cls in STRATEGY_CLASSES]
