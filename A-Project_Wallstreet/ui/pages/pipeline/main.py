"""
Main pipeline page component.
"""

import streamlit as st
from .inputs import show_inputs
from .modules import get_pipeline_modules, create_module_status_containers
from .execution import simulate_pipeline_execution, execute_real_pipeline
from logic.pipelines.binance_market.loaders import load_crypto_pairs, load_timeframes, load_pipeline_config

def show_pipeline_page():
    """Main function to display the pipeline flow page."""
    st.title("Flujo del Pipeline")
    st.write("Orquestación en tiempo real del pipeline de datos.")

    # Section 1: Inputs
    symbols, months = show_inputs()

    # Section 2: Pipeline Execution
    if st.button("Ejecutar Pipeline"):
        modules = get_pipeline_modules()
        cols, statuses = create_module_status_containers(modules)
        progress_bar, log_area = simulate_pipeline_execution(modules, statuses, cols, symbols)
        execute_real_pipeline(modules, symbols, months, log_area)

def show_current_config():
    """Display current configuration loaded from loaders."""
    st.subheader("Configuración Actual")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.write("**Pares de Cripto Disponibles:**")
        pairs = load_crypto_pairs()
        st.write(", ".join(pairs) if pairs else "Ninguno configurado")
    
    with col2:
        st.write("**Timeframes Configurados:**")
        timeframes = load_timeframes()
        st.write(", ".join(timeframes.keys()))
    
    with col3:
        st.write("**Configuración del Pipeline:**")
        config = load_pipeline_config()
        st.write(f"Meses por defecto: {config.get('default_months', 'N/A')}")
        st.write(f"Máx. símbolos: {config.get('max_symbols', 'N/A')}")
        if 'api_limits' in config:
            st.write(f"Límites API: {config['api_limits'].get('requests_per_minute', 'N/A')}/min")