"""
Execution component for pipeline page.
"""

import streamlit as st
import time
from logic.pipelines import run_full_pipeline, fetch_binance_prices, load_crypto_pairs, load_timeframes, load_pipeline_config

def simulate_pipeline_execution(modules, statuses, cols, symbols):
    """Simulate step-by-step pipeline execution with progress tracking."""
    progress_bar = st.progress(0)
    log_area = st.empty()
    progress_step = 100 / len(modules)
    
    for i, (module, status) in enumerate(zip(modules, statuses)):
        status.success("Ejecutando...")
        log_area.text(f"Ejecutando {module}...")
        time.sleep(1)
        status.success("Completado")
        
        if module == 'fetchers':
            show_fetchers_sample(cols[i], symbols)
        elif module == 'loaders':
            show_loaders_info(cols[i])
        elif module == 'savers':
            show_savers_info(cols[i], symbols)
        elif module == 'processors':
            show_processors_info(cols[i], symbols)
        
        progress_bar.progress(int((i+1) * progress_step))
    
    return progress_bar, log_area

def show_fetchers_sample(col, symbols):
    """Display sample data fetched by the fetchers module."""
    with col:
        st.write("**Muestra de datos obtenidos:**")
        if symbols:
            sample_symbols = symbols[:3]  # Mostrar hasta 3 símbolos seleccionados
        else:
            available_pairs = load_crypto_pairs()
            sample_symbols = available_pairs[:3] if available_pairs else ['ADAUSDT']
        
        for symbol in sample_symbols:
            prices = fetch_binance_prices(symbol, 1)
            st.write(f"Precios históricos para {symbol}:")
            st.dataframe(prices.head(3))
            st.write("---")  # Separador

def show_loaders_info(col):
    """Display loaders configuration info in a table."""
    with col:
        st.write("**Configuración Cargada:**")
        pairs = load_crypto_pairs()
        timeframes = load_timeframes()
        config = load_pipeline_config()
        
        # Create a table
        import pandas as pd
        data = {
            "Categoría": ["Pares de Cripto", "Timeframes", "Meses por Defecto", "Máx. Símbolos", "Límites API"],
            "Valor": [
                ", ".join(pairs) if pairs else "Ninguno",
                ", ".join(timeframes.keys()),
                str(config.get('default_months', 'N/A')),
                str(config.get('max_symbols', 'N/A')),
                f"{config.get('api_limits', {}).get('requests_per_minute', 'N/A')}/min"
            ]
        }
        df = pd.DataFrame(data)
        st.table(df)

def execute_real_pipeline(modules, symbols, months, log_area):
    """Execute the actual pipeline if data_pipeline is the last module."""
    if modules[-1] == 'data_pipeline':
        try:
            log_area.text("Ejecutando pipeline real...")
            run_full_pipeline(symbols or [], months)
            log_area.text("Pipeline real completado.")
        except Exception as e:
            log_area.text(f"Error en pipeline real: {e}")
    else:
        log_area.text("Pipeline real no ejecutado: data_pipeline no es el último módulo.")


def show_savers_info(col, symbols):
    """Display savers status summary."""
    with col:
        timeframes = load_timeframes()
        if not symbols:
            symbols = load_crypto_pairs()
        num_symbols = len(symbols)
        num_tf = len(timeframes)
        total_files = num_symbols * num_tf
        st.write(f"**Guardando {total_files} archivos CSV:**")
        st.write(f"- {num_symbols} símbolos x {num_tf} timeframes cada uno")
        st.write("Archivos guardados en data/pairs/crypto/binance/history/")

def show_processors_info(col, symbols):
    """Display processors status summary."""
    with col:
        if not symbols:
            symbols = load_crypto_pairs()
        num_symbols = len(symbols)
        st.write("**Procesando datos:**")
        st.write(f"- Calculando exponente de Hurst para {num_symbols} símbolos")
        st.write("- Análisis fractal y memoria de largo plazo")
        st.write("- Generando señales dinámicas de régimen de mercado")
