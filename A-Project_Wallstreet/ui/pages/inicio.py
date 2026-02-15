"""
Inicio Page
Home page for the app.
"""

import streamlit as st
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', 'src'))

from plots.hurst_plots import load_regime_matrix, plot_hurst_dashboard

def show_inicio():
    st.title("A-Project Wallstreet")
    st.write("Dashboard de Hurst Multi-Fractal")
    
    # Load sample data
    data_path = "data/pairs/crypto/binance/processed/ADAUSDT/h4/hurst_regime_processed/regime_matrix_h4.csv"
    if os.path.exists(data_path):
        df = load_regime_matrix(data_path)
        fig = plot_hurst_dashboard(df, title="ADAUSDT Hurst Dashboard (H4 base)")
        st.plotly_chart(fig)
    else:
        st.error("Archivo de datos no encontrado. Ejecuta el pipeline primero.")