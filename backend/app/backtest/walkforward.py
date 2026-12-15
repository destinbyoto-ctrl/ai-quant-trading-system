"""Walk-forward : optimisation sur le train, évaluation sur le test, sans fuite."""
from __future__ import annotations

import itertools

import pandas as pd

from ..strategies.library import get_strategy
from .engine import BacktestConfig, run_backtest


def _grid(params: dict) -> list[dict]:
    keys = list(params)
    return [dict(zip(keys, values)) for values in itertools.product(*(params[k] for k in keys))]


def walk_forward(
    df: pd.DataFrame,
    strategy_key: str,
    folds: int = 4,
    train_ratio: float = 0.7,
    config: BacktestConfig | None = None,
    objective: str = "profit_factor",
) -> dict:
    cfg = config or BacktestConfig()
    n = len(df)
    if n < 400 or folds < 2:
        raise ValueError("données insuffisantes pour un walk-forward (>= 400 bougies, >= 2 folds)")

    base = get_strategy(strategy_key)
    grid = _grid(base.meta.param_grid) if base.meta.param_grid else [{}]

    fold_size = n // folds
    results = []
    for k in range(folds):
        start = k * fold_size
        end = n if k == folds - 1 else (k + 1) * fold_size
        chunk = df.iloc[start:end]
        split = int(len(chunk) * train_ratio)
        train, test = chunk.iloc[:split], chunk.iloc[split:]
        if len(train) < 150 or len(test) < 50:
            continue

        best, best_score = None, float("-inf")
        for params in grid:
            try:
                res = run_backtest(train, get_strategy(strategy_key, **params), cfg)
            except Exception:  # noqa: BLE001 - un jeu de paramètres invalide est ignoré
                continue
            score = res.metrics.get(objective)
            if score is None:
                score = 0.0
            if isinstance(score, float) and score == float("inf"):
                score = 999.0
            if score > best_score:
                best, best_score = params, score

        if best is None:
            continue
        oos = run_backtest(test, get_strategy(strategy_key, **best), cfg)
        results.append({
            "fold": k + 1,
            "train_bars": len(train),
            "test_bars": len(test),
            "best_params": best,
            "in_sample_metric": round(best_score, 3),
            "out_of_sample": oos.metrics,
        })

    if not results:
        return {"folds": 0, "note": "aucun fold exploitable"}

    oos_returns = [r["out_of_sample"]["total_return_pct"] for r in results]
    oos_pf = [r["out_of_sample"]["profit_factor"] for r in results if isinstance(r["out_of_sample"]["profit_factor"], (int, float))]
    return {
        "folds": len(results),
        "mean_oos_return_pct": round(sum(oos_returns) / len(oos_returns), 2),
        "positive_folds": sum(1 for r in oos_returns if r > 0),
        "mean_oos_profit_factor": round(sum(oos_pf) / len(oos_pf), 3) if oos_pf else None,
        "detail": results,
    }
