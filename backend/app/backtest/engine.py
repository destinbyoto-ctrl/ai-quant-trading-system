"""Moteur de backtest événementiel, conservateur sur les coûts.

Hypothèses explicites :
- le signal calculé sur la bougie t est exécuté à l'ouverture de t+1 ;
- si le stop et le take profit sont tous deux touchés dans la même bougie,
  on suppose que le stop est touché en premier (hypothèse pessimiste) ;
- chaque exécution paie spread + commission + slippage.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from ..features import engine as f
from ..strategies.base import Strategy
from .metrics import compute_metrics, monte_carlo


@dataclass
class BacktestConfig:
    initial_capital: float = 10_000.0
    risk_per_trade_pct: float = 0.75
    sl_atr_mult: float = 2.0
    tp_atr_mult: float = 3.0
    trailing_atr_mult: float = 0.0
    spread_bps: float = 1.0
    commission_bps: float = 5.0
    slippage_bps: float = 2.0
    allow_short: bool = True
    max_leverage: float = 1.0
    timeframe: str = "1h"


@dataclass
class BacktestResult:
    metrics: dict
    trades: list[dict] = field(default_factory=list)
    equity: pd.Series = field(default_factory=lambda: pd.Series(dtype=float))
    signals: pd.Series = field(default_factory=lambda: pd.Series(dtype=int))
    diagnostics: dict = field(default_factory=dict)


def _cost_rate(bps: float) -> float:
    return bps / 10_000.0


def run_backtest(df: pd.DataFrame, strategy: Strategy, config: BacktestConfig | None = None) -> BacktestResult:
    cfg = config or BacktestConfig()
    if len(df) < 60:
        raise ValueError("historique trop court pour un backtest fiable (< 60 bougies)")

    signals = strategy.generate_signals(df).fillna(0).astype(int)
    atr = f.atr(df, 14)

    total_cost = _cost_rate(cfg.spread_bps + cfg.commission_bps + cfg.slippage_bps)
    equity = cfg.initial_capital
    equity_curve: list[float] = []
    trades: list[dict] = []

    position = 0
    entry_price = 0.0
    entry_idx = 0
    qty = 0.0
    stop = 0.0
    target = 0.0
    entry_fee = 0.0
    bars_exposed = 0

    index = df.index
    opens = df["open"].to_numpy(dtype=float)
    highs = df["high"].to_numpy(dtype=float)
    lows = df["low"].to_numpy(dtype=float)
    closes = df["close"].to_numpy(dtype=float)
    atr_values = atr.to_numpy(dtype=float)
    sig_values = signals.to_numpy(dtype=int)

    for i in range(len(df) - 1):
        # 1) Gestion d'une position ouverte sur la bougie i (haut/bas).
        if position != 0:
            bars_exposed += 1
            hit_stop = False
            hit_target = False
            if position == 1:
                hit_stop = lows[i] <= stop
                hit_target = highs[i] >= target
            else:
                hit_stop = highs[i] >= stop
                hit_target = lows[i] <= target

            if hit_stop:  # hypothèse pessimiste : stop prioritaire
                exit_price = stop * (1 - total_cost) if position == 1 else stop * (1 + total_cost)
                pnl = (exit_price - entry_price) * qty * position - entry_fee
                equity += pnl
                trades.append({
                    "entry_time": str(index[entry_idx]), "exit_time": str(index[i]),
                    "side": "long" if position == 1 else "short",
                    "entry_price": round(entry_price, 6), "exit_price": round(exit_price, 6),
                    "qty": round(qty, 8), "pnl": round(pnl, 2),
                    "bars": i - entry_idx, "exposed": 1, "exit_reason": "stop",
                })
                position, qty, entry_fee = 0, 0.0, 0.0
            elif hit_target:
                exit_price = target * (1 - total_cost) if position == 1 else target * (1 + total_cost)
                pnl = (exit_price - entry_price) * qty * position - entry_fee
                equity += pnl
                trades.append({
                    "entry_time": str(index[entry_idx]), "exit_time": str(index[i]),
                    "side": "long" if position == 1 else "short",
                    "entry_price": round(entry_price, 6), "exit_price": round(exit_price, 6),
                    "qty": round(qty, 8), "pnl": round(pnl, 2),
                    "bars": i - entry_idx, "exposed": 1, "exit_reason": "take_profit",
                })
                position, qty, entry_fee = 0, 0.0, 0.0
            elif cfg.trailing_atr_mult > 0 and not np.isnan(atr_values[i]):
                trail = cfg.trailing_atr_mult * atr_values[i]
                if position == 1:
                    stop = max(stop, highs[i] - trail)
                else:
                    stop = min(stop, lows[i] + trail)

        # 2) Signal de la bougie i exécuté à l'ouverture de i+1.
        desired = sig_values[i]
        if not cfg.allow_short and desired == -1:
            desired = 0

        if position != 0 and desired != position:
            exit_price = opens[i + 1]
            exit_price = exit_price * (1 - total_cost) if position == 1 else exit_price * (1 + total_cost)
            pnl = (exit_price - entry_price) * qty * position - entry_fee
            equity += pnl
            trades.append({
                "entry_time": str(index[entry_idx]), "exit_time": str(index[i + 1]),
                "side": "long" if position == 1 else "short",
                "entry_price": round(entry_price, 6), "exit_price": round(exit_price, 6),
                "qty": round(qty, 8), "pnl": round(pnl, 2),
                "bars": i + 1 - entry_idx, "exposed": 1, "exit_reason": "signal",
            })
            position, qty, entry_fee = 0, 0.0, 0.0

        if position == 0 and desired != 0 and not np.isnan(atr_values[i]) and atr_values[i] > 0:
            stop_distance = cfg.sl_atr_mult * atr_values[i]
            risk_amount = equity * cfg.risk_per_trade_pct / 100.0
            size = risk_amount / stop_distance
            notional = size * opens[i + 1]
            if cfg.max_leverage > 0:
                notional = min(notional, equity * cfg.max_leverage)
                size = notional / opens[i + 1]
            if size <= 0:
                equity_curve.append(equity)
                continue
            fill = opens[i + 1] * (1 + total_cost) if desired == 1 else opens[i + 1] * (1 - total_cost)
            position = desired
            entry_price = fill
            entry_idx = i + 1
            qty = size
            entry_fee = fill * size * total_cost
            stop = fill - stop_distance if position == 1 else fill + stop_distance
            target = fill + cfg.tp_atr_mult * atr_values[i] if position == 1 else fill - cfg.tp_atr_mult * atr_values[i]

        # 3) Valorisation au close.
        mark = equity
        if position != 0:
            mark += (closes[i] - entry_price) * qty * position
        equity_curve.append(mark)

    equity_series = pd.Series(equity_curve, index=index[: len(equity_curve)], name="equity")
    metrics = compute_metrics(trades, equity_series, cfg.timeframe, cfg.initial_capital)
    metrics["monte_carlo"] = monte_carlo(trades, cfg.initial_capital)
    diagnostics = {
        "bars": len(df),
        "signal_changes": int((signals.diff().fillna(0) != 0).sum()),
        "timeframe": cfg.timeframe,
        "costs_bps_total": cfg.spread_bps + cfg.commission_bps + cfg.slippage_bps,
        "strategy": strategy.meta.key,
        "params": strategy.params,
    }
    return BacktestResult(metrics=metrics, trades=trades, equity=equity_series, signals=signals, diagnostics=diagnostics)
