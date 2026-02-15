# data_utils.py - Data loading and preparation utilities

import pandas as pd
from .config import TIMEFRAMES

def load_regime_matrix(path: str) -> pd.DataFrame:
    """Load regime matrix CSV, convert time to datetime, sort by time."""
    df = pd.read_csv(path)
    df['time'] = pd.to_datetime(df['time'])
    df = df.sort_values('time').set_index('time')
    return df

def available_timeframes(df: pd.DataFrame) -> list[str]:
    """Return list of available timeframes based on hurst_ and regime_ columns."""
    available = []
    for tf in TIMEFRAMES:
        if f'hurst_{tf}' in df.columns and f'regime_{tf}' in df.columns:
            available.append(tf)
    return available

def build_regime_pivot(df: pd.DataFrame, time_col: str = "time") -> pd.DataFrame:
    """Build pivoted DataFrame for regime heatmap: index=timeframes, columns=time, values=regime."""
    tfs = available_timeframes(df)
    pivot_data = {}
    for tf in tfs:
        pivot_data[tf] = df[f'regime_{tf}']
    regime_df = pd.DataFrame(pivot_data).T
    return regime_df