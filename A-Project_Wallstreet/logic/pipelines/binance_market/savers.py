"""
Savers Module
Functions to save data to files.
"""

import os
import pandas as pd

BASE_DATA_DIR = "data"

def save_to_csv(df: pd.DataFrame, filename: str, subfolder: str = ""):
    """Save DataFrame to CSV in data/pairs/crypto/binance/subfolder/ dir."""
    full_dir = os.path.join(BASE_DATA_DIR, subfolder)
    os.makedirs(full_dir, exist_ok=True)
    path = os.path.join(full_dir, filename)
    print(f'Saved {filename} to {path}')

    df.to_csv(path, index=False)
    print(f'Saved {filename} to {path}')
