"""
Fetchers Module
Functions to fetch data from APIs.
"""

import pandas as pd
import requests
from datetime import datetime, timedelta
import time
import json
import os

BINANCE_BASE_URL = "https://api.binance.com/api/v3"

def load_config():
    """Load config from data/pairs/crypto/input/config.json."""
    config_path = "/home/durottar/Documents/MyOwnWallStreet/A-Project_Wallstreet/data/pairs/crypto/input/config.json"
    if os.path.exists(config_path):
        with open(config_path, 'r') as f:
            return json.load(f)
    return {}

def fetch_binance_prices(symbol: str, months_back: int = 6, interval: str = '1d') -> pd.DataFrame:
    """Fetch historical prices from Binance with rate limiting from config."""
    config = load_config()
    api_limits = config.get('api_limits', {})
    requests_per_second = api_limits.get('requests_per_second', 50)
    
    end_time = datetime.now()
    start_time = end_time - timedelta(days=months_back * 30)
    
    all_data = []
    current_start = start_time
    
    while current_start < end_time:
        # Simple rate limiting: sleep to respect per second limit
        time.sleep(1 / requests_per_second)
        
        url = f"{BINANCE_BASE_URL}/klines"
        params = {
            "symbol": symbol,
            "interval": interval,
            "startTime": int(current_start.timestamp() * 1000),
            "limit": 1000
        }
        response = requests.get(url, params=params)
        if response.status_code == 200:
            data = response.json()
            if not data:
                break  # No more data
            df_chunk = pd.DataFrame(data, columns=["open_time", "open", "high", "low", "close", "volume", "close_time", "quote_volume", "trades", "taker_base", "taker_quote", "ignore"])
            df_chunk["time"] = pd.to_datetime(df_chunk["open_time"], unit='ms')
            # Convert numeric columns to float
            numeric_cols = ["open", "high", "low", "close", "volume", "quote_volume", "trades"]
            df_chunk[numeric_cols] = df_chunk[numeric_cols].astype(float)
            all_data.append(df_chunk[["time", "open", "high", "low", "close", "volume", "quote_volume", "trades"]].rename(columns={"close": "price"}))
            # Update current_start to the next timestamp after the last one
            last_time = df_chunk["time"].max()
            current_start = last_time + timedelta(milliseconds=1)
        else:
            raise Exception(f"Failed to fetch data: {response.status_code} - {response.text}")
    
    if all_data:
        full_df = pd.concat(all_data, ignore_index=True)
        # Remove duplicates if any
        full_df = full_df.drop_duplicates(subset='time').sort_values('time').reset_index(drop=True)
        return full_df
    else:
        return pd.DataFrame(columns=["time", "open", "high", "low", "price", "volume", "quote_volume", "trades"])
