"""
Data Loaders Module
Functions to load data from files and configs.
"""

import json
import os

def load_crypto_pairs() -> list:
    """Load crypto pairs from JSON file."""
    path = "data/pairs/crypto/input/pairs.json"
    if os.path.exists(path):
        with open(path, 'r') as f:
            data = json.load(f)
            return data.get("pairs", [])
    return []

def load_timeframes() -> dict:
    """Load available timeframes for data fetching."""
    return {
        'h2': ('2h', '2H'),
        'h4': ('4h', '4H'),
        'd1': ('1d', '1D'),
        's1': ('1w', '1W'),
        'm1': ('1M', '1M')
    }

def load_pipeline_config() -> dict:
    """Load pipeline configuration from JSON file."""
    path = "data/pairs/crypto/input/config.json"
    if os.path.exists(path):
        with open(path, 'r') as f:
            return json.load(f)
    # Default config
    return {
        "default_months": 24,
        "max_symbols": 10,
        "timeframes": list(load_timeframes().keys())
    }
