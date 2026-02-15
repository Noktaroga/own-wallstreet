import pandas as pd

def process_trades_and_prices(trades_df: pd.DataFrame, prices_df: pd.DataFrame) -> pd.DataFrame:
    """Merge and process trades with prices for PNL."""
    if trades_df.empty or prices_df.empty:
        return pd.concat([trades_df, prices_df], ignore_index=True)
    
    # Add date columns for merging
    trades_df = trades_df.copy()
    prices_df = prices_df.copy()
    trades_df['date'] = trades_df['time'].dt.date
    prices_df['date'] = prices_df['time'].dt.date
    
    # Merge on date
    merged = trades_df.merge(prices_df[['date', 'price']], on="date", how="left", suffixes=('_trade', '_price'))
    # Simplified PNL: assuming all trades are buys, PNL vs daily close
    merged["pnl"] = merged["quantity"] * (merged["price"] - merged["price_trade"])
    return merged