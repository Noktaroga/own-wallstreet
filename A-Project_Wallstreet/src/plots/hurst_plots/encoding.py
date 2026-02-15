# encoding.py - Encoding regimes to numerical values and colors

import pandas as pd
from .config import REGIME_COLORS, MACRO_STRENGTH_COLORS

def encode_regime_values(regime_df: pd.DataFrame) -> pd.DataFrame:
    """Encode regime strings to numerical values for heatmap."""
    encoding = {
        "tendencial": 2,
        "neutro": 1,
        "mean_reverting": -1,
        "unknown": 0
    }
    return regime_df.apply(lambda col: col.map(encoding).fillna(0))

def regime_colorscale() -> list:
    """Return Plotly colorscale for regimes: red(-1), gray(0), orange(1), green(2)."""
    return [
        [0.0, "#d62728"],  # red for mean_reverting
        [0.33, "#7f7f7f"], # gray for unknown
        [0.67, "#ff7f0e"], # orange for neutro
        [1.0, "#2ca02c"]   # green for tendencial
    ]

def macro_strength_color(series: pd.Series) -> list:
    """Map macro_trend_strength to colors."""
    return series.map(MACRO_STRENGTH_COLORS).fillna(MACRO_STRENGTH_COLORS["unknown"])