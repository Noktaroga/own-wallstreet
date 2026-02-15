import pandas as pd
from .hurst_calculations import calculate_hurst_exponent, calculate_moving_hurst, get_hurst_params

def process_fractal_analysis(
    df: pd.DataFrame,
    price_col: str = 'price',
    timeframe: str = 'd1'
) -> pd.DataFrame:
    df = df.copy()
    if price_col not in df.columns:
        raise ValueError(f"Column '{price_col}' not found in DataFrame")

    params = get_hurst_params(timeframe)
    price_series = df[price_col].astype(float)

    # Global Hurst sobre retornos
    h_global = calculate_hurst_exponent(price_series, max_lag=params['max_lag'])
    df['hurst_global'] = h_global

    # Moving Hurst
    window = params['window']
    step = params['step']
    if len(price_series) >= window:
        hurst_moving = calculate_moving_hurst(price_series, window=window, step=step)
        if not hurst_moving.empty:
            df = df.join(hurst_moving, how='left')
            df['hurst_moving'] = df['hurst'].ffill().fillna(h_global)
        else:
            df['hurst_moving'] = h_global
    else:
        df['hurst_moving'] = h_global

    return df