from app.approval.engine import ApprovalCriteria, ApprovalEngine

GOOD = {
    "profit_factor": 1.6, "sharpe": 1.4, "max_drawdown_pct": -8.0,
    "expectancy": 12.0, "trades": 420,
    "monte_carlo": {"median_max_drawdown_pct": -9.5},
}
WALK_OK = {"positive_folds": 4, "mean_oos_profit_factor": 1.45}
BAD = {
    "profit_factor": 0.8, "sharpe": 0.1, "max_drawdown_pct": -38.0,
    "expectancy": -4.0, "trades": 60,
    "monte_carlo": {"median_max_drawdown_pct": -40.0},
}


def test_approves_good_strategy():
    decision = ApprovalEngine(ApprovalCriteria()).evaluate(GOOD, WALK_OK)
    assert decision.status == "APPROVED"
    assert decision.score == 100


def test_rejects_bad_strategy():
    decision = ApprovalEngine(ApprovalCriteria()).evaluate(BAD, {"positive_folds": 0})
    assert decision.status == "REJECTED"
    assert any(not c["passed"] for c in decision.checks)


def test_under_review_when_one_failure():
    metrics = dict(GOOD)
    metrics["sharpe"] = 0.5
    decision = ApprovalEngine(ApprovalCriteria()).evaluate(metrics, WALK_OK)
    assert decision.status == "UNDER REVIEW"
