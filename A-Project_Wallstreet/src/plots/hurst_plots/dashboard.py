# dashboard.py - Hurst dashboard combining heatmap and macro trend band

import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
from .heatmap import plot_hurst_regime_heatmap
from .encoding import macro_strength_color
from .config import DEFAULT_FIG_WIDTH, DEFAULT_FIG_HEIGHT

def plot_hurst_dashboard(df: pd.DataFrame, title: str = "", base_timeframe: str = "h4") -> go.Figure:
    """Create dashboard with Hurst regime heatmap and macro trend band."""
    # Create subplots: heatmap on top, band below
    fig = make_subplots(
        rows=2, cols=1,
        shared_xaxes=True,
        vertical_spacing=0.05,
        subplot_titles=("Hurst Regime Heatmap", "Macro Trend Strength"),
        row_heights=[0.8, 0.2]
    )
    
    # Add heatmap
    heatmap_fig = plot_hurst_regime_heatmap(df, "")
    for trace in heatmap_fig.data:
        fig.add_trace(trace, row=1, col=1)
    
    # Add macro trend band
    colors = macro_strength_color(df['macro_trend_strength'])
    fig.add_trace(go.Scatter(
        x=df.index,
        y=[0] * len(df),
        mode='markers',
        marker=dict(color=colors, size=8, symbol='square'),
        showlegend=False,
        hovertemplate='Time: %{x}<br>Macro Strength: %{text}<extra></extra>',
        text=df['macro_trend_strength']
    ), row=2, col=1)
    
    # Add pullback markers if filter exists
    if 'filter_pullback_fractal' in df.columns:
        pullback_times = df[df['filter_pullback_fractal'] == True].index
        if not pullback_times.empty:
            fig.add_trace(go.Scatter(
                x=pullback_times,
                y=[0] * len(pullback_times),
                mode='markers',
                marker=dict(color='blue', size=10, symbol='triangle-down'),
                name='Pullback Opportunity',
                showlegend=True
            ), row=2, col=1)
    
    fig.update_layout(
        title=title or f"Hurst Dashboard ({base_timeframe.upper()} base)",
        width=DEFAULT_FIG_WIDTH,
        height=DEFAULT_FIG_HEIGHT + 100,
        xaxis2_title="Time"
    )
    
    # Hide y-axis for band
    fig.update_yaxes(showticklabels=False, row=2, col=1)
    
    return fig