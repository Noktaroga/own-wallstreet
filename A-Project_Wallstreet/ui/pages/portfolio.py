import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from src.api.binance_client import BinanceClient
import numpy as np


# ──────────────────────────────────────────────
#  MOCK DATA (fallback cuando no hay conexión)
# ──────────────────────────────────────────────

def _mock_wallet_balances():
    return pd.DataFrame([
        {"Asset": "BTC", "Spot Free": 0.08, "Spot Locked": 0.02, "Earn Flexible": 0.3, "Earn Locked": 0.1, "Funding": 0.0, "Total": 0.5, "Available": 0.38, "Blocked": 0.12, "Price (USDT)": 45000.0, "Value (USDT)": 22500.0},
        {"Asset": "ETH", "Spot Free": 0.8, "Spot Locked": 0.0, "Earn Flexible": 3.5, "Earn Locked": 0.5, "Funding": 0.2, "Total": 5.0, "Available": 4.3, "Blocked": 0.5, "Price (USDT)": 3000.0, "Value (USDT)": 15000.0},
        {"Asset": "SOL", "Spot Free": 10.0, "Spot Locked": 0.0, "Earn Flexible": 5.0, "Earn Locked": 0.0, "Funding": 0.0, "Total": 15.0, "Available": 15.0, "Blocked": 0.0, "Price (USDT)": 150.0, "Value (USDT)": 2250.0},
        {"Asset": "USDT", "Spot Free": 2000.0, "Spot Locked": 0.0, "Earn Flexible": 3000.0, "Earn Locked": 0.0, "Funding": 0.0, "Total": 5000.0, "Available": 5000.0, "Blocked": 0.0, "Price (USDT)": 1.0, "Value (USDT)": 5000.0},
    ])


def _mock_balance_summary():
    return {
        'total_usdt': 44750.0,
        'available_usdt': 37850.0,
        'blocked_usdt': 6900.0,
        'spot_free_usdt': 6610.0,
        'spot_locked_usdt': 900.0,
        'earn_flex_usdt': 27100.0,
        'earn_locked_usdt': 6000.0,
        'funding_usdt': 600.0,
        'num_assets': 4,
        'breakdown': _mock_wallet_balances(),
    }


def _mock_snapshot():
    return pd.DataFrame([
        {"Asset": "BTC", "Total": 0.5, "Spot": 0.1, "Locked": 0.12, "Earn": 0.4, "Spot Free": 0.08, "Spot Locked": 0.02, "Earn Flexible": 0.3, "Earn Locked": 0.1, "Funding": 0.0, "Available": 0.38, "Blocked": 0.12, "Price": 45000.0, "Value (USDT)": 22500.0, "Entry Price": 40000.0, "PnL %": 12.5},
        {"Asset": "ETH", "Total": 5.0, "Spot": 0.8, "Locked": 0.5, "Earn": 4.0, "Spot Free": 0.8, "Spot Locked": 0.0, "Earn Flexible": 3.5, "Earn Locked": 0.5, "Funding": 0.2, "Available": 4.3, "Blocked": 0.5, "Price": 3000.0, "Value (USDT)": 15000.0, "Entry Price": 3200.0, "PnL %": -6.25},
        {"Asset": "SOL", "Total": 15.0, "Spot": 10.0, "Locked": 0.0, "Earn": 5.0, "Spot Free": 10.0, "Spot Locked": 0.0, "Earn Flexible": 5.0, "Earn Locked": 0.0, "Funding": 0.0, "Available": 15.0, "Blocked": 0.0, "Price": 150.0, "Value (USDT)": 2250.0, "Entry Price": 120.0, "PnL %": 25.0},
        {"Asset": "USDT", "Total": 5000.0, "Spot": 2000.0, "Locked": 0.0, "Earn": 3000.0, "Spot Free": 2000.0, "Spot Locked": 0.0, "Earn Flexible": 3000.0, "Earn Locked": 0.0, "Funding": 0.0, "Available": 5000.0, "Blocked": 0.0, "Price": 1.0, "Value (USDT)": 5000.0, "Entry Price": 1.0, "PnL %": 0.0},
    ])


def _mock_orders_history():
    dates = pd.date_range(end=pd.Timestamp.now(), periods=15, freq='5D')
    return pd.DataFrame([
        {"time": dates[14], "symbol": "BTCUSDT", "baseAsset": "BTC", "quoteAsset": "USDT", "side": "BUY", "type": "LIMIT", "status": "FILLED", "price": 43000.0, "origQty": 0.1, "executedQty": 0.1, "cummulativeQuoteQty": 4300.0},
        {"time": dates[13], "symbol": "ETHUSDT", "baseAsset": "ETH", "quoteAsset": "USDT", "side": "BUY", "type": "MARKET", "status": "FILLED", "price": 3200.0, "origQty": 2.0, "executedQty": 2.0, "cummulativeQuoteQty": 6400.0},
        {"time": dates[12], "symbol": "BTCUSDT", "baseAsset": "BTC", "quoteAsset": "USDT", "side": "BUY", "type": "LIMIT", "status": "FILLED", "price": 41000.0, "origQty": 0.2, "executedQty": 0.2, "cummulativeQuoteQty": 8200.0},
        {"time": dates[11], "symbol": "SOLUSDT", "baseAsset": "SOL", "quoteAsset": "USDT", "side": "BUY", "type": "MARKET", "status": "FILLED", "price": 120.0, "origQty": 15.0, "executedQty": 15.0, "cummulativeQuoteQty": 1800.0},
        {"time": dates[10], "symbol": "ETHUSDT", "baseAsset": "ETH", "quoteAsset": "USDT", "side": "BUY", "type": "LIMIT", "status": "FILLED", "price": 2800.0, "origQty": 3.0, "executedQty": 3.0, "cummulativeQuoteQty": 8400.0},
        {"time": dates[9], "symbol": "BTCUSDT", "baseAsset": "BTC", "quoteAsset": "USDT", "side": "SELL", "type": "LIMIT", "status": "FILLED", "price": 47000.0, "origQty": 0.05, "executedQty": 0.05, "cummulativeQuoteQty": 2350.0},
        {"time": dates[8], "symbol": "ETHUSDT", "baseAsset": "ETH", "quoteAsset": "USDT", "side": "BUY", "type": "LIMIT", "status": "CANCELED", "price": 2500.0, "origQty": 1.0, "executedQty": 0.0, "cummulativeQuoteQty": 0.0},
        {"time": dates[7], "symbol": "BTCUSDT", "baseAsset": "BTC", "quoteAsset": "USDT", "side": "BUY", "type": "LIMIT", "status": "FILLED", "price": 42500.0, "origQty": 0.15, "executedQty": 0.15, "cummulativeQuoteQty": 6375.0},
        {"time": dates[6], "symbol": "BTCUSDT", "baseAsset": "BTC", "quoteAsset": "USDT", "side": "BUY", "type": "STOP_LOSS_LIMIT", "status": "EXPIRED", "price": 38000.0, "origQty": 0.3, "executedQty": 0.0, "cummulativeQuoteQty": 0.0},
        {"time": dates[5], "symbol": "SOLUSDT", "baseAsset": "SOL", "quoteAsset": "USDT", "side": "BUY", "type": "MARKET", "status": "FILLED", "price": 100.0, "origQty": 5.0, "executedQty": 5.0, "cummulativeQuoteQty": 500.0},
        {"time": dates[4], "symbol": "ETHUSDT", "baseAsset": "ETH", "quoteAsset": "USDT", "side": "BUY", "type": "LIMIT", "status": "FILLED", "price": 3100.0, "origQty": 1.0, "executedQty": 1.0, "cummulativeQuoteQty": 3100.0},
        {"time": dates[3], "symbol": "BTCUSDT", "baseAsset": "BTC", "quoteAsset": "USDT", "side": "BUY", "type": "LIMIT", "status": "NEW", "price": 39000.0, "origQty": 0.1, "executedQty": 0.0, "cummulativeQuoteQty": 0.0},
        {"time": dates[2], "symbol": "BTCUSDT", "baseAsset": "BTC", "quoteAsset": "USDT", "side": "BUY", "type": "LIMIT", "status": "FILLED", "price": 44000.0, "origQty": 0.05, "executedQty": 0.05, "cummulativeQuoteQty": 2200.0},
        {"time": dates[1], "symbol": "ETHUSDT", "baseAsset": "ETH", "quoteAsset": "USDT", "side": "SELL", "type": "MARKET", "status": "FILLED", "price": 3300.0, "origQty": 1.0, "executedQty": 1.0, "cummulativeQuoteQty": 3300.0},
        {"time": dates[0], "symbol": "SOLUSDT", "baseAsset": "SOL", "quoteAsset": "USDT", "side": "BUY", "type": "LIMIT", "status": "PARTIALLY_FILLED", "price": 140.0, "origQty": 10.0, "executedQty": 3.0, "cummulativeQuoteQty": 420.0},
    ])


def _mock_trade_history():
    dates = pd.date_range(end=pd.Timestamp.now(), periods=6, freq='10D')
    return pd.DataFrame([
        {"time": dates[5], "symbol": "BTCUSDT", "baseAsset": "BTC", "side": "BUY", "price": 43000.0, "Active Amount": 0.1, "qty": 0.1, "quoteQty": 4300.0, "Current Price": 45000.0, "Diff % (ROI)": 4.65, "Wallet Location": "Spot Free: 0.080000 | Spot Locked: 0.020000 | Earn Flex: 0.300000 | Earn Lock: 0.100000"},
        {"time": dates[4], "symbol": "BTCUSDT", "baseAsset": "BTC", "side": "BUY", "price": 41000.0, "Active Amount": 0.2, "qty": 0.2, "quoteQty": 8200.0, "Current Price": 45000.0, "Diff % (ROI)": 9.76, "Wallet Location": "Spot Free: 0.080000 | Spot Locked: 0.020000 | Earn Flex: 0.300000 | Earn Lock: 0.100000"},
        {"time": dates[3], "symbol": "ETHUSDT", "baseAsset": "ETH", "side": "BUY", "price": 3200.0, "Active Amount": 2.0, "qty": 2.0, "quoteQty": 6400.0, "Current Price": 3000.0, "Diff % (ROI)": -6.25, "Wallet Location": "Spot Free: 0.800000 | Earn Flex: 3.500000 | Earn Lock: 0.500000 | Funding: 0.200000"},
        {"time": dates[2], "symbol": "ETHUSDT", "baseAsset": "ETH", "side": "BUY", "price": 2800.0, "Active Amount": 3.0, "qty": 3.0, "quoteQty": 8400.0, "Current Price": 3000.0, "Diff % (ROI)": 7.14, "Wallet Location": "Spot Free: 0.800000 | Earn Flex: 3.500000 | Earn Lock: 0.500000 | Funding: 0.200000"},
        {"time": dates[1], "symbol": "SOLUSDT", "baseAsset": "SOL", "side": "BUY", "price": 120.0, "Active Amount": 15.0, "qty": 15.0, "quoteQty": 1800.0, "Current Price": 150.0, "Diff % (ROI)": 25.0, "Wallet Location": "Spot Free: 10.000000 | Earn Flex: 5.000000"},
    ])


# ──────────────────────────────────────────────
#  HELPER FUNCTIONS
# ──────────────────────────────────────────────

def _color_pnl(val):
    """Colorea valores PnL: verde positivo, rojo negativo."""
    if isinstance(val, (int, float)):
        color = '#00c853' if val > 0 else '#ff1744' if val < 0 else '#ffffff'
        return f'color: {color}'
    return ''


def _color_status(val):
    """Colorea el estado de las órdenes."""
    colors = {
        'FILLED': '#00c853',
        'NEW': '#2196f3',
        'PARTIALLY_FILLED': '#ff9800',
        'CANCELED': '#9e9e9e',
        'EXPIRED': '#9e9e9e',
        'REJECTED': '#ff1744',
    }
    color = colors.get(str(val).upper(), '#ffffff')
    return f'color: {color}; font-weight: bold'


def _color_side(val):
    """Colorea BUY/SELL."""
    if str(val).upper() == 'BUY':
        return 'color: #00c853; font-weight: bold'
    elif str(val).upper() == 'SELL':
        return 'color: #ff1744; font-weight: bold'
    return ''


# ──────────────────────────────────────────────
#  TAB 1: RESUMEN DE BALANCE
# ──────────────────────────────────────────────

def _render_tab_balance_summary(summary, wallet_df, is_demo):
    """Tab 1: Resumen general del balance — Total vs Disponible vs Bloqueado."""

    if is_demo:
        st.warning("⚠️ Usando DATOS DE DEMO. Conecta tus API keys de Binance para datos reales.")

    # ── KPIs Principales ──
    st.markdown("### 💰 Balance General")

    kpi1, kpi2, kpi3, kpi4 = st.columns(4)
    with kpi1:
        st.metric("Balance Total", f"${summary['total_usdt']:,.2f}")
    with kpi2:
        st.metric(
            "Disponible",
            f"${summary['available_usdt']:,.2f}",
            delta=f"{(summary['available_usdt'] / max(summary['total_usdt'], 1)) * 100:.1f}% del total"
        )
    with kpi3:
        st.metric(
            "Bloqueado",
            f"${summary['blocked_usdt']:,.2f}",
            delta=f"{(summary['blocked_usdt'] / max(summary['total_usdt'], 1)) * 100:.1f}% del total",
            delta_color="inverse"
        )
    with kpi4:
        st.metric("Activos Distintos", summary['num_assets'])

    st.markdown("---")

    # ── Desglose por Wallet ──
    st.markdown("### 🏦 Desglose por Tipo de Cartera")

    col_wallets, col_chart = st.columns([3, 2])

    with col_wallets:
        wallet_types = pd.DataFrame([
            {"Cartera": "🟢 Spot (Disponible)", "Valor (USDT)": summary['spot_free_usdt'], "Descripción": "Fondos libres en Spot, listos para operar o retirar"},
            {"Cartera": "🔒 Spot (Bloqueado)", "Valor (USDT)": summary['spot_locked_usdt'], "Descripción": "En órdenes abiertas o pendientes de liquidación"},
            {"Cartera": "📈 Earn Flexible", "Valor (USDT)": summary['earn_flex_usdt'], "Descripción": "Generando intereses, retirable en cualquier momento"},
            {"Cartera": "⏳ Earn Locked", "Valor (USDT)": summary['earn_locked_usdt'], "Descripción": "Bloqueado en staking con período fijo"},
            {"Cartera": "💼 Funding", "Valor (USDT)": summary['funding_usdt'], "Descripción": "Wallet de financiación (P2P, pagos, etc.)"},
        ])

        st.dataframe(
            wallet_types.style
            .format({"Valor (USDT)": "${:,.2f}"})
            .bar(subset=["Valor (USDT)"], color='#1f77b4', vmin=0),
            hide_index=True,
            use_container_width=True,
        )

    with col_chart:
        chart_data = wallet_types[wallet_types['Valor (USDT)'] > 0].copy()
        if not chart_data.empty:
            fig_wallet = px.pie(
                chart_data,
                values='Valor (USDT)',
                names='Cartera',
                title='Distribución por Wallet',
                hole=0.45,
                color_discrete_sequence=px.colors.qualitative.Set2,
            )
            fig_wallet.update_traces(textposition='inside', textinfo='percent+label')
            fig_wallet.update_layout(
                showlegend=False,
                margin=dict(t=40, b=10, l=10, r=10),
                height=350,
            )
            st.plotly_chart(fig_wallet, use_container_width=True)

    st.markdown("---")

    # ── Balance Total vs Disponible por Activo ──
    st.markdown("### 📊 Saldo Total vs Disponible por Activo")

    if not wallet_df.empty:
        # Crear columnas en USDT para la comparación
        comparison_df = wallet_df.copy()
        comparison_df['Total (USDT)'] = comparison_df['Total'] * comparison_df['Price (USDT)']
        comparison_df['Disponible (USDT)'] = comparison_df['Available'] * comparison_df['Price (USDT)']
        comparison_df['Bloqueado (USDT)'] = comparison_df['Blocked'] * comparison_df['Price (USDT)']

        # Filtrar solo activos con valor > $1
        comparison_df = comparison_df[comparison_df['Total (USDT)'] > 1].copy()

        if not comparison_df.empty:
            fig_comparison = go.Figure()

            fig_comparison.add_trace(go.Bar(
                name='Disponible',
                x=comparison_df['Asset'],
                y=comparison_df['Disponible (USDT)'],
                marker_color='#00c853',
                text=comparison_df['Disponible (USDT)'].apply(lambda x: f'${x:,.0f}'),
                textposition='auto',
            ))

            fig_comparison.add_trace(go.Bar(
                name='Bloqueado',
                x=comparison_df['Asset'],
                y=comparison_df['Bloqueado (USDT)'],
                marker_color='#ff9800',
                text=comparison_df['Bloqueado (USDT)'].apply(lambda x: f'${x:,.0f}'),
                textposition='auto',
            ))

            fig_comparison.update_layout(
                barmode='stack',
                title='Saldo Total vs Disponible vs Bloqueado (USDT)',
                xaxis_title='Activo',
                yaxis_title='Valor (USDT)',
                height=400,
                margin=dict(t=50, b=30),
            )

            st.plotly_chart(fig_comparison, use_container_width=True)

    # ── Tabla detallada ──
    st.markdown("### 📋 Tabla Completa de Balances")

    if not wallet_df.empty:
        display_df = wallet_df[[
            'Asset', 'Spot Free', 'Spot Locked', 'Earn Flexible', 'Earn Locked',
            'Funding', 'Total', 'Available', 'Blocked', 'Price (USDT)', 'Value (USDT)'
        ]].copy()

        st.dataframe(
            display_df.style.format({
                "Spot Free": "{:.6f}",
                "Spot Locked": "{:.6f}",
                "Earn Flexible": "{:.6f}",
                "Earn Locked": "{:.6f}",
                "Funding": "{:.6f}",
                "Total": "{:.6f}",
                "Available": "{:.6f}",
                "Blocked": "{:.6f}",
                "Price (USDT)": "${:,.4f}",
                "Value (USDT)": "${:,.2f}",
            }),
            hide_index=True,
            use_container_width=True,
        )

        # Botón de descarga
        csv = display_df.to_csv(index=False).encode('utf-8')
        st.download_button(
            "📥 Descargar Balances CSV",
            csv,
            "binance_balances.csv",
            "text/csv",
            key='download-balances-csv'
        )


# ──────────────────────────────────────────────
#  TAB 2: DISTRIBUCIÓN DE ACTIVOS
# ──────────────────────────────────────────────

def _render_tab_distribution(binance_df, is_demo):
    """Tab 2: Distribución de activos con tabla principal y gráficos."""

    if is_demo:
        st.warning("⚠️ Usando DATOS DE DEMO.")

    # ── Métricas Rápidas ──
    total_usdt = binance_df['Value (USDT)'].sum()
    spot_value = 0.0
    locked_value = 0.0
    earn_value = 0.0

    if {'Spot', 'Earn', 'Price'}.issubset(binance_df.columns):
        spot_value = (binance_df['Spot'] * binance_df['Price']).sum()
        earn_value = (binance_df['Earn'] * binance_df['Price']).sum()
    if {'Locked', 'Price'}.issubset(binance_df.columns):
        locked_value = (binance_df['Locked'] * binance_df['Price']).sum()

    st.markdown("### 💎 Distribución de Activos")

    w1, w2, w3, w4 = st.columns(4)
    with w1:
        st.metric("Spot (USDT)", f"${spot_value:,.2f}")
    with w2:
        st.metric("Locked (USDT)", f"${locked_value:,.2f}")
    with w3:
        st.metric("Earn (USDT)", f"${earn_value:,.2f}")
    with w4:
        st.metric("Total (USDT)", f"${total_usdt:,.2f}")

    st.markdown("---")

    col_table, col_chart = st.columns([2, 1])

    with col_table:
        st.markdown("#### Tabla de Activos")

        display_cols = ['Asset', 'Total', 'Spot', 'Locked', 'Earn', 'Price', 'Value (USDT)', 'PnL %']
        available_cols = [c for c in display_cols if c in binance_df.columns]

        format_dict = {}
        if 'Total' in available_cols:
            format_dict['Total'] = "{:.6f}"
        if 'Spot' in available_cols:
            format_dict['Spot'] = "{:.6f}"
        if 'Locked' in available_cols:
            format_dict['Locked'] = "{:.6f}"
        if 'Earn' in available_cols:
            format_dict['Earn'] = "{:.6f}"
        if 'Price' in available_cols:
            format_dict['Price'] = "${:,.4f}"
        if 'Value (USDT)' in available_cols:
            format_dict['Value (USDT)'] = "${:,.2f}"
        if 'PnL %' in available_cols:
            format_dict['PnL %'] = "{:.2f}%"

        styled = binance_df[available_cols].style.format(format_dict)
        if 'PnL %' in available_cols:
            styled = styled.applymap(_color_pnl, subset=['PnL %'])

        st.dataframe(styled, hide_index=True, use_container_width=True)

    with col_chart:
        st.markdown("#### Allocation")
        chart_df = binance_df[binance_df['Value (USDT)'] > 0].copy()
        if not chart_df.empty:
            fig_pie = px.pie(
                chart_df,
                values='Value (USDT)',
                names='Asset',
                hole=0.4,
                color_discrete_sequence=px.colors.qualitative.Vivid,
            )
            fig_pie.update_traces(textposition='inside', textinfo='percent+label')
            fig_pie.update_layout(
                showlegend=True,
                margin=dict(t=10, b=10, l=10, r=10),
                height=400,
            )
            st.plotly_chart(fig_pie, use_container_width=True)

    # ── Desglose detallado (expandible) ──
    with st.expander("🔍 Ver desglose detallado por wallet (Spot Free / Locked / Earn Flex / Earn Locked / Funding)"):
        detail_cols = [
            'Asset', 'Spot Free', 'Spot Locked', 'Earn Flexible', 'Earn Locked',
            'Funding', 'Available', 'Blocked', 'Price', 'Value (USDT)'
        ]
        detail_available = [c for c in detail_cols if c in binance_df.columns]
        if detail_available:
            detail_format = {}
            for c in detail_available:
                if c in ('Price',):
                    detail_format[c] = "${:,.4f}"
                elif c in ('Value (USDT)',):
                    detail_format[c] = "${:,.2f}"
                elif c != 'Asset':
                    detail_format[c] = "{:.6f}"

            st.dataframe(
                binance_df[detail_available].style.format(detail_format),
                hide_index=True,
                use_container_width=True,
            )


# ──────────────────────────────────────────────
#  TAB 3: HISTORIAL DE ÓRDENES (12 meses)
# ──────────────────────────────────────────────

def _render_tab_orders_history(binance, is_demo):
    """Tab 3: Todas las órdenes realizadas en los últimos 12 meses."""

    st.markdown("### 📜 Historial de Órdenes — Últimos 12 Meses")
    st.caption("Incluye órdenes FILLED, CANCELED, NEW, EXPIRED y PARTIALLY_FILLED para todas tus criptomonedas.")

    if is_demo:
        st.warning("⚠️ Usando DATOS DE DEMO.")
        orders_df = _mock_orders_history()
    else:
        with st.spinner("Obteniendo historial de órdenes para todos los pares (esto puede tardar unos segundos)..."):
            orders_df = binance.get_orders_history(months=12)

    if orders_df.empty:
        st.info("No se encontraron órdenes en los últimos 12 meses.")
        return

    # ── Filtros ──
    st.markdown("#### 🔎 Filtros")
    col_f1, col_f2, col_f3, col_f4 = st.columns(4)

    filtered_df = orders_df.copy()

    with col_f1:
        if 'baseAsset' in orders_df.columns:
            all_assets = ['TODOS'] + sorted(orders_df['baseAsset'].unique().tolist())
            selected_asset = st.selectbox("Criptomoneda:", all_assets, key='orders_filter_asset')
            if selected_asset != 'TODOS':
                filtered_df = filtered_df[filtered_df['baseAsset'] == selected_asset]

    with col_f2:
        if 'side' in orders_df.columns:
            all_sides = ['TODOS', 'BUY', 'SELL']
            selected_side = st.selectbox("Tipo:", all_sides, key='orders_filter_side')
            if selected_side != 'TODOS':
                filtered_df = filtered_df[filtered_df['side'] == selected_side]

    with col_f3:
        if 'status' in orders_df.columns:
            all_statuses = ['TODOS'] + sorted(orders_df['status'].unique().tolist())
            selected_status = st.selectbox("Estado:", all_statuses, key='orders_filter_status')
            if selected_status != 'TODOS':
                filtered_df = filtered_df[filtered_df['status'] == selected_status]

    with col_f4:
        if 'type' in orders_df.columns:
            all_types = ['TODOS'] + sorted(orders_df['type'].unique().tolist())
            selected_type = st.selectbox("Tipo Orden:", all_types, key='orders_filter_type')
            if selected_type != 'TODOS':
                filtered_df = filtered_df[filtered_df['type'] == selected_type]

    # ── Métricas del filtro ──
    st.markdown("---")
    m1, m2, m3, m4, m5 = st.columns(5)

    with m1:
        st.metric("Total Órdenes", len(filtered_df))
    with m2:
        filled_count = len(filtered_df[filtered_df['status'] == 'FILLED']) if 'status' in filtered_df.columns else 0
        st.metric("Ejecutadas (FILLED)", filled_count)
    with m3:
        canceled_count = len(filtered_df[filtered_df['status'] == 'CANCELED']) if 'status' in filtered_df.columns else 0
        st.metric("Canceladas", canceled_count)
    with m4:
        buy_count = len(filtered_df[filtered_df['side'] == 'BUY']) if 'side' in filtered_df.columns else 0
        st.metric("Compras (BUY)", buy_count)
    with m5:
        sell_count = len(filtered_df[filtered_df['side'] == 'SELL']) if 'side' in filtered_df.columns else 0
        st.metric("Ventas (SELL)", sell_count)

    # ── Volumen total de las ejecutadas ──
    if 'cummulativeQuoteQty' in filtered_df.columns and 'status' in filtered_df.columns:
        filled_orders = filtered_df[filtered_df['status'] == 'FILLED']
        total_volume = filled_orders['cummulativeQuoteQty'].sum()
        st.info(f"📊 Volumen total ejecutado (FILLED): **${total_volume:,.2f} USDT**")

    # ── Tabla de Órdenes ──
    st.markdown("#### 📋 Detalle de Órdenes")

    display_cols = [
        'time', 'symbol', 'baseAsset', 'side', 'type', 'status',
        'price', 'origQty', 'executedQty', 'cummulativeQuoteQty'
    ]
    available_cols = [c for c in display_cols if c in filtered_df.columns]

    format_dict = {}
    if 'price' in available_cols:
        format_dict['price'] = "${:,.4f}"
    if 'origQty' in available_cols:
        format_dict['origQty'] = "{:.6f}"
    if 'executedQty' in available_cols:
        format_dict['executedQty'] = "{:.6f}"
    if 'cummulativeQuoteQty' in available_cols:
        format_dict['cummulativeQuoteQty'] = "${:,.2f}"

    styled = filtered_df[available_cols].style.format(format_dict)
    if 'side' in available_cols:
        styled = styled.applymap(_color_side, subset=['side'])
    if 'status' in available_cols:
        styled = styled.applymap(_color_status, subset=['status'])

    st.dataframe(
        styled,
        column_config={
            "time": st.column_config.DatetimeColumn("Fecha/Hora", format="D MMM YYYY, h:mm a"),
            "symbol": "Par",
            "baseAsset": "Cripto",
            "side": "Lado",
            "type": "Tipo Orden",
            "status": "Estado",
            "price": st.column_config.NumberColumn("Precio", format="$%.4f"),
            "origQty": st.column_config.NumberColumn("Cantidad Orig.", format="%.6f"),
            "executedQty": st.column_config.NumberColumn("Cantidad Ejec.", format="%.6f"),
            "cummulativeQuoteQty": st.column_config.NumberColumn("Total (Quote)", format="$%.2f"),
        },
        hide_index=True,
        use_container_width=True,
    )

    # ── Gráfico: Órdenes por mes ──
    if 'time' in filtered_df.columns:
        st.markdown("#### 📈 Órdenes por Mes")
        orders_by_month = filtered_df.copy()
        orders_by_month['month'] = orders_by_month['time'].dt.to_period('M').astype(str)

        if 'side' in orders_by_month.columns:
            monthly_counts = orders_by_month.groupby(['month', 'side']).size().reset_index(name='count')
            fig_monthly = px.bar(
                monthly_counts,
                x='month',
                y='count',
                color='side',
                barmode='group',
                title='Actividad de Trading por Mes',
                color_discrete_map={'BUY': '#00c853', 'SELL': '#ff1744'},
            )
        else:
            monthly_counts = orders_by_month.groupby('month').size().reset_index(name='count')
            fig_monthly = px.bar(monthly_counts, x='month', y='count', title='Órdenes por Mes')

        fig_monthly.update_layout(
            xaxis_title='Mes',
            yaxis_title='Número de Órdenes',
            height=350,
            margin=dict(t=50, b=30),
        )
        st.plotly_chart(fig_monthly, use_container_width=True)

    # ── Descarga ──
    csv = filtered_df.to_csv(index=False).encode('utf-8')
    st.download_button(
        "📥 Descargar Historial de Órdenes CSV",
        csv,
        "orders_history_12m.csv",
        "text/csv",
        key='download-orders-csv'
    )


# ──────────────────────────────────────────────
#  TAB 4: TRADES ACTIVOS
# ──────────────────────────────────────────────

def _render_tab_active_trades(binance, is_demo):
    """Tab 4: Trades activos atribuidos al balance actual (LIFO)."""

    st.markdown("### 🎯 Trades Activos (Órdenes de Entrada de tus Holdings)")
    st.caption("Análisis LIFO: Identifica cuáles órdenes de compra conforman tu balance actual.")

    if is_demo:
        st.warning("⚠️ Usando DATOS DE DEMO.")
        history_df = _mock_trade_history()
    else:
        with st.spinner("Analizando trades activos para tus balances actuales (últimos 3 años)..."):
            history_df = binance.get_trade_history(months=12)

    if history_df.empty:
        st.info("No se encontraron trades activos (con balance remanente) en los últimos 12 meses.")
        return

    # ── Filtros ──
    col_f1, col_f2 = st.columns(2)
    filtered_df = history_df.copy()

    if 'baseAsset' in history_df.columns:
        with col_f1:
            all_assets = ['TODOS'] + sorted(history_df['baseAsset'].unique().tolist())
            selected_asset = st.selectbox("Filtrar por Criptomoneda:", all_assets, key='active_filter_asset')
            if selected_asset != 'TODOS':
                filtered_df = filtered_df[filtered_df['baseAsset'] == selected_asset]

                if 'Active Amount' in filtered_df.columns:
                    total_active = filtered_df['Active Amount'].sum()
                    st.info(f"Total activo rastreado de **{selected_asset}**: `{total_active:.6f}` (distribuido en Spot/Earn)")

    # ── Métricas ──
    if 'Diff % (ROI)' in filtered_df.columns and 'Active Amount' in filtered_df.columns and 'price' in filtered_df.columns:
        # PnL ponderado
        filtered_df['invested'] = filtered_df['Active Amount'] * filtered_df['price']
        total_invested = filtered_df['invested'].sum()
        if 'Current Price' in filtered_df.columns:
            filtered_df['current_value'] = filtered_df['Active Amount'] * filtered_df['Current Price']
            total_current = filtered_df['current_value'].sum()
            total_pnl_pct = ((total_current - total_invested) / max(total_invested, 1)) * 100
            total_pnl_abs = total_current - total_invested

            pm1, pm2, pm3, pm4 = st.columns(4)
            with pm1:
                st.metric("Trades Activos", len(filtered_df))
            with pm2:
                st.metric("Invertido", f"${total_invested:,.2f}")
            with pm3:
                st.metric("Valor Actual", f"${total_current:,.2f}")
            with pm4:
                st.metric(
                    "PnL Total",
                    f"${total_pnl_abs:,.2f}",
                    delta=f"{total_pnl_pct:+.2f}%"
                )

            # Limpiar columnas temporales del display
            filtered_df = filtered_df.drop(columns=['invested', 'current_value'], errors='ignore')

    st.markdown("---")

    # ── Tabla ──
    desired_cols = ['time', 'symbol', 'side', 'price', 'Active Amount', 'Current Price', 'Diff % (ROI)', 'Wallet Location']
    final_cols = [c for c in desired_cols if c in filtered_df.columns]

    st.dataframe(
        filtered_df[final_cols],
        column_config={
            "time": st.column_config.DatetimeColumn("Fecha/Hora", format="D MMM YYYY, h:mm a"),
            "symbol": "Par",
            "side": "Tipo",
            "price": st.column_config.NumberColumn("Precio Entrada", format="$%.4f"),
            "Active Amount": st.column_config.NumberColumn("Cantidad Activa", format="%.6f"),
            "Current Price": st.column_config.NumberColumn("Precio Actual", format="$%.4f"),
            "Diff % (ROI)": st.column_config.NumberColumn("ROI (%)", format="%.2f%%"),
            "Wallet Location": "Ubicación",
        },
        hide_index=True,
        use_container_width=True,
    )

    # ── Gráfico ROI por trade ──
    if 'Diff % (ROI)' in filtered_df.columns and 'symbol' in filtered_df.columns:
        st.markdown("#### 📊 ROI por Trade Activo")
        chart_df = filtered_df.copy()
        chart_df['label'] = chart_df.apply(
            lambda r: f"{r.get('symbol', '?')} ({r.get('time', '').strftime('%d/%m') if hasattr(r.get('time', ''), 'strftime') else '?'})",
            axis=1
        )
        chart_df['color'] = chart_df['Diff % (ROI)'].apply(lambda x: 'Ganancia' if x >= 0 else 'Pérdida')

        fig_roi = px.bar(
            chart_df,
            x='label',
            y='Diff % (ROI)',
            color='color',
            color_discrete_map={'Ganancia': '#00c853', 'Pérdida': '#ff1744'},
            title='ROI por Orden de Entrada Activa',
        )
        fig_roi.update_layout(
            xaxis_title='Trade',
            yaxis_title='ROI (%)',
            showlegend=True,
            height=350,
            margin=dict(t=50, b=30),
        )
        st.plotly_chart(fig_roi, use_container_width=True)

    # ── Descarga ──
    csv = filtered_df.to_csv(index=False).encode('utf-8')
    st.download_button(
        "📥 Descargar Trades Activos CSV",
        csv,
        "active_trades.csv",
        "text/csv",
        key='download-active-csv'
    )


# ──────────────────────────────────────────────
#  TAB 5: FORECASTS & ANALYSIS
# ──────────────────────────────────────────────

def _render_tab_forecasts(binance_df):
    """Tab 5: Forecasts y predicciones (existente, mejorado)."""

    st.markdown("### 🔮 Forecasts & Analysis")

    if binance_df.empty:
        st.info("No hay datos de activos para generar forecasts.")
        return

    asset = st.selectbox("Selecciona un activo para el forecast:", binance_df['Asset'].unique(), key='forecast_asset')

    if asset == 'USDT':
        st.info("USDT es un stablecoin. Selecciona otro activo.")
        return

    base_price = binance_df[binance_df['Asset'] == asset]['Price'].values[0] if 'Price' in binance_df.columns else 100
    if base_price == 0:
        base_price = 100

    # ── Simular histórico ──
    dates = pd.date_range(end=pd.Timestamp.now(), periods=30)
    history = []
    current = base_price
    for _ in range(30):
        history.append(current)
        current = current / (1 + np.random.normal(0, 0.02))
    history = history[::-1]

    df_hist = pd.DataFrame({"Date": dates, "Price": history, "Type": "Histórico"})

    # ── Simple forecast ──
    last_price = history[-1]
    future_dates = pd.date_range(start=dates[-1] + pd.Timedelta(days=1), periods=7)
    future_prices = [last_price * (1.005) ** i for i in range(1, 8)]

    df_future = pd.DataFrame({"Date": future_dates, "Price": future_prices, "Type": "Forecast"})
    df_combined = pd.concat([df_hist, df_future])

    fig_forecast = px.line(
        df_combined,
        x="Date",
        y="Price",
        color="Type",
        title=f"{asset} — Proyección de Precio (Simulado)",
        color_discrete_map={"Histórico": "#2196f3", "Forecast": "#ff9800"},
    )
    fig_forecast.update_layout(height=400, margin=dict(t=50, b=30))
    st.plotly_chart(fig_forecast, use_container_width=True)

    st.caption("⚠️ Nota: El forecast es una simulación basada en el precio actual. No es consejo financiero.")

    # ── Prediction Challenge ──
    st.markdown("---")
    st.markdown("### 🎲 Market Prediction Challenge")
    st.write(f"¿Crees que **{asset}** cerrará ARRIBA o ABAJO mañana?")

    pred_key = f"pred_state_{asset}"
    count_key = f"counter_{asset}"

    if count_key not in st.session_state:
        st.session_state[count_key] = 0

    col_p1, col_p2 = st.columns(2)

    with col_p1:
        if st.button(f"📈 {asset} SUBE", key=f"btn_up_{asset}"):
            st.session_state[pred_key] = "UP"

    with col_p2:
        if st.button(f"📉 {asset} BAJA", key=f"btn_down_{asset}"):
            st.session_state[pred_key] = "DOWN"

    if pred_key in st.session_state:
        prediction = st.session_state[pred_key]
        actual_move = "UP" if future_prices[0] > last_price else "DOWN"
        is_correct = (prediction == actual_move)

        st.info(f"Tu predicción: **{prediction}** | Forecast del modelo: **{actual_move}**")

        if is_correct:
            st.success("✅ ¡Predicción Correcta! 🎉")
        else:
            st.error("❌ Predicción Incorrecta 📉")

        st.markdown("#### Puntaje")
        if st.button(f"Aciertos: {st.session_state[count_key]}", key=f"counter_btn_{asset}"):
            st.session_state[count_key] += 1
            st.rerun()


# ──────────────────────────────────────────────
#  MAIN PAGE FUNCTION
# ──────────────────────────────────────────────

def show_portfolio_page():
    st.title("📈 My Portfolio Dashboard")
    st.markdown("---")

    # ── Inicializar Cliente ──
    is_demo = False
    binance = BinanceClient()

    # ── Cargar datos principales ──
    with st.spinner("🔄 Conectando a Binance y cargando datos..."):
        summary = None
        wallet_df = pd.DataFrame()
        binance_df = pd.DataFrame()

        if binance.client:
            try:
                summary = binance.get_balance_summary()
                wallet_df = summary.get('breakdown', pd.DataFrame())
                binance_df = binance.get_account_snapshot()
            except Exception as e:
                st.error(f"Error al obtener datos: {e}")

        if summary is None or wallet_df.empty or binance_df.empty:
            is_demo = True
            summary = _mock_balance_summary()
            wallet_df = _mock_wallet_balances()
            binance_df = _mock_snapshot()

    # ── Tabs ──
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "💰 Resumen Balance",
        "💎 Distribución",
        "📜 Historial Órdenes (12M)",
        "🎯 Trades Activos",
        "🔮 Forecasts",
    ])

    with tab1:
        _render_tab_balance_summary(summary, wallet_df, is_demo)

    with tab2:
        _render_tab_distribution(binance_df, is_demo)

    with tab3:
        _render_tab_orders_history(binance, is_demo)

    with tab4:
        _render_tab_active_trades(binance, is_demo)

    with tab5:
        _render_tab_forecasts(binance_df)
