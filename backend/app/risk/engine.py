"""Risk Manager indépendant de l'IA : il a toujours le dernier mot."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class RiskLimits:
    risk_per_trade_pct: float = 0.75
    max_daily_loss_pct: float = 2.0
    max_weekly_loss_pct: float = 5.0
    max_drawdown_pct: float = 10.0
    max_open_positions: int = 3
    max_exposure_pct: float = 30.0
    max_correlated_positions: int = 2
    max_position_pct: float = 10.0


@dataclass
class RiskState:
    equity: float
    day_start_equity: float
    week_start_equity: float
    peak_equity: float
    open_positions: int = 0
    exposure_pct: float = 0.0
    correlated_positions: int = 0
    halted: bool = False
    reasons: list[str] = field(default_factory=list)


@dataclass
class OrderIntent:
    symbol: str
    side: str          # buy | sell
    price: float
    stop_distance: float
    correlation_group: str | None = None


class RiskManager:
    def __init__(self, limits: RiskLimits | None = None):
        self.limits = limits or RiskLimits()

    def daily_loss_pct(self, state: RiskState) -> float:
        if state.day_start_equity <= 0:
            return 0.0
        return (state.equity - state.day_start_equity) / state.day_start_equity * 100

    def weekly_loss_pct(self, state: RiskState) -> float:
        if state.week_start_equity <= 0:
            return 0.0
        return (state.equity - state.week_start_equity) / state.week_start_equity * 100

    def drawdown_pct(self, state: RiskState) -> float:
        if state.peak_equity <= 0:
            return 0.0
        return (state.peak_equity - state.equity) / state.peak_equity * 100

    def evaluate(self, state: RiskState, intent: OrderIntent | None = None) -> dict:
        """Retourne une décision : autorisé ou non, avec les raisons détaillées."""
        reasons: list[str] = []
        dd = self.drawdown_pct(state)
        daily = self.daily_loss_pct(state)
        weekly = self.weekly_loss_pct(state)

        if dd >= self.limits.max_drawdown_pct:
            reasons.append(f"drawdown {dd:.2f}% >= limite {self.limits.max_drawdown_pct}%")
        if daily <= -self.limits.max_daily_loss_pct:
            reasons.append(f"perte journalière {daily:.2f}% <= -{self.limits.max_daily_loss_pct}%")
        if weekly <= -self.limits.max_weekly_loss_pct:
            reasons.append(f"perte hebdomadaire {weekly:.2f}% <= -{self.limits.max_weekly_loss_pct}%")
        if state.open_positions >= self.limits.max_open_positions:
            reasons.append(f"{state.open_positions} positions ouvertes >= {self.limits.max_open_positions}")
        if state.exposure_pct >= self.limits.max_exposure_pct:
            reasons.append(f"exposition {state.exposure_pct:.1f}% >= {self.limits.max_exposure_pct}%")
        if state.correlated_positions >= self.limits.max_correlated_positions:
            reasons.append("trop de positions corrélées")

        size = None
        if intent is not None:
            if intent.stop_distance <= 0:
                reasons.append("distance de stop invalide")
            else:
                size = (state.equity * self.limits.risk_per_trade_pct / 100.0) / intent.stop_distance
                max_notional = state.equity * self.limits.max_position_pct / 100.0
                size = min(size, max_notional / max(intent.price, 1e-9))
                if size <= 0:
                    reasons.append("taille de position nulle")

        return {
            "allowed": len(reasons) == 0,
            "reasons": reasons,
            "position_size": round(float(size), 8) if size else None,
            "metrics": {
                "drawdown_pct": round(dd, 2),
                "daily_pnl_pct": round(daily, 2),
                "weekly_pnl_pct": round(weekly, 2),
            },
            "limits": self.limits.__dict__,
        }

    def should_halt(self, state: RiskState) -> bool:
        return not self.evaluate(state)["allowed"]

    @staticmethod
    def correlation_check(returns: dict[str, np.ndarray], threshold: float = 0.75) -> dict[str, list[str]]:
        """Détecte les paires de séries trop corrélées (positions redondantes)."""
        symbols = list(returns)
        groups: dict[str, list[str]] = {}
        for i, a in enumerate(symbols):
            for b in symbols[i + 1:]:
                ra, rb = returns[a], returns[b]
                n = min(len(ra), len(rb))
                if n < 30:
                    continue
                corr = float(np.corrcoef(ra[-n:], rb[-n:])[0, 1])
                if abs(corr) >= threshold:
                    groups.setdefault(a, []).append(f"{b} (ρ={corr:.2f})")
        return groups
