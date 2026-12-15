"""Métriques de performance calculées à partir des trades et de la courbe de capital."""
from __future__ import annotations

import numpy as np
import pandas as pd

BARS_PER_YEAR = {
    "1m": 525600, "5m": 105120, "15m": 35040, "30m": 17520,
    "1h": 8760, "4h": 2190, "1d": 252, "1w": 52,
}


def max_drawdown(equity: pd.Series) -> tuple[float, float]:
    if equity.empty:
        return 0.0, 0.0
    peak = equity.cummax()
    dd = (equity / peak - 1.0).min()
    abs_dd = float((peak - equity).max())
    return float(dd), abs_dd


def sharpe(returns: pd.Series, timeframe: str = "1h", risk_free: float = 0.0) -> float:
    if returns.empty or returns.std(ddof=0) == 0:
        return 0.0
    periods = BARS_PER_YEAR.get(timeframe, 8760)
    excess = returns - risk_free / periods
    return float(excess.mean() / returns.std(ddof=0) * np.sqrt(periods))


def sortino(returns: pd.Series, timeframe: str = "1h", risk_free: float = 0.0) -> float:
    if returns.empty:
        return 0.0
    periods = BARS_PER_YEAR.get(timeframe, 8760)
    downside = returns[returns < 0]
    dd_std = downside.std(ddof=0)
    if dd_std == 0 or np.isnan(dd_std):
        return 0.0
    excess = returns - risk_free / periods
    return float(excess.mean() / dd_std * np.sqrt(periods))


def compute_metrics(trades: list[dict], equity: pd.Series, timeframe: str = "1h", initial_capital: float = 10000.0) -> dict:
    pnls = np.array([t["pnl"] for t in trades], dtype=float) if trades else np.array([])
    wins = pnls[pnls > 0]
    losses = pnls[pnls < 0]
    gross_profit = float(wins.sum()) if len(wins) else 0.0
    gross_loss = float(-losses.sum()) if len(losses) else 0.0
    dd_pct, dd_abs = max_drawdown(equity)
    returns = equity.pct_change().dropna() if len(equity) > 1 else pd.Series(dtype=float)
    final_equity = float(equity.iloc[-1]) if len(equity) else initial_capital
    net_profit = final_equity - initial_capital

    return {
        "initial_capital": round(initial_capital, 2),
        "final_equity": round(final_equity, 2),
        "net_profit": round(net_profit, 2),
        "total_return_pct": round(net_profit / initial_capital * 100, 2),
        "trades": int(len(pnls)),
        "win_rate_pct": round(len(wins) / len(pnls) * 100, 2) if len(pnls) else 0.0,
        "profit_factor": round(gross_profit / gross_loss, 3) if gross_loss > 0 else (None if gross_profit == 0 else float("inf")),
        "expectancy": round(float(pnls.mean()), 2) if len(pnls) else 0.0,
        "average_win": round(float(wins.mean()), 2) if len(wins) else 0.0,
        "average_loss": round(float(losses.mean()), 2) if len(losses) else 0.0,
        "max_drawdown_pct": round(dd_pct * 100, 2),
        "max_drawdown_abs": round(dd_abs, 2),
        "recovery_factor": round(net_profit / dd_abs, 3) if dd_abs > 0 else None,
        "sharpe": round(sharpe(returns, timeframe), 3),
        "sortino": round(sortino(returns, timeframe), 3),
        "average_duration_bars": round(float(np.mean([t["bars"] for t in trades])), 1) if trades else 0.0,
        "exposure_pct": round(float(np.mean([t["exposed"] for t in trades])) * 100, 1) if trades else 0.0,
    }


def monte_carlo(trades: list[dict], initial_capital: float = 10000.0, runs: int = 500, seed: int = 7) -> dict:
    """Rééchantillonne l'ordre des trades pour estimer la dispersion du résultat."""
    if not trades:
        return {"runs": 0}
    rng = np.random.default_rng(seed)
    pnls = np.array([t["pnl"] for t in trades], dtype=float)
    finals = []
    worst_dd = []
    for _ in range(runs):
        sample = rng.choice(pnls, size=len(pnls), replace=True)
        curve = initial_capital + np.cumsum(sample)
        peak = np.maximum.accumulate(np.concatenate([[initial_capital], curve]))
        dd = float(np.min(curve / peak[1:] - 1.0))
        finals.append(float(curve[-1]))
        worst_dd.append(dd)
    finals_arr = np.array(finals)
    return {
        "runs": runs,
        "median_final_equity": round(float(np.median(finals_arr)), 2),
        "p05_final_equity": round(float(np.percentile(finals_arr, 5)), 2),
        "p95_final_equity": round(float(np.percentile(finals_arr, 95)), 2),
        "prob_profitable": round(float((finals_arr > initial_capital).mean()), 3),
        "median_max_drawdown_pct": round(float(np.median(worst_dd)) * 100, 2),
        "worst_max_drawdown_pct": round(float(np.min(worst_dd)) * 100, 2),
    }
