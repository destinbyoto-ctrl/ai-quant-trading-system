import numpy as np
import pandas as pd

from app.features import engine as f


def test_rsi_bounds(synthetic_df):
    values = f.rsi(synthetic_df["close"], 14).dropna()
    assert values.between(0, 100).all()


def test_ema_is_causal(synthetic_df):
    full = f.ema(synthetic_df["close"], 21)
    truncated = f.ema(synthetic_df["close"].iloc[:300], 21)
    assert np.isclose(full.iloc[299], truncated.iloc[299], equal_nan=True)


def test_atr_positive(synthetic_df):
    values = f.atr(synthetic_df, 14).dropna()
    assert (values > 0).all()


def test_features_have_no_lookahead(synthetic_df):
    full = f.build_features(synthetic_df)
    part = f.build_features(synthetic_df.iloc[:400])
    row_full = full.iloc[399][f.FEATURE_COLUMNS].astype(float)
    row_part = part.iloc[399][f.FEATURE_COLUMNS].astype(float)
    pd.testing.assert_series_equal(row_full, row_part, check_names=False)


def test_bollinger_order(synthetic_df):
    low, mid, up = f.bollinger(synthetic_df["close"], 20, 2.0)
    valid = ~low.isna()
    assert (low[valid] <= mid[valid]).all()
    assert (mid[valid] <= up[valid]).all()
