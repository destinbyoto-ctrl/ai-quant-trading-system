"""Contrat des stratégies.

Règle anti look-ahead : generate_signals(df) ne voit que les bougies jusqu'à t.
Le moteur de backtest exécute ensuite le signal de t à l'ouverture de t+1.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import pandas as pd


@dataclass
class StrategyMeta:
    key: str
    name: str
    family: str
    description: str
    default_params: dict = field(default_factory=dict)
    param_grid: dict = field(default_factory=dict)


class Strategy(ABC):
    meta: StrategyMeta

    def __init__(self, **params):
        self.params = {**self.meta.default_params, **params}

    @abstractmethod
    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        """Retourne une série de positions cibles : 1 long, -1 short, 0 flat."""

    def describe(self) -> dict:
        return {
            "key": self.meta.key,
            "name": self.meta.name,
            "family": self.meta.family,
            "description": self.meta.description,
            "params": self.params,
            "param_grid": self.meta.param_grid,
        }
