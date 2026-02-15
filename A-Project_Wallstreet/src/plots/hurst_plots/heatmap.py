# heatmap.py - Hurst regime heatmap plotting

import plotly.graph_objects as go
import pandas as pd
from .data_utils import available_timeframes, build_regime_pivot
from .encoding import encode_regime_values, regime_colorscale
from .config import DEFAULT_FIG_WIDTH, DEFAULT_FIG_HEIGHT

def plot_hurst_regime_heatmap(df: pd.DataFrame, title: str = "") -> go.Figure:
    """Plot Hurst regime heatmap with timeframes on y-axis, time on x-axis."""
    tfs = available_timeframes(df)
    regime_df = build_regime_pivot(df)
    encoded_df = encode_regime_values(regime_df)
    
    # Prepare hover text
    hover_text = []
    for tf in tfs:
        row_hover = []
        for time_idx in encoded_df.columns:
            row = df.loc[[time_idx]]
            if not row.empty:
                r = row.iloc[0]
                hover = f"Time: {time_idx}<br>Timeframe: {tf}<br>Regime: {r.get(f'regime_{tf}', 'N/A')}<br>Hurst: {r.get(f'hurst_{tf}', 'N/A'):.3f}<br>Macro Strength: {r.get('macro_trend_strength', 'N/A')}<br>Trend Robust: {r.get('filter_trend_robust', 'N/A')}<br>Pullback: {r.get('filter_pullback_fractal', 'N/A')}<br>Choppy: {r.get('filter_choppy_global', 'N/A')}"
            else:
                hover = f"Time: {time_idx}<br>Timeframe: {tf}<br>Data N/A"
            row_hover.append(hover)
        hover_text.append(row_hover)
    
    fig = go.Figure(data=go.Heatmap(
        z=encoded_df.values,
        x=encoded_df.columns,
        y=tfs,
        colorscale=regime_colorscale(),
        hoverongaps=False,
        hovertemplate='%{text}<extra></extra>',
        text=hover_text
    ))
    
    fig.update_layout(
        title=title,
        xaxis_title="Time",
        yaxis_title="Timeframe",
        width=DEFAULT_FIG_WIDTH,
        height=DEFAULT_FIG_HEIGHT
    )
    return fig

def plot_macro_trend_band(df: pd.DataFrame, title: str = "") -> go.Figure:
    """Plot macro trend strength as a color band over time."""
    from .encoding import macro_strength_color
    colors = macro_strength_color(df['macro_trend_strength'])
    
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df['time'],
        y=[0] * len(df),
        mode='markers',
        marker=dict(color=colors, size=10, symbol='square'),
        hovertemplate='Time: %{x}<br>Macro Strength: %{text}<extra></extra>',
        text=df['macro_trend_strength']
    ))
    
    fig.update_layout(
        title=title or "Macro Trend Strength Band",
        xaxis_title="Time",
        yaxis=dict(showticklabels=False),
        width=DEFAULT_FIG_WIDTH,
        height=200
    )
    return fig