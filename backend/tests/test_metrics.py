import pandas as pd

from app.backtest.metrics import compute_metrics, max_drawdown, monte_carlo


def test_max_drawdown():
    equity = pd.Series([100, 120, 90, 95, 130])
    dd_pct, dd_abs = max_drawdown(equity)
    assert round(dd_pct * 100, 2) == -25.0
    assert round(dd_abs, 2) == 30.0


def test_compute_metrics_basic():
    trades = [
        {"pnl": 100, "bars": 5, "exposed": 1},
        {"pnl": -50, "bars": 3, "exposed": 1},
        {"pnl": 200, "bars": 7, "exposed": 1},
        {"pnl": -40, "bars": 2, "exposed": 1},
    ]
    equity = pd.Series([10000, 10100, 10050, 10250, 10210])
    metrics = compute_metrics(trades, equity, "1h", 10000)
    assert metrics["trades"] == 4
    assert metrics["win_rate_pct"] == 50.0
    assert metrics["profit_factor"] == round(300 / 90, 3)
    assert metrics["expectancy"] == round((100 - 50 + 200 - 40) / 4, 2)
    assert metrics["net_profit"] == 210.0
    assert metrics["average_win"] == 150.0
    assert metrics["average_loss"] == -45.0


def test_metrics_empty_trades():
    metrics = compute_metrics([], pd.Series([10000, 10000]), "1h", 10000)
    assert metrics["trades"] == 0
    assert metrics["profit_factor"] is None


def test_monte_carlo_runs():
    trades = [{"pnl": 10} for _ in range(20)] + [{"pnl": -8} for _ in range(10)]
    report = monte_carlo(trades, 10000, runs=100)
    assert report["runs"] == 100
    assert 0.0 <= report["prob_profitable"] <= 1.0
