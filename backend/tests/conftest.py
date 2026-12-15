import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture
def synthetic_df() -> pd.DataFrame:
    rng = np.random.default_rng(11)
    n = 900
    idx = pd.date_range("2024-01-01", periods=n, freq="h", tz="UTC")
    drift = np.sin(np.linspace(0, 12, n)) * 0.0015 + 0.0002
    rets = drift + rng.normal(0, 0.004, n)
    close = 100 * np.cumprod(1 + rets)
    high = close * (1 + np.abs(rng.normal(0, 0.002, n)))
    low = close * (1 - np.abs(rng.normal(0, 0.002, n)))
    open_ = np.concatenate([[close[0]], close[:-1]])
    volume = rng.uniform(100, 1000, n)
    return pd.DataFrame(
        {"open": open_, "high": np.maximum(high, np.maximum(open_, close)),
         "low": np.minimum(low, np.minimum(open_, close)), "close": close, "volume": volume},
        index=idx,
    )
