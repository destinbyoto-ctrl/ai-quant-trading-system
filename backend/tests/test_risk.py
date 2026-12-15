from app.risk.engine import OrderIntent, RiskLimits, RiskManager, RiskState


def base_state(**kwargs) -> RiskState:
    data = dict(equity=10000, day_start_equity=10000, week_start_equity=10000, peak_equity=10000)
    data.update(kwargs)
    return RiskState(**data)


def test_allows_normal_trade():
    manager = RiskManager(RiskLimits())
    decision = manager.evaluate(base_state(), OrderIntent("BTC", "buy", 50000, 500))
    assert decision["allowed"] is True
    assert decision["position_size"] > 0


def test_blocks_daily_loss():
    manager = RiskManager(RiskLimits(max_daily_loss_pct=2.0))
    decision = manager.evaluate(base_state(equity=9700))
    assert decision["allowed"] is False
    assert any("journalière" in r for r in decision["reasons"])


def test_blocks_drawdown():
    manager = RiskManager(RiskLimits(max_drawdown_pct=10.0))
    decision = manager.evaluate(base_state(equity=8800, peak_equity=10000))
    assert decision["allowed"] is False


def test_blocks_max_positions():
    manager = RiskManager(RiskLimits(max_open_positions=2))
    decision = manager.evaluate(base_state(open_positions=2))
    assert decision["allowed"] is False


def test_position_size_respects_cap():
    manager = RiskManager(RiskLimits(risk_per_trade_pct=1.0, max_position_pct=10.0))
    decision = manager.evaluate(base_state(), OrderIntent("BTC", "buy", 100.0, 1.0))
    notional = decision["position_size"] * 100.0
    assert notional <= 10000 * 0.10 + 1e-6
