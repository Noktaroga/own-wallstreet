"""
Main App Entry Point
Streamlit app for A-Project Wallstreet.
"""

import streamlit as st
from ui.pages import show_inicio, show_pipeline_page, show_portfolio_page

# Configurar página
st.set_page_config(page_title="A-Project Wallstreet", layout="wide")

# Sidebar menú
menu = st.sidebar.selectbox("Menú", ["Inicio", "Pipeline", "Portfolio"])

if menu == "Inicio":
    show_inicio()
elif menu == "Pipeline":
    show_pipeline_page()
elif menu == "Portfolio":
    show_portfolio_page()