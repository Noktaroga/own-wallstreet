import pandas as pd
import numpy as np
from typing import Optional

def calculate_hurst_exponent(series: pd.Series, max_lag: int = 100) -> float:
    series = series.astype(float)
    returns = np.diff(np.log(series.values))
    if len(returns) < 10:
        return 0.5  # muy pocos datos

    max_lag = min(max_lag, len(returns) // 2)
    max_lag = max(2, max_lag)

    lags = list(range(2, max_lag))
    if len(lags) < 2:
        return 0.5

    rs_values = []
    for lag in lags:
        chunks = [
            returns[i:i+lag]
            for i in range(0, len(returns), lag)
            if len(returns[i:i+lag]) == lag
        ]
        if not chunks:
            continue

        rs_chunk = []
        for chunk in chunks:
            mean = chunk.mean()
            cumsum = (chunk - mean).cumsum()
            r = cumsum.max() - cumsum.min()
            s = chunk.std(ddof=1)
            if s > 1e-12:
                rs_chunk.append(r / s)

        if rs_chunk:
            rs_values.append(np.mean(rs_chunk))

    if len(rs_values) < 2:
        return 0.5

    log_lags = np.log(np.array(lags[:len(rs_values)]))
    log_rs = np.log(np.array(rs_values))

    slope, _ = np.polyfit(log_lags, log_rs, 1)
    hurst = float(slope)
    return max(0.0, min(1.0, hurst))


def calculate_moving_hurst(series: pd.Series, window: int = 200, step: int = 20) -> pd.Series:
    series = series.astype(float)
    hurst_values = []
    indices = []

    for i in range(window, len(series) + 1, step):
        window_series = series.iloc[i-window:i]
        h = calculate_hurst_exponent(window_series)
        hurst_values.append(h)
        indices.append(series.index[i-1])

    return pd.Series(hurst_values, index=indices, name='hurst')

def get_hurst_params(timeframe: str):
    # timeframe en {'m1','h2','h4','d1','s1'}
    if timeframe == 'm1':
        return dict(window=2000, step=200, max_lag=200)
    if timeframe == 'h2':
        return dict(window=350, step=35, max_lag=100)
    if timeframe == 'h4':
        return dict(window=250, step=25, max_lag=80)
    if timeframe == 'd1':
        return dict(window=120, step=12, max_lag=60)
    if timeframe == 's1':
        return dict(window=50, step=5, max_lag=30)
    # por defecto
    return dict(window=100, step=10, max_lag=50)