import pytest

from app.backtest.engine import BacktestConfig, run_backtest
from app.strategies.library import get_strategy


def test_backtest_produces_trades(synthetic_df):
    result = run_backtest(synthetic_df, get_strategy("ema_cross"), BacktestConfig(timeframe="1h"))
    assert result.metrics["trades"] > 0
    assert result.metrics["final_equity"] > 0
    assert len(result.equity) > 0


def test_costs_reduce_profit(synthetic_df):
    free = run_backtest(synthetic_df, get_strategy("ema_cross"),
                        BacktestConfig(spread_bps=0, commission_bps=0, slippage_bps=0))
    costly = run_backtest(synthetic_df, get_strategy("ema_cross"),
                          BacktestConfig(spread_bps=5, commission_bps=20, slippage_bps=10))
    assert costly.metrics["net_profit"] < free.metrics["net_profit"]


def test_short_history_rejected(synthetic_df):
    with pytest.raises(ValueError):
        run_backtest(synthetic_df.head(30), get_strategy("ema_cross"))


def test_stop_loss_caps_loss(synthetic_df):
    result = run_backtest(
        synthetic_df, get_strategy("rsi_reversal"),
        BacktestConfig(risk_per_trade_pct=1.0, sl_atr_mult=2.0, tp_atr_mult=3.0),
    )
    losses = [t["pnl"] for t in result.trades if t["pnl"] < 0]
    if losses:
        assert min(losses) > -result.metrics["initial_capital"] * 0.05
