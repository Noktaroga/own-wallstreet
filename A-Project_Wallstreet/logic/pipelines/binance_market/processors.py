import sys
import os
# sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from ..strategies.hurst_exponent.fractal_analysis import process_fractal_analysis as hurst_strategy
from ..strategies.hurst_exponent.multifractal_regime_matrix import build_multifractal_regime_matrix
import pandas as pd
import json

def process_fractal_analysis(
    df: pd.DataFrame,
    price_col: str = 'price',
    timeframe: str = 'd1'
) -> pd.DataFrame:
    # Orquestar la estrategia de Hurst llamando a la función en strategies
    return hurst_strategy(df, price_col=price_col, timeframe=timeframe)

def process_multifractal_regime_matrix(
    dataframes: dict[str, pd.DataFrame],
    base_timeframe: str,
    tolerance_map: dict[str, str] | None = None
) -> pd.DataFrame:
    """
    Processor para construir la matriz de regímenes multifractales.
    
    Args:
        dataframes: Diccionario con DataFrames por timeframe (deben tener 'time' y 'hurst_moving').
        base_timeframe: Timeframe base para la matriz.
        tolerance_map: Mapa de tolerancias por timeframe (ej. {'s1': '14D'}).
    
    Returns:
        DataFrame con la matriz de régimen.
    """
    return build_multifractal_regime_matrix(dataframes, base_timeframe=base_timeframe, tolerance_map=tolerance_map)

def orchestrate_multifractal_regime_matrix(
    base_path: str,
    symbol: str,
    timeframes: list,
    base_timeframe: str
) -> pd.DataFrame:
    """
    Orquesta la construcción de la matriz de regímenes multifractales para un símbolo.
    
    Carga los datos de features para cada timeframe y construye la matriz.
    
    Args:
        base_path: Ruta base del proyecto.
        symbol: Símbolo (ej. 'ADAUSDT').
        timeframes: Lista de timeframes a cargar.
        base_timeframe: Timeframe base para la matriz.
    
    Returns:
        DataFrame con la matriz de régimen.
    """
    dataframes = {}
    for tf in timeframes:
        file_path = os.path.join(base_path, 'data', 'pairs', 'crypto', 'binance', 'processed', symbol, tf, f'{symbol.lower()}_features_{tf}.csv')
        if os.path.exists(file_path):
            df = pd.read_csv(file_path)
            dataframes[tf] = df
            print(f"Loaded {tf}: {len(df)} rows")
        else:
            print(f"File not found: {file_path}")
    
    if base_timeframe not in dataframes:
        raise ValueError(f"Base timeframe '{base_timeframe}' data not available for {symbol}")
    
    # Construir la matriz usando el processor
    regime_matrix = process_multifractal_regime_matrix(dataframes, base_timeframe=base_timeframe)
    
    # Guardar resultado en hurst_regime_processed con nombre regime_matrix_<base_timeframe>.csv
    output_path = os.path.join(base_path, 'data', 'pairs', 'crypto', 'binance', 'processed', symbol, base_timeframe, 'hurst_regime_processed', f'regime_matrix_{base_timeframe}.csv')
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    regime_matrix.to_csv(output_path)
    print(f"Regime matrix saved to {output_path}")
    
    return regime_matrix

def load_config_from_input(base_path: str) -> dict:
    """Carga la configuración desde input/pairs.json y otros archivos si es necesario."""
    pairs_file = os.path.join(base_path, 'data', 'pairs', 'crypto', 'input', 'pairs.json')
    with open(pairs_file, 'r') as f:
        data = json.load(f)
    # Asumir que pairs.json tiene pairs, y defaults para otros
    config = {
        'pairs': data.get('pairs', []),
        'timeframes': ['m1', 'h2', 'h4', 'd1', 's1'],  # Lista de timeframes disponibles
        'base_timeframes': ['m1', 'h2', 'h4', 'd1', 's1']  # Generar para todas las temporalidades existentes
    }
    return config

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Orchestrate Hurst strategies")
    parser.add_argument('--strategy', choices=['fractal', 'regime_matrix'], required=True, help='Strategy to run')
    parser.add_argument('--base_path', required=True, help='Base path of the project')
    parser.add_argument('--symbol', help='Symbol for regime matrix (if not provided, uses all from config)')
    parser.add_argument('--base_timeframes', nargs='+', help='Base timeframes for regime matrix (if not provided, uses from config)')
    
    args = parser.parse_args()
    
    if args.strategy == 'fractal':
        print("Procesamiento de estrategia Hurst completado.")
    elif args.strategy == 'regime_matrix':
        config = load_config_from_input(args.base_path)
        symbols = [args.symbol] if args.symbol else config['pairs']
        base_tfs = args.base_timeframes if args.base_timeframes else config['base_timeframes']
        for symbol in symbols:
            for base_tf in base_tfs:
                print(f"Construyendo matriz de régimen multi-fractal para {symbol} con base {base_tf}...")
                try:
                    regime_matrix = orchestrate_multifractal_regime_matrix(
                        base_path=args.base_path,
                        symbol=symbol,
                        timeframes=config['timeframes'],
                        base_timeframe=base_tf
                    )
                    print(f"Matriz para {symbol} {base_tf} construida exitosamente.")
                except Exception as e:
                    print(f"Error procesando {symbol} {base_tf}: {e}")
