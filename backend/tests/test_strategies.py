import numpy as np

from app.strategies.library import REGISTRY, get_strategy


def test_all_strategies_registered():
    assert len(REGISTRY) >= 8
    for key, cls in REGISTRY.items():
        assert cls.meta.description
        assert cls.meta.key == key


def test_signals_are_valid_values(synthetic_df):
    for key in REGISTRY:
        signals = get_strategy(key).generate_signals(synthetic_df)
        assert set(signals.unique()).issubset({-1, 0, 1}), key
        assert len(signals) == len(synthetic_df)


def test_strategies_are_causal(synthetic_df):
    for key in REGISTRY:
        strategy = get_strategy(key)
        full = strategy.generate_signals(synthetic_df)
        part = strategy.generate_signals(synthetic_df.iloc[:350])
        assert np.array_equal(full.iloc[:350].to_numpy(), part.to_numpy()), key
