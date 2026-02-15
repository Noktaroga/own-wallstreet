"""
Data Pipeline Module
Orchestrates data collection and processing.
"""

import logging
import os
from typing import List, Optional
from ..strategies.hurst_exponent import process_fractal_analysis
from . import *
from .processors import orchestrate_multifractal_regime_matrix

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def run_full_pipeline(symbols: Optional[List[str]] = None, months_back: int = 24):
    """Run complete data pipeline for given symbols."""
    if symbols is None:
        symbols = load_crypto_pairs()
    
    logger.info(f"Starting pipeline for {len(symbols)} symbols: {symbols}")
    
    for symbol in symbols:
        logger.info(f"Processing symbol: {symbol}")
        
        try:
            # Load timeframes from config
            timeframes = load_timeframes()
            
            # For each timeframe, fetch prices
            for tf_name, (tf_interval, resample_freq) in timeframes.items():
                logger.info(f"Fetching {symbol} {tf_name} ({tf_interval})")
                
                try:
                    prices = fetch_binance_prices(symbol, months_back, tf_interval)
                    logger.info(f"Fetched {len(prices)} records for {symbol} {tf_name}")
                    
                    # Save in history/{symbol}/{tf}/
                    save_to_csv(prices, f"{symbol.lower()}_prices_{tf_name}.csv", f"pairs/crypto/binance/history/{symbol.upper()}/{tf_name}")
                    logger.info(f"Saved {symbol} {tf_name} data")
                    
                    # Process fractal analysis
                    try:
                        processed_df = process_fractal_analysis(prices, price_col='price', timeframe=tf_name)
                        save_to_csv(processed_df, f"{symbol.lower()}_features_{tf_name}.csv", f"pairs/crypto/binance/processed/{symbol.upper()}/{tf_name}")
                        logger.info(f"Processed and saved features for {symbol} {tf_name}")
                    except Exception as e:
                        logger.error(f"Error processing features for {symbol} {tf_name}: {e}")
                    
                except Exception as e:
                    logger.error(f"Error processing {symbol} {tf_name}: {e}")
                    continue
            
            # Generate regime matrices for all base timeframes
            base_timeframes = ['m1', 'h2', 'h4', 'd1', 's1']
            for base_tf in base_timeframes:
                try:
                    regime_matrix = orchestrate_multifractal_regime_matrix(
                        base_path=os.getcwd(),
                        symbol=symbol,
                        timeframes=list(timeframes.keys()),
                        base_timeframe=base_tf
                    )
                    logger.info(f"Generated regime matrix for {symbol} {base_tf}")
                except Exception as e:
                    logger.error(f"Error generating regime matrix for {symbol} {base_tf}: {e}")
            
            logger.info(f"Completed processing for {symbol}")
            
        except Exception as e:
            logger.error(f"Error processing symbol {symbol}: {e}")
            continue
    
    logger.info("Pipeline execution completed")
