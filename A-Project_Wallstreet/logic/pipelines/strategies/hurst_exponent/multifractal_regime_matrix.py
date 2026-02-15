import pandas as pd
import numpy as np

def classify_hurst_regime(h: float) -> str:
    """
    Clasifica el exponente de Hurst en régimen.
    
    - "tendencial" si h > 0.55
    - "neutro" si 0.45 <= h <= 0.55
    - "mean_reverting" si h < 0.45
    - "unknown" si h es NaN
    """
    if pd.isna(h):
        return "unknown"
    if h > 0.55:
        return "tendencial"
    elif 0.45 <= h <= 0.55:
        return "neutro"
    else:
        return "mean_reverting"

def add_hurst_regime_filters(df: pd.DataFrame) -> pd.DataFrame:
    """
    Agrega filtros y triggers basados en features de Hurst multi-fractal.
    
    Asume que df tiene hurst_*, regime_*, delta_h_*, etc.
    """
    # 1. Filtro de tendencia robusta
    if 'hurst_s1' in df.columns and 'hurst_d1' in df.columns and 'delta_h_s1_d1' in df.columns:
        df['filter_trend_robust'] = (
            pd.notna(df['hurst_s1']) & pd.notna(df['hurst_d1']) &
            (df['hurst_s1'] > 0.60) & (df['hurst_d1'] > 0.55) &
            (df['delta_h_s1_d1'] < 0.10)
        )
    else:
        df['filter_trend_robust'] = False
    
    # Opcional: exigir también regímenes tendenciales
    if 'regime_s1' in df.columns and 'regime_d1' in df.columns:
        df['filter_trend_robust'] &= (
            (df['regime_s1'] == "tendencial") & (df['regime_d1'] == "tendencial")
        )
    
    # 2. Filtro de pullback fractal
    conditions = []
    if 'regime_s1' in df.columns:
        conditions.append(df['regime_s1'] == "tendencial")
    if 'regime_d1' in df.columns:
        conditions.append(df['regime_d1'] == "tendencial")
    
    micro_conditions = []
    if 'regime_h2' in df.columns:
        micro_conditions.append(df['regime_h2'] == "mean_reverting")
    elif 'hurst_h2' in df.columns:
        micro_conditions.append(df['hurst_h2'] < 0.45)
    
    if 'regime_m1' in df.columns:
        micro_conditions.append(df['regime_m1'] == "mean_reverting")
    elif 'hurst_m1' in df.columns:
        micro_conditions.append(df['hurst_m1'] < 0.45)
    
    if conditions and micro_conditions:
        df['filter_pullback_fractal'] = (
            pd.concat(conditions, axis=1).all(axis=1) &  # Todas las macro condiciones
            pd.concat(micro_conditions, axis=1).any(axis=1)  # Al menos una micro condición
        )
    else:
        df['filter_pullback_fractal'] = False
    
    # 3. Filtro de mercado choppy global
    hurst_cols = ['hurst_s1', 'hurst_d1', 'hurst_h4', 'hurst_h2', 'hurst_m1']
    available_hurst = [col for col in hurst_cols if col in df.columns]
    
    def is_choppy(row):
        hs = [row[col] for col in available_hurst if pd.notna(row[col])]
        if len(hs) >= 3:
            min_h = min(hs)
            max_h = max(hs)
            return min_h > 0.45 and max_h < 0.55
        return False
    
    df['filter_choppy_global'] = df.apply(is_choppy, axis=1)
    
    # 4. Filtro no trade (opcional)
    df['filter_no_trade'] = df['filter_choppy_global']  # O agregar más condiciones
    
    # 5. Filtros graduados
    # Macro trend strength
    df['macro_trend_strength'] = "unknown"
    df.loc[df['filter_trend_robust'], 'macro_trend_strength'] = "strong_trend"
    # Weak trend: H > 0.5 pero no robusto
    weak_condition = (
        pd.notna(df.get('hurst_s1', pd.Series([np.nan]*len(df)))) & 
        pd.notna(df.get('hurst_d1', pd.Series([np.nan]*len(df)))) &
        (df.get('hurst_s1', 0) > 0.5) & (df.get('hurst_d1', 0) > 0.5) &
        ~df['filter_trend_robust']
    )
    df.loc[weak_condition, 'macro_trend_strength'] = "weak_trend"
    df.loc[df['filter_choppy_global'], 'macro_trend_strength'] = "choppy"
    
    # Micro pullback opportunity
    df['micro_pullback_opportunity'] = df['filter_pullback_fractal']  # Placeholder, agregar precio después
    
    return df
    """
    Clasifica el exponente de Hurst en régimen.

    - "tendencial" si h > 0.55
    - "neutro" si 0.45 <= h <= 0.55
    - "mean_reverting" si h < 0.45
    - "unknown" si h es NaN
    """
    if pd.isna(h):
        return "unknown"
    if h > 0.55:
        return "tendencial"
    elif 0.45 <= h <= 0.55:
        return "neutro"
    else:
        return "mean_reverting"

def build_multifractal_regime_matrix(
    dataframes: dict[str, pd.DataFrame],
    base_timeframe: str,
    tolerance_map: dict[str, str] | None = None
) -> pd.DataFrame:
    """
    Construye la matriz de regímenes multifractales.

    Args:
        dataframes: Diccionario con DataFrames por timeframe, ej. {'m1': df_m1, 'h2': df_h2, ...}
                   Cada DataFrame debe tener 'time' y 'hurst_moving'.
        base_timeframe: Timeframe base para las filas de la matriz (ej. 'h4')

    Returns:
        DataFrame con datos base + hurst_<tf> y regime_<tf> para cada tf.
    """
    if base_timeframe not in dataframes:
        raise ValueError(f"Base timeframe '{base_timeframe}' not found in dataframes")

    # Validaciones iniciales
    timeframes = ['s1', 'd1', 'h4', 'h2', 'm1']
    for tf in timeframes:
        if tf in dataframes:
            df = dataframes[tf]
            if 'time' not in df.columns or 'hurst_moving' not in df.columns:
                raise ValueError(f"DataFrame for '{tf}' must have 'time' and 'hurst_moving' columns")

    # Preparar DataFrames: convertir time a datetime, renombrar hurst_moving, set index
    for tf, df in dataframes.items():
        df = df.copy()
        df['time'] = pd.to_datetime(df['time'])
        df.rename(columns={'hurst_moving': f'hurst_{tf}'}, inplace=True)
        df.set_index('time', inplace=True)
        dataframes[tf] = df

    # DataFrame base
    base_df = dataframes[base_timeframe].copy()

    # Tolerancias para merge_asof (en días)
    default_tolerances = {
        's1': pd.Timedelta(days=14),
        'd1': pd.Timedelta(days=7),
        'h4': pd.Timedelta(days=1),
        'h2': pd.Timedelta(hours=12),
        'm1': pd.Timedelta(hours=2)
    }
    tolerances = {}
    if tolerance_map:
        for tf, tol_str in tolerance_map.items():
            tolerances[tf] = pd.Timedelta(tol_str)
    else:
        tolerances = default_tolerances

    # Merge para cada timeframe
    for tf in timeframes:
        if tf != base_timeframe and tf in dataframes:
            tol = tolerances.get(tf, pd.Timedelta(days=1))
            base_df = pd.merge_asof(
                base_df.sort_index(),
                dataframes[tf][[f'hurst_{tf}']].sort_index(),
                left_index=True,
                right_index=True,
                direction='backward',
                tolerance=tol
            )
            # Agregar régimen
            base_df[f'regime_{tf}'] = base_df[f'hurst_{tf}'].apply(classify_hurst_regime)

    # Para el base_timeframe, agregar régimen directamente
    base_df[f'regime_{base_timeframe}'] = base_df[f'hurst_{base_timeframe}'].apply(classify_hurst_regime)
    
    # Definir columnas
    price_cols = ['time', 'open', 'high', 'low', 'price', 'volume', 'quote_volume', 'trades']
    hurst_cols = [f'hurst_{tf}' for tf in timeframes]
    regime_cols = [f'regime_{tf}' for tf in timeframes]
    hurst_cols_present = [col for col in hurst_cols if col in base_df.columns]
    
    # Features derivadas entre fractalidades
    # Diferencias de escala
    if 'hurst_s1' in base_df.columns and 'hurst_d1' in base_df.columns:
        base_df['delta_h_s1_d1'] = base_df['hurst_s1'] - base_df['hurst_d1']
    else:
        base_df['delta_h_s1_d1'] = pd.NA
    
    if 'hurst_d1' in base_df.columns and 'hurst_h4' in base_df.columns:
        base_df['delta_h_d1_h4'] = base_df['hurst_d1'] - base_df['hurst_h4']
    else:
        base_df['delta_h_d1_h4'] = pd.NA
    
    # Pendiente fractal: indicador si H decrece al bajar timeframe usando columnas disponibles
    ORDERED_COLS = ["hurst_s1", "hurst_d1", "hurst_h4", "hurst_h2", "hurst_m1"]
    available_ordered_cols = [col for col in ORDERED_COLS if col in base_df.columns]
    
    def is_hurst_strictly_decreasing(row):
        hs = [row[col] for col in available_ordered_cols if pd.notna(row[col])]
        if len(hs) < 2:
            return False
        return all(hs[i] >= hs[i+1] for i in range(len(hs)-1))
    
    base_df['hurst_decreasing'] = base_df.apply(is_hurst_strictly_decreasing, axis=1)
    
    # Volatilidad de Hurst: std y rango de hurst_<tf> disponibles en cada fila
    def calculate_volatility(row):
        hs = [row[col] for col in hurst_cols_present if pd.notna(row[col])]
        if len(hs) >= 2:
            return pd.Series([np.std(hs, ddof=0), np.max(hs) - np.min(hs)])
        else:
            return pd.Series([np.nan, np.nan])
    
    base_df[['hurst_volatility_std', 'hurst_volatility_range']] = base_df.apply(calculate_volatility, axis=1)
    
    # Z-score para cada hurst_<tf> respecto a su media y std histórica
    for col in hurst_cols_present:
        mean_h = base_df[col].mean(skipna=True)
        std_h = base_df[col].std(skipna=True, ddof=0)
        if std_h > 0:
            base_df[f'{col}_zscore'] = (base_df[col] - mean_h) / std_h
        else:
            base_df[f'{col}_zscore'] = np.nan
    
    # Agregar filtros y triggers
    base_df = add_hurst_regime_filters(base_df)
    
    # Seleccionar columnas finales: todas las columnas excepto Unnamed
    selected_cols = [col for col in base_df.columns if not col.startswith('Unnamed')]
    
    return base_df[selected_cols].reset_index()
