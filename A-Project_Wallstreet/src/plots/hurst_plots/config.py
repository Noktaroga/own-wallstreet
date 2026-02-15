# config.py - Configuration constants for Hurst plots

TIMEFRAMES = ["s1", "d1", "h4", "h2", "m1"]

REGIME_COLORS = {
    "tendencial": "#2ca02c",      # green
    "mean_reverting": "#d62728",  # red
    "neutro": "#ff7f0e",          # orange
    "unknown": "#7f7f7f"          # gray
}

MACRO_STRENGTH_COLORS = {
    "strong_trend": "#006400",  # dark green
    "weak_trend": "#32CD32",    # light green
    "choppy": "#808080",        # gray
    "unknown": "#d3d3d3"        # light gray
}

# Default figure sizes
DEFAULT_FIG_WIDTH = 1000
DEFAULT_FIG_HEIGHT = 600