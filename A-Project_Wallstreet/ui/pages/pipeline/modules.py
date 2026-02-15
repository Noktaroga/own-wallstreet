"""
Modules component for pipeline page.
"""

import streamlit as st
import os

def get_pipeline_modules():
    """Retrieve and sort pipeline modules dynamically."""
    pipeline_dir = 'logic/pipelines'
    binance_dir = os.path.join(pipeline_dir, 'binance_market')
    all_files = [f for f in os.listdir(binance_dir) if f.endswith('.py') and f != '__init__.py']
    module_names = [f[:-3] for f in all_files]
    
    # Define execution order: loaders first, then fetchers, savers, processors, data_pipeline
    order = ['loaders', 'fetchers', 'savers', 'processors', 'data_pipeline']
    sorted_modules = sorted(module_names, key=lambda x: order.index(x) if x in order else len(order))
    return sorted_modules

def create_module_status_containers(modules):
    """Create status containers for each pipeline module."""
    cols = st.columns(len(modules))
    statuses = []
    for i, module in enumerate(modules):
        with cols[i]:
            st.subheader(module.capitalize())
            status = st.empty()
            status.info("Pendiente")
            statuses.append(status)
    return cols, statuses