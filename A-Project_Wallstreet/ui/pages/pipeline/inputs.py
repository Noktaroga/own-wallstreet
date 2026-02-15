"""
Inputs component for pipeline page.
"""

import streamlit as st
from logic.pipelines import load_crypto_pairs

def show_inputs():
    """Display input controls for pipeline execution."""
    st.subheader("Configuración del Pipeline")
    available_pairs = load_crypto_pairs()
    symbols = st.multiselect("Símbolos", available_pairs, help="Selecciona los pares de cripto a procesar.")
    months = st.slider("Meses atrás", 1, 24, 24, help="Período histórico a obtener (24 meses por defecto).")
    return symbols, months