"""Strategy Approval Engine : aucune stratégie ne passe en réel sans validation."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ApprovalCriteria:
    min_profit_factor: float = 1.30
    min_sharpe: float = 1.0
    max_drawdown_pct: float = 15.0
    min_expectancy: float = 0.0
    min_trades: int = 300
    min_oos_positive_folds: int = 3
    max_monte_carlo_dd_pct: float = 25.0


@dataclass
class ApprovalDecision:
    status: str
    score: int
    checks: list[dict]

    def as_dict(self) -> dict:
        return {"status": self.status, "score": self.score, "checks": self.checks}


class ApprovalEngine:
    def __init__(self, criteria: ApprovalCriteria | None = None):
        self.criteria = criteria or ApprovalCriteria()

    def evaluate(self, backtest_metrics: dict, walkforward: dict | None = None) -> ApprovalDecision:
        c = self.criteria
        checks: list[dict] = []

        def add(name: str, value, threshold, passed: bool, critical: bool = True):
            checks.append({
                "name": name, "value": value, "threshold": threshold,
                "passed": bool(passed), "critical": critical,
            })

        pf = backtest_metrics.get("profit_factor")
        pf_value = 999.0 if pf == float("inf") else (pf if isinstance(pf, (int, float)) else 0.0)
        add("profit_factor", pf_value, f">= {c.min_profit_factor}", pf_value >= c.min_profit_factor)

        sharpe = backtest_metrics.get("sharpe", 0.0) or 0.0
        add("sharpe", sharpe, f">= {c.min_sharpe}", sharpe >= c.min_sharpe)

        dd = abs(backtest_metrics.get("max_drawdown_pct", 0.0) or 0.0)
        add("max_drawdown_pct", dd, f"<= {c.max_drawdown_pct}", dd <= c.max_drawdown_pct)

        exp = backtest_metrics.get("expectancy", 0.0) or 0.0
        add("expectancy", exp, f"> {c.min_expectancy}", exp > c.min_expectancy)

        trades = backtest_metrics.get("trades", 0) or 0
        add("trades", trades, f">= {c.min_trades}", trades >= c.min_trades, critical=False)

        if walkforward:
            folds_ok = walkforward.get("positive_folds", 0)
            add("oos_positive_folds", folds_ok, f">= {c.min_oos_positive_folds}", folds_ok >= c.min_oos_positive_folds)
            mean_pf = walkforward.get("mean_oos_profit_factor")
            if mean_pf is not None:
                add("oos_profit_factor", mean_pf, f">= {c.min_profit_factor}", mean_pf >= c.min_profit_factor)

        mc = backtest_metrics.get("monte_carlo") or {}
        mc_dd = mc.get("median_max_drawdown_pct")
        if mc_dd is not None:
            add("monte_carlo_dd_pct", abs(mc_dd), f"<= {c.max_monte_carlo_dd_pct}", abs(mc_dd) <= c.max_monte_carlo_dd_pct)

        critical_failures = [c_ for c_ in checks if c_["critical"] and not c_["passed"]]
        non_critical_failures = [c_ for c_ in checks if not c_["critical"] and not c_["passed"]]

        if not critical_failures and not non_critical_failures:
            status = "APPROVED"
        elif len(critical_failures) <= 1:
            status = "UNDER REVIEW"
        else:
            status = "REJECTED"

        score = int(round(sum(1 for c_ in checks if c_["passed"]) / max(len(checks), 1) * 100))
        return ApprovalDecision(status=status, score=score, checks=checks)
