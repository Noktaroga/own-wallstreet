import os
import time
from datetime import datetime, timedelta

import pandas as pd

# Import Binance client libraries in a resilient way:
# 1) Try python-binance (most code expects `Client` and `BinanceAPIException`)
# 2) If not available, try binance-connector (we don't instantiate it here automatically,
#    but this fallback prevents immediate ImportError during module import)
# 3) If neither is available, leave Client as None so the rest of the code can run in demo mode.
try:
    # python-binance
    from binance.client import Client
    from binance.exceptions import BinanceAPIException

    _BINANCE_LIB = "python-binance"
except Exception:
    try:
        # binance-connector (if installed). We don't import an identical Client class here because
        # its instantiation/signature differs; keep Client=None to allow the application to detect
        # missing client and use demo fallback. Importing the module prevents ImportError on import-time.
        import binance_sdk_spot  # noqa: F401

        Client = None
        BinanceAPIException = Exception
        _BINANCE_LIB = "binance-connector"
    except Exception:
        Client = None
        BinanceAPIException = Exception
        _BINANCE_LIB = None

from dotenv import load_dotenv

load_dotenv()


class BinanceClient:
    """
    Cliente Binance completo para Portfolio Dashboard.

    Métodos principales:
        - get_wallet_balances()      → Saldos desglosados por wallet (Spot Free, Spot Locked, Earn Flexible, Earn Locked, Funding)
        - get_balance_summary()      → Resumen: saldo total vs disponible vs bloqueado
        - get_orders_history(months)  → Todas las órdenes realizadas en los últimos N meses
        - get_account_snapshot()     → Snapshot consolidado de activos (tabla principal del portfolio)
        - get_trade_history(months)  → Trades activos atribuidos al balance actual (LIFO)
    """

    # Stablecoins que no necesitan conversión a USDT
    STABLECOINS = {"USDT", "USDC", "BUSD", "FDUSD", "TUSD", "DAI"}

    # Quote assets comunes para buscar pares de trading
    QUOTE_ASSETS = ["USDT", "USDC", "BUSD", "FDUSD", "BTC", "ETH", "BNB"]

    # Prefijos de tokens wrapper internos de Binance (Earn wrappers en Spot)
    # LDBNB, LDUSDT, LDADA, LDLINK, etc. son representaciones internas de Earn Flexible
    # Deben filtrarse del Spot para evitar doble conteo con las posiciones de Earn
    LD_WRAPPER_PREFIX = "LD"

    def __init__(self):
        self.api_key = os.getenv("BINANCE_API_KEY")
        self.api_secret = os.getenv("BINANCE_API_SECRET")
        self.client = None
        self._exchange_info_cache = None
        self._valid_symbols_cache = None

        if self.api_key and self.api_secret:
            try:
                self.client = Client(self.api_key, self.api_secret)
            except Exception as e:
                print(f"[BinanceClient] Error initializing client: {e}")

    # ──────────────────────────────────────────────
    #  HELPERS
    # ──────────────────────────────────────────────

    def _get_valid_symbols(self) -> set:
        """Cache de símbolos válidos del exchange para evitar llamadas innecesarias."""
        if self._valid_symbols_cache is None:
            try:
                info = self.client.get_exchange_info()
                self._valid_symbols_cache = {
                    s["symbol"]
                    for s in info.get("symbols", [])
                    if s.get("status") == "TRADING"
                }
            except Exception as e:
                print(f"[BinanceClient] Error fetching exchange info: {e}")
                self._valid_symbols_cache = set()
        return self._valid_symbols_cache

    def _get_usdt_price(self, asset: str) -> float:
        """Obtiene el precio en USDT de un activo. Retorna 0 si no se puede resolver."""
        if asset in self.STABLECOINS:
            return 1.0

        valid_symbols = self._get_valid_symbols()

        # Intento directo: ASSET+USDT
        symbol = f"{asset}USDT"
        if symbol in valid_symbols:
            try:
                ticker = self.client.get_symbol_ticker(symbol=symbol)
                return float(ticker["price"])
            except Exception:
                pass

        # Intento via ASSET+USDC -> USDC≈1
        symbol_usdc = f"{asset}USDC"
        if symbol_usdc in valid_symbols:
            try:
                ticker = self.client.get_symbol_ticker(symbol=symbol_usdc)
                return float(ticker["price"])
            except Exception:
                pass

        # Intento via ASSET+BTC -> BTC+USDT
        symbol_btc = f"{asset}BTC"
        if symbol_btc in valid_symbols:
            try:
                ticker_asset = self.client.get_symbol_ticker(symbol=symbol_btc)
                ticker_btc = self.client.get_symbol_ticker(symbol="BTCUSDT")
                return float(ticker_asset["price"]) * float(ticker_btc["price"])
            except Exception:
                pass

        return 0.0

    def _find_trading_symbols_for_asset(self, asset: str) -> list:
        """
        Encuentra todos los pares de trading USDT/USDC/BUSD/FDUSD para un activo.
        Retorna lista de símbolos como ['BTCUSDT', 'BTCUSDC', ...].
        """
        valid_symbols = self._get_valid_symbols()
        found = []
        for quote in self.QUOTE_ASSETS:
            sym = f"{asset}{quote}"
            if sym in valid_symbols:
                found.append(sym)
        return found

    def _safe_api_call(self, func, *args, **kwargs):
        """Wrapper para llamadas API con retry básico en rate limit."""
        max_retries = 3
        for attempt in range(max_retries):
            try:
                return func(*args, **kwargs)
            except BinanceAPIException as e:
                if e.code == -1003:  # Rate limit
                    wait_time = 2**attempt * 5
                    print(f"[BinanceClient] Rate limit hit, waiting {wait_time}s...")
                    time.sleep(wait_time)
                elif e.code == -1121:  # Invalid symbol
                    return None
                else:
                    print(f"[BinanceClient] API Error ({e.code}): {e.message}")
                    return None
            except Exception as e:
                print(f"[BinanceClient] Unexpected error: {e}")
                return None
        return None

    # ──────────────────────────────────────────────
    #  1. WALLET BALANCES (desglose completo)
    # ──────────────────────────────────────────────

    def get_wallet_balances(self) -> pd.DataFrame:
        """
        Obtiene saldos desglosados por tipo de wallet.

        Retorna DataFrame con columnas:
            Asset, Spot Free, Spot Locked, Earn Flexible, Earn Locked,
            Funding, Total, Price (USDT), Value (USDT)

        Fuentes API:
            - client.get_account()                                → Spot (free + locked)
            - client.get_simple_earn_flexible_product_position()  → Earn Flexible
            - client.get_simple_earn_locked_product_position()    → Earn Locked
            - client.funding_wallet()                             → Funding Wallet
        """
        if not self.client:
            return pd.DataFrame()

        try:
            # Estructura para acumular balances
            # { 'BTC': { 'spot_free': 0, 'spot_locked': 0, 'earn_flex': 0, 'earn_locked': 0, 'funding': 0 } }
            assets_map = {}

            def ensure_asset(asset_name):
                if asset_name not in assets_map:
                    assets_map[asset_name] = {
                        "spot_free": 0.0,
                        "spot_locked": 0.0,
                        "earn_flex": 0.0,
                        "earn_locked": 0.0,
                        "funding": 0.0,
                    }

            # ── 1A. Spot Balances ──
            # NOTA: Binance devuelve tokens con prefijo LD (LDADA, LDLINK, LDUSDT, etc.)
            # que son wrappers internos de posiciones Earn Flexible. Estos se FILTRAN
            # para evitar doble conteo, ya que los capturamos via get_simple_earn_flexible_product_position().
            # También filtramos tokens como ETHW, LDSHIB2, etc.
            account = self.client.get_account()
            for b in account.get("balances", []):
                asset = b["asset"]
                free = float(b["free"])
                locked = float(b["locked"])
                if free > 0 or locked > 0:
                    # Filtrar wrappers LD* (son representaciones internas de Earn)
                    if asset.startswith(self.LD_WRAPPER_PREFIX) and len(asset) > 2:
                        continue
                    # Filtrar tokens airdrop/fork sin valor real conocido
                    # (ETHW, BETH, etc. se mantienen porque pueden tener valor)
                    ensure_asset(asset)
                    assets_map[asset]["spot_free"] += free
                    assets_map[asset]["spot_locked"] += locked

            # ── 1B. Simple Earn - Flexible ──
            # API: client.get_simple_earn_flexible_product_position(size=100)
            # Response real: rows[].{asset, totalAmount, freeAmount, latestAnnualPercentageRate}
            earn_apy_map = {}  # Guardamos APY para usar en el DataFrame final
            try:
                flex_response = self.client.get_simple_earn_flexible_product_position(
                    size=100
                )
                flex_rows = (
                    flex_response.get("rows", flex_response)
                    if isinstance(flex_response, dict)
                    else flex_response
                )
                if isinstance(flex_rows, list):
                    for p in flex_rows:
                        if isinstance(p, dict):
                            asset = p.get("asset", "")
                            amount = float(p.get("totalAmount", 0))
                            apy = float(p.get("latestAnnualPercentageRate", 0))
                            if amount > 0 and asset:
                                ensure_asset(asset)
                                assets_map[asset]["earn_flex"] += amount
                                # Guardar APY flexible
                                if asset not in earn_apy_map:
                                    earn_apy_map[asset] = {
                                        "flex_apy": 0.0,
                                        "locked_apy": 0.0,
                                    }
                                earn_apy_map[asset]["flex_apy"] = apy
            except Exception as e:
                print(f"[BinanceClient] Error fetching Earn Flexible: {e}")

            # ── 1C. Simple Earn - Locked ──
            # API: client.get_simple_earn_locked_product_position(size=100)
            # Response real: rows[].{asset, amount, apy, duration, deliverDate}
            # IMPORTANTE: Locked usa el campo "amount" (NO "totalAmount") y "apy" (NO "annualPercentageRate")
            try:
                locked_response = self.client.get_simple_earn_locked_product_position(
                    size=100
                )
                locked_rows = (
                    locked_response.get("rows", locked_response)
                    if isinstance(locked_response, dict)
                    else locked_response
                )
                if isinstance(locked_rows, list):
                    for p in locked_rows:
                        if isinstance(p, dict):
                            asset = p.get("asset", "")
                            # Locked usa "amount", con fallback a "totalAmount" por compatibilidad
                            amount = float(p.get("amount", p.get("totalAmount", 0)))
                            apy = float(p.get("apy", p.get("annualPercentageRate", 0)))
                            if amount > 0 and asset:
                                ensure_asset(asset)
                                assets_map[asset]["earn_locked"] += amount
                                # Guardar APY locked
                                if asset not in earn_apy_map:
                                    earn_apy_map[asset] = {
                                        "flex_apy": 0.0,
                                        "locked_apy": 0.0,
                                    }
                                earn_apy_map[asset]["locked_apy"] = apy
            except Exception as e:
                print(f"[BinanceClient] Error fetching Earn Locked: {e}")

            # ── 1D. Funding Wallet ──
            try:
                funding_response = self.client.funding_wallet()
                if isinstance(funding_response, list):
                    for f in funding_response:
                        asset = f.get("asset", "")
                        free_amt = float(f.get("free", 0))
                        locked_amt = float(f.get("locked", 0))
                        freeze_amt = float(f.get("freeze", 0))
                        total_funding = free_amt + locked_amt + freeze_amt
                        if total_funding > 0 and asset:
                            ensure_asset(asset)
                            assets_map[asset]["funding"] += total_funding
            except Exception as e:
                print(f"[BinanceClient] Error fetching Funding Wallet: {e}")

            # ── 1E. Consolidar y obtener precios ──
            data = []
            for asset, bals in assets_map.items():
                total = (
                    bals["spot_free"]
                    + bals["spot_locked"]
                    + bals["earn_flex"]
                    + bals["earn_locked"]
                    + bals["funding"]
                )
                if total <= 1e-8:
                    continue

                price = self._get_usdt_price(asset)
                value_usdt = total * price

                # APY info
                apy_info = earn_apy_map.get(asset, {"flex_apy": 0.0, "locked_apy": 0.0})

                data.append(
                    {
                        "Asset": asset,
                        "Spot Free": bals["spot_free"],
                        "Spot Locked": bals["spot_locked"],
                        "Earn Flexible": bals["earn_flex"],
                        "Earn Locked": bals["earn_locked"],
                        "Funding": bals["funding"],
                        "Total": total,
                        "Available": bals["spot_free"]
                        + bals["earn_flex"],  # Lo que se puede usar/retirar
                        "Blocked": bals["spot_locked"]
                        + bals["earn_locked"],  # Lo que está bloqueado
                        "Flex APY %": apy_info["flex_apy"]
                        * 100,  # Convertir a porcentaje
                        "Locked APY %": apy_info["locked_apy"] * 100,
                        "Price (USDT)": price,
                        "Value (USDT)": value_usdt,
                    }
                )

            df = pd.DataFrame(data)
            if not df.empty:
                df = df.sort_values("Value (USDT)", ascending=False).reset_index(
                    drop=True
                )
            return df

        except Exception as e:
            print(f"[BinanceClient] Error in get_wallet_balances: {e}")
            return pd.DataFrame()

    # ──────────────────────────────────────────────
    #  2. BALANCE SUMMARY (Total vs Disponible)
    # ──────────────────────────────────────────────

    def get_balance_summary(self) -> dict:
        """
        Retorna un diccionario resumen con:
            - total_usdt: Valor total en USDT
            - available_usdt: Saldo disponible (Spot Free + Earn Flexible) en USDT
            - blocked_usdt: Saldo bloqueado (Spot Locked + Earn Locked) en USDT
            - spot_free_usdt: Solo Spot Free en USDT
            - spot_locked_usdt: Solo Spot Locked en USDT
            - earn_flex_usdt: Solo Earn Flexible en USDT
            - earn_locked_usdt: Solo Earn Locked en USDT
            - funding_usdt: Solo Funding en USDT
            - num_assets: Número de activos distintos
            - earn_account: Datos de get_simple_earn_account() (totales oficiales de Binance)
            - breakdown: DataFrame con el desglose completo
        """
        df = self.get_wallet_balances()

        # Obtener resumen oficial de Earn de Binance
        earn_account = {}
        if self.client:
            try:
                earn_account = self.client.get_simple_earn_account()
            except Exception as e:
                print(f"[BinanceClient] Error fetching Simple Earn Account: {e}")

        if df.empty:
            return {
                "total_usdt": 0.0,
                "available_usdt": 0.0,
                "blocked_usdt": 0.0,
                "spot_free_usdt": 0.0,
                "spot_locked_usdt": 0.0,
                "earn_flex_usdt": 0.0,
                "earn_locked_usdt": 0.0,
                "funding_usdt": 0.0,
                "num_assets": 0,
                "earn_account": earn_account,
                "breakdown": pd.DataFrame(),
            }

        # Calcular valor USDT por categoría
        spot_free_usdt = (df["Spot Free"] * df["Price (USDT)"]).sum()
        spot_locked_usdt = (df["Spot Locked"] * df["Price (USDT)"]).sum()
        earn_flex_usdt = (df["Earn Flexible"] * df["Price (USDT)"]).sum()
        earn_locked_usdt = (df["Earn Locked"] * df["Price (USDT)"]).sum()
        funding_usdt = (df["Funding"] * df["Price (USDT)"]).sum()
        total_usdt = df["Value (USDT)"].sum()
        available_usdt = (df["Available"] * df["Price (USDT)"]).sum()
        blocked_usdt = (df["Blocked"] * df["Price (USDT)"]).sum()

        return {
            "total_usdt": total_usdt,
            "available_usdt": available_usdt,
            "blocked_usdt": blocked_usdt,
            "spot_free_usdt": spot_free_usdt,
            "spot_locked_usdt": spot_locked_usdt,
            "earn_flex_usdt": earn_flex_usdt,
            "earn_locked_usdt": earn_locked_usdt,
            "funding_usdt": funding_usdt,
            "num_assets": len(df),
            "earn_account": earn_account,
            "breakdown": df,
        }

    # ──────────────────────────────────────────────
    #  2b. EARN POSITIONS (detalle completo)
    # ──────────────────────────────────────────────

    def get_earn_positions(self) -> dict:
        """
        Obtiene las posiciones detalladas de Simple Earn (Flexible + Locked)
        con toda la metadata: APY, freeAmount, duration, deliverDate, etc.

        Retorna:
            {
                'flexible': pd.DataFrame con [Asset, Total Amount, Free Amount, APY %, Value (USDT)],
                'locked': pd.DataFrame con [Asset, Amount, APY %, Duration, Deliver Date, Value (USDT)],
                'account': dict con totales oficiales de get_simple_earn_account()
            }

        Fuentes API:
            - client.get_simple_earn_flexible_product_position(size=100)
            - client.get_simple_earn_locked_product_position(size=100)
            - client.get_simple_earn_account()
        """
        result = {
            "flexible": pd.DataFrame(),
            "locked": pd.DataFrame(),
            "account": {},
        }

        if not self.client:
            return result

        # ── Cuenta Earn General ──
        try:
            result["account"] = self.client.get_simple_earn_account()
        except Exception as e:
            print(f"[BinanceClient] Error fetching Simple Earn Account: {e}")

        # ── Flexible Positions ──
        try:
            flex_response = self.client.get_simple_earn_flexible_product_position(
                size=100
            )
            flex_rows = (
                flex_response.get("rows", flex_response)
                if isinstance(flex_response, dict)
                else flex_response
            )
            flex_data = []
            if isinstance(flex_rows, list):
                for p in flex_rows:
                    if not isinstance(p, dict):
                        continue
                    asset = p.get("asset", "")
                    total_amount = float(p.get("totalAmount", 0))
                    if total_amount <= 0 or not asset:
                        continue
                    free_amount = float(p.get("freeAmount", 0))
                    apy = float(p.get("latestAnnualPercentageRate", 0))
                    price = self._get_usdt_price(asset)
                    flex_data.append(
                        {
                            "Asset": asset,
                            "Total Amount": total_amount,
                            "Free Amount": free_amount,
                            "APY %": apy * 100,
                            "Price (USDT)": price,
                            "Value (USDT)": total_amount * price,
                        }
                    )
            if flex_data:
                result["flexible"] = (
                    pd.DataFrame(flex_data)
                    .sort_values("Value (USDT)", ascending=False)
                    .reset_index(drop=True)
                )
        except Exception as e:
            print(f"[BinanceClient] Error fetching Earn Flexible positions: {e}")

        # ── Locked Positions ──
        try:
            locked_response = self.client.get_simple_earn_locked_product_position(
                size=100
            )
            locked_rows = (
                locked_response.get("rows", locked_response)
                if isinstance(locked_response, dict)
                else locked_response
            )
            locked_data = []
            if isinstance(locked_rows, list):
                for p in locked_rows:
                    if not isinstance(p, dict):
                        continue
                    asset = p.get("asset", "")
                    # Locked usa "amount" (NO "totalAmount")
                    amount = float(p.get("amount", p.get("totalAmount", 0)))
                    if amount <= 0 or not asset:
                        continue
                    # Locked usa "apy" (NO "annualPercentageRate")
                    apy = float(p.get("apy", p.get("annualPercentageRate", 0)))
                    duration = p.get("duration", 0)
                    deliver_date = p.get("deliverDate", "")
                    redeem_period = p.get("redeemPeriod", "")
                    price = self._get_usdt_price(asset)
                    locked_data.append(
                        {
                            "Asset": asset,
                            "Amount": amount,
                            "APY %": apy * 100,
                            "Duration (days)": duration,
                            "Deliver Date": deliver_date,
                            "Redeem Period": redeem_period,
                            "Price (USDT)": price,
                            "Value (USDT)": amount * price,
                        }
                    )
            if locked_data:
                result["locked"] = (
                    pd.DataFrame(locked_data)
                    .sort_values("Value (USDT)", ascending=False)
                    .reset_index(drop=True)
                )
        except Exception as e:
            print(f"[BinanceClient] Error fetching Earn Locked positions: {e}")

        return result

    # ──────────────────────────────────────────────
    #  3. ORDERS HISTORY (últimos N meses)
    # ──────────────────────────────────────────────

    def get_orders_history(self, months: int = 12) -> pd.DataFrame:
        """
        Captura TODAS las órdenes realizadas para todas las criptomonedas
        en los últimos N meses.

        Usa:
            - client.get_all_orders(symbol, startTime) → Todas las órdenes (filled, cancelled, etc.)
            - client.get_open_orders()                 → Órdenes abiertas

        Retorna DataFrame con columnas:
            time, symbol, baseAsset, side, type, status, price, origQty,
            executedQty, cummulativeQuoteQty, isWorking
        """
        if not self.client:
            return pd.DataFrame()

        try:
            # Determinar ventana temporal
            end_time = int(datetime.utcnow().timestamp() * 1000)
            start_time = int(
                (datetime.utcnow() - timedelta(days=months * 30)).timestamp() * 1000
            )

            # Obtener los activos que tenemos + activos con historial reciente
            assets_to_check = set()

            # Activos con balance actual
            wallet_df = self.get_wallet_balances()
            if not wallet_df.empty:
                assets_to_check.update(wallet_df["Asset"].tolist())

            # Siempre agregar los principales por si el usuario vendió todo
            assets_to_check.update(
                [
                    "BTC",
                    "ETH",
                    "BNB",
                    "SOL",
                    "ADA",
                    "XRP",
                    "DOT",
                    "AVAX",
                    "MATIC",
                    "LINK",
                    "DOGE",
                ]
            )

            # Quitar stablecoins de la búsqueda (no buscamos USDTUSDT)
            assets_to_check -= self.STABLECOINS

            all_orders = []
            valid_symbols = self._get_valid_symbols()

            for asset in assets_to_check:
                # Buscar en pares USDT, USDC, FDUSD, BUSD
                symbols_to_check = self._find_trading_symbols_for_asset(asset)

                for symbol in symbols_to_check:
                    if symbol not in valid_symbols:
                        continue

                    # ── get_all_orders: Todas las órdenes (NEW, FILLED, CANCELED, etc.) ──
                    try:
                        # Binance limita a 500 por llamada, pero podemos paginar con orderId
                        orders = self._safe_api_call(
                            self.client.get_all_orders,
                            symbol=symbol,
                            startTime=start_time,
                            limit=500,
                        )
                        if orders:
                            for o in orders:
                                o["baseAsset"] = asset
                                # Determinar quote asset del símbolo
                                for q in self.QUOTE_ASSETS:
                                    if symbol.endswith(q):
                                        o["quoteAsset"] = q
                                        break
                                else:
                                    o["quoteAsset"] = "UNKNOWN"
                            all_orders.extend(orders)
                    except Exception as e:
                        print(
                            f"[BinanceClient] Error fetching orders for {symbol}: {e}"
                        )

            if not all_orders:
                return pd.DataFrame()

            df = pd.DataFrame(all_orders)

            # Limpiar y formatear
            if "time" in df.columns:
                df["time"] = pd.to_datetime(df["time"], unit="ms")
            if "updateTime" in df.columns:
                df["updateTime"] = pd.to_datetime(df["updateTime"], unit="ms")

            # Convertir columnas numéricas
            numeric_cols = [
                "price",
                "origQty",
                "executedQty",
                "cummulativeQuoteQty",
                "stopPrice",
            ]
            for col in numeric_cols:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors="coerce")

            # Seleccionar columnas relevantes
            desired_cols = [
                "time",
                "updateTime",
                "symbol",
                "baseAsset",
                "quoteAsset",
                "side",
                "type",
                "status",
                "price",
                "origQty",
                "executedQty",
                "cummulativeQuoteQty",
                "stopPrice",
                "isWorking",
                "orderId",
            ]
            cols = [c for c in desired_cols if c in df.columns]
            df = df[cols]

            # Eliminar duplicados por orderId
            if "orderId" in df.columns:
                df = df.drop_duplicates(subset=["orderId", "symbol"], keep="last")

            # Ordenar por fecha descendente
            if "time" in df.columns:
                df = df.sort_values("time", ascending=False).reset_index(drop=True)

            return df

        except Exception as e:
            print(f"[BinanceClient] Error in get_orders_history: {e}")
            return pd.DataFrame()

    # ──────────────────────────────────────────────
    #  3b. TRADES PERFORMANCE (estimador orden a orden)
    # ──────────────────────────────────────────────

    def get_trades_performance(self, months: int = 36) -> pd.DataFrame:
        """
        Obtiene TODOS los trades ejecutados (get_my_trades) para todas las cryptos
        y calcula la performance de cada uno vs el precio actual.

        Para cada trade muestra:
            - Fecha, símbolo, lado (BUY/SELL), precio de entrada, cantidad
            - Precio actual de la crypto
            - Diff %: cuánto subió o bajó desde que se compró/vendió
            - PnL (USDT): ganancia o pérdida en dólares de esa operación
            - Status: si estás arriba o abajo respecto a esa orden

        Usa:
            - client.get_my_trades(symbol, startTime) → Trades ejecutados
            - client.get_symbol_ticker(symbol)        → Precio actual

        Retorna DataFrame con columnas:
            time, symbol, baseAsset, side, entry_price, qty, quote_qty,
            current_price, diff_pct, pnl_usdt, status
        """
        if not self.client:
            return pd.DataFrame()

        try:
            # 1. Determinar ventana temporal
            end_time = int(datetime.utcnow().timestamp() * 1000)
            start_time = int(
                (datetime.utcnow() - timedelta(days=months * 30)).timestamp() * 1000
            )

            # 2. Obtener activos a consultar
            assets_to_check = set()

            # Activos con balance actual
            wallet_df = self.get_wallet_balances()
            if not wallet_df.empty:
                assets_to_check.update(wallet_df["Asset"].tolist())

            # Principales por si vendió todo
            assets_to_check.update(
                [
                    "BTC",
                    "ETH",
                    "BNB",
                    "SOL",
                    "ADA",
                    "XRP",
                    "DOT",
                    "AVAX",
                    "MATIC",
                    "LINK",
                    "DOGE",
                    "ALGO",
                    "PAXG",
                    "LUNC",
                    "SHIB",
                ]
            )

            # Quitar stablecoins
            assets_to_check -= self.STABLECOINS

            valid_symbols = self._get_valid_symbols()

            # 3. Obtener todos los trades ejecutados
            all_trades = []

            for asset in assets_to_check:
                symbols = self._find_trading_symbols_for_asset(asset)
                for symbol in symbols:
                    if symbol not in valid_symbols:
                        continue
                    trades = self._safe_api_call(
                        self.client.get_my_trades,
                        symbol=symbol,
                        startTime=start_time,
                        limit=1000,
                    )
                    if trades:
                        for t in trades:
                            t["baseAsset"] = asset
                            # Determinar quote asset
                            for q in self.QUOTE_ASSETS:
                                if symbol.endswith(q):
                                    t["quoteAsset"] = q
                                    break
                            else:
                                t["quoteAsset"] = "UNKNOWN"
                        all_trades.extend(trades)

            if not all_trades:
                return pd.DataFrame()

            df = pd.DataFrame(all_trades)

            # 4. Limpiar y formatear
            if "time" in df.columns:
                df["time"] = pd.to_datetime(df["time"], unit="ms")

            if "side" not in df.columns and "isBuyer" in df.columns:
                df["side"] = df["isBuyer"].apply(lambda x: "BUY" if x else "SELL")

            # Columnas numéricas
            for col in ["price", "qty", "quoteQty", "commission"]:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

            # Deduplicar por id + symbol
            if "id" in df.columns:
                df = df.drop_duplicates(subset=["id", "symbol"], keep="last")

            # 5. Obtener precios actuales (una vez por asset)
            unique_assets = df["baseAsset"].unique()
            current_prices = {}
            for asset in unique_assets:
                current_prices[asset] = self._get_usdt_price(asset)

            # 6. Calcular performance orden a orden
            result_rows = []

            for _, row in df.iterrows():
                asset = row["baseAsset"]
                symbol = row["symbol"]
                side = row.get("side", "BUY")
                entry_price = float(row["price"])
                qty = float(row["qty"])
                quote_qty = float(row.get("quoteQty", 0))
                trade_time = row.get("time", None)
                quote_asset = row.get("quoteAsset", "USDT")

                # Convertir entry_price a USDT si el par no es *USDT
                entry_price_usdt = entry_price
                if quote_asset != "USDT" and quote_asset in self.STABLECOINS:
                    entry_price_usdt = entry_price  # USDC, BUSD, FDUSD ≈ 1 USDT
                elif quote_asset == "BTC":
                    btc_price = current_prices.get("BTC", self._get_usdt_price("BTC"))
                    entry_price_usdt = entry_price * btc_price
                elif quote_asset == "ETH":
                    eth_price = current_prices.get("ETH", self._get_usdt_price("ETH"))
                    entry_price_usdt = entry_price * eth_price
                elif quote_asset == "BNB":
                    bnb_price = current_prices.get("BNB", self._get_usdt_price("BNB"))
                    entry_price_usdt = entry_price * bnb_price

                current_price = current_prices.get(asset, 0.0)

                # Diff %: cuánto cambió el precio desde la orden
                diff_pct = 0.0
                if entry_price_usdt > 0:
                    diff_pct = (
                        (current_price - entry_price_usdt) / entry_price_usdt
                    ) * 100

                # PnL en USDT de esta operación
                # BUY: ganas si current > entry → pnl = qty * (current - entry)
                # SELL: ganaste al vender caro, pero ya no tienes la crypto
                #       mostramos cuánto "dejaste de ganar/perder" si hubieras mantenido
                if side == "BUY":
                    pnl_usdt = qty * (current_price - entry_price_usdt)
                    status = (
                        "🟢 Arriba"
                        if diff_pct > 0
                        else "🔴 Abajo"
                        if diff_pct < 0
                        else "⚪ Igual"
                    )
                else:  # SELL
                    # Para ventas: mostramos a cuánto vendiste vs precio actual
                    pnl_usdt = qty * (entry_price_usdt - current_price)
                    if diff_pct > 0:
                        status = "🟡 Vendiste bajo"  # El precio subió después de vender
                    elif diff_pct < 0:
                        status = "🟢 Buena venta"  # El precio bajó después de vender
                    else:
                        status = "⚪ Igual"

                # Valor invertido/recibido en la operación
                cost_usdt = qty * entry_price_usdt

                result_rows.append(
                    {
                        "Fecha": trade_time,
                        "Par": symbol,
                        "Crypto": asset,
                        "Lado": side,
                        "Precio Entrada (USDT)": entry_price_usdt,
                        "Cantidad": qty,
                        "Costo/Ingreso (USDT)": cost_usdt,
                        "Precio Actual (USDT)": current_price,
                        "Diff %": diff_pct,
                        "PnL (USDT)": pnl_usdt,
                        "Status": status,
                    }
                )

            result_df = pd.DataFrame(result_rows)

            if not result_df.empty:
                result_df = result_df.sort_values("Fecha", ascending=False).reset_index(
                    drop=True
                )

            return result_df

        except Exception as e:
            print(f"[BinanceClient] Error in get_trades_performance: {e}")
            return pd.DataFrame()

    # ──────────────────────────────────────────────
    #  4. OPEN ORDERS
    # ──────────────────────────────────────────────

    def get_open_orders(self) -> pd.DataFrame:
        """
        Obtiene todas las órdenes abiertas actuales.

        Usa: client.get_open_orders()
        """
        if not self.client:
            return pd.DataFrame()

        try:
            open_orders = self.client.get_open_orders()
            if not open_orders:
                return pd.DataFrame()

            df = pd.DataFrame(open_orders)

            if "time" in df.columns:
                df["time"] = pd.to_datetime(df["time"], unit="ms")

            numeric_cols = [
                "price",
                "origQty",
                "executedQty",
                "cummulativeQuoteQty",
                "stopPrice",
            ]
            for col in numeric_cols:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors="coerce")

            desired_cols = [
                "time",
                "symbol",
                "side",
                "type",
                "status",
                "price",
                "origQty",
                "executedQty",
                "stopPrice",
                "isWorking",
                "orderId",
            ]
            cols = [c for c in desired_cols if c in df.columns]

            return df[cols].sort_values("time", ascending=False).reset_index(drop=True)

        except Exception as e:
            print(f"[BinanceClient] Error fetching open orders: {e}")
            return pd.DataFrame()

    # ──────────────────────────────────────────────
    #  5. ACCOUNT SNAPSHOT (tabla principal)
    # ──────────────────────────────────────────────

    def get_account_snapshot(self) -> pd.DataFrame:
        """
        Snapshot consolidado para la tabla principal del portfolio.

        Retorna DataFrame con columnas:
            Asset, Spot, Locked, Earn, Total, Price, Value (USDT), PnL %

        Compatible con el frontend existente (portfolio.py).
        """
        if not self.client:
            return pd.DataFrame()

        try:
            wallet_df = self.get_wallet_balances()

            if wallet_df.empty:
                return pd.DataFrame()

            # Calcular PnL basado en último trade
            pnl_data = []
            for _, row in wallet_df.iterrows():
                asset = row["Asset"]
                price = row["Price (USDT)"]
                entry_price = 0.0

                if asset not in self.STABLECOINS and price > 0:
                    # Buscar último trade para estimar precio de entrada
                    symbols = self._find_trading_symbols_for_asset(asset)
                    for sym in symbols:
                        try:
                            trades = self._safe_api_call(
                                self.client.get_my_trades, symbol=sym, limit=1
                            )
                            if trades and len(trades) > 0:
                                entry_price = float(trades[-1]["price"])
                                # Si el quote no es USDT, convertir
                                for q in self.QUOTE_ASSETS:
                                    if sym.endswith(q) and q != "USDT":
                                        q_price = self._get_usdt_price(q)
                                        entry_price *= q_price
                                        break
                                break
                        except Exception:
                            continue

                pnl = 0.0
                if entry_price > 0 and price > 0:
                    pnl = ((price - entry_price) / entry_price) * 100

                # Spot = Spot Free + Spot Locked (para compatibilidad con frontend)
                spot_total = row["Spot Free"] + row["Spot Locked"]
                earn_total = row["Earn Flexible"] + row["Earn Locked"]

                pnl_data.append(
                    {
                        "Asset": asset,
                        "Total": row["Total"],
                        "Spot": spot_total,
                        "Locked": row["Spot Locked"] + row["Earn Locked"],
                        "Earn": earn_total,
                        "Spot Free": row["Spot Free"],
                        "Spot Locked": row["Spot Locked"],
                        "Earn Flexible": row["Earn Flexible"],
                        "Earn Locked": row["Earn Locked"],
                        "Funding": row["Funding"],
                        "Available": row["Available"],
                        "Blocked": row["Blocked"],
                        "Price": price,
                        "Value (USDT)": row["Value (USDT)"],
                        "Entry Price": entry_price,
                        "PnL %": pnl,
                    }
                )

            df = pd.DataFrame(pnl_data)
            if not df.empty:
                df = df.sort_values("Value (USDT)", ascending=False).reset_index(
                    drop=True
                )
            return df

        except Exception as e:
            print(f"[BinanceClient] Error in get_account_snapshot: {e}")
            return pd.DataFrame()

    # ──────────────────────────────────────────────
    #  6. TRADE HISTORY (Active Trades Attribution)
    # ──────────────────────────────────────────────

    def get_trade_history(self, months: int = 12) -> pd.DataFrame:
        """
        Obtiene historial de trades y los atribuye al balance actual (LIFO).

        Identifica cuáles órdenes de compra (BUY) "aún existen" basándose
        en el balance actual del usuario.

        Retorna DataFrame con columnas:
            time, symbol, baseAsset, side, price, Active Amount, qty,
            quoteQty, Current Price, Diff % (ROI), Wallet Location
        """
        if not self.client:
            return pd.DataFrame()

        try:
            # 1. Obtener balances totales actuales
            wallet_df = self.get_wallet_balances()
            if wallet_df.empty:
                return pd.DataFrame()

            total_holdings = {}
            wallet_locations = {}
            for _, row in wallet_df.iterrows():
                asset = row["Asset"]
                if asset in self.STABLECOINS:
                    continue
                total = row["Total"]
                if total > 1e-8:
                    total_holdings[asset] = total
                    # Determinar ubicación predominante
                    locations = []
                    if row["Spot Free"] > 0:
                        locations.append(f"Spot Free: {row['Spot Free']:.6f}")
                    if row["Spot Locked"] > 0:
                        locations.append(f"Spot Locked: {row['Spot Locked']:.6f}")
                    if row["Earn Flexible"] > 0:
                        locations.append(f"Earn Flex: {row['Earn Flexible']:.6f}")
                    if row["Earn Locked"] > 0:
                        locations.append(f"Earn Lock: {row['Earn Locked']:.6f}")
                    if row["Funding"] > 0:
                        locations.append(f"Funding: {row['Funding']:.6f}")
                    wallet_locations[asset] = (
                        " | ".join(locations) if locations else "Unknown"
                    )

            check_assets = list(total_holdings.keys())
            if not check_assets:
                check_assets = ["BTC", "ETH", "SOL"]

            # 2. Obtener trades — lookback extendido para HODLers
            effective_months = max(months, 36)
            end_time = int(datetime.utcnow().timestamp() * 1000)
            start_time = end_time - (effective_months * 30 * 24 * 60 * 60 * 1000)

            all_trades = []
            valid_symbols = self._get_valid_symbols()

            for asset in check_assets:
                symbols = self._find_trading_symbols_for_asset(asset)
                for symbol in symbols:
                    if symbol not in valid_symbols:
                        continue
                    trades = self._safe_api_call(
                        self.client.get_my_trades,
                        symbol=symbol,
                        startTime=start_time,
                        limit=1000,
                    )
                    if trades:
                        for t in trades:
                            t["symbol"] = symbol
                            t["baseAsset"] = asset
                        all_trades.extend(trades)

            if not all_trades:
                return pd.DataFrame()

            df = pd.DataFrame(all_trades)

            if "time" in df.columns:
                df["time"] = pd.to_datetime(df["time"], unit="ms")

            if "side" not in df.columns and "isBuyer" in df.columns:
                df["side"] = df["isBuyer"].apply(lambda x: "BUY" if x else "SELL")

            # Asegurar columnas numéricas
            for col in ["price", "qty", "quoteQty", "commission"]:
                if col in df.columns:
                    df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

            # 3. Atribución LIFO — recientes primero
            df = df.sort_values("time", ascending=False)
            active_trades = []

            for asset in check_assets:
                qty_needed = total_holdings.get(asset, 0)
                if qty_needed <= 1e-8:
                    continue

                asset_trades = df[df["baseAsset"] == asset]

                for _, row in asset_trades.iterrows():
                    if qty_needed <= 1e-8:
                        break

                    if row["side"] == "BUY":
                        trade_qty = float(row["qty"])
                        commission = float(row.get("commission", 0))
                        # Solo descontar comisión si se pagó en el mismo asset
                        commission_asset = row.get("commissionAsset", "")
                        if commission_asset == asset:
                            trade_qty -= commission

                        if trade_qty <= 0:
                            continue

                        matched_amount = min(trade_qty, qty_needed)

                        active_row = row.copy()
                        active_row["Active Amount"] = matched_amount
                        active_row["Wallet Location"] = wallet_locations.get(
                            asset, "Spot/Earn"
                        )
                        active_trades.append(active_row)

                        qty_needed -= matched_amount

            if not active_trades:
                return pd.DataFrame()

            active_df = pd.DataFrame(active_trades)

            # 4. Precios actuales y ROI
            unique_assets = active_df["baseAsset"].unique()
            current_prices = {}
            for asset in unique_assets:
                current_prices[asset] = self._get_usdt_price(asset)

            active_df["price"] = active_df["price"].astype(float)

            # Convertir precio de entrada a USDT si es necesario
            def get_entry_price_usdt(row):
                price = float(row["price"])
                symbol = row["symbol"]
                for q in self.QUOTE_ASSETS:
                    if symbol.endswith(q) and q != "USDT":
                        q_price = self._get_usdt_price(q)
                        return price * q_price
                return price

            active_df["price"] = active_df.apply(get_entry_price_usdt, axis=1)
            active_df["Current Price"] = (
                active_df["baseAsset"].map(current_prices).fillna(0.0)
            )

            def calc_roi(row):
                if row["price"] == 0:
                    return 0.0
                return ((row["Current Price"] - row["price"]) / row["price"]) * 100

            active_df["Diff % (ROI)"] = active_df.apply(calc_roi, axis=1)

            # 5. Seleccionar columnas finales
            potential_cols = [
                "time",
                "symbol",
                "side",
                "price",
                "Active Amount",
                "qty",
                "quoteQty",
                "Current Price",
                "Diff % (ROI)",
                "Wallet Location",
                "baseAsset",
            ]
            cols = [c for c in potential_cols if c in active_df.columns]

            return active_df[cols].reset_index(drop=True)

        except Exception as e:
            print(f"[BinanceClient] Error in get_trade_history: {e}")
            return pd.DataFrame()

    # ──────────────────────────────────────────────
    #  7. DAILY SNAPSHOTS (histórico de balance)
    # ──────────────────────────────────────────────

    def get_daily_snapshots(
        self, account_type: str = "SPOT", limit: int = 30
    ) -> pd.DataFrame:
        """
        Obtiene snapshots diarios del balance.

        Usa: client.get_account_snapshot(type='SPOT'|'MARGIN'|'FUTURES')

        Retorna DataFrame con la evolución diaria del balance.
        """
        if not self.client:
            return pd.DataFrame()

        try:
            response = self._safe_api_call(
                self.client.get_account_snapshot, type=account_type, limit=limit
            )

            if not response or "snapshotVos" not in response:
                return pd.DataFrame()

            snapshots = response["snapshotVos"]
            data = []

            for snap in snapshots:
                update_time = pd.to_datetime(snap.get("updateTime", 0), unit="ms")
                snap_data = snap.get("data", {})
                total_btc = float(snap_data.get("totalAssetOfBtc", 0))

                assets_in_snap = snap_data.get("balances", snap_data.get("assets", []))
                non_zero_assets = 0
                for a in assets_in_snap:
                    free = float(a.get("free", 0))
                    locked = float(a.get("locked", 0))
                    if free > 0 or locked > 0:
                        non_zero_assets += 1

                data.append(
                    {
                        "Date": update_time,
                        "Total (BTC)": total_btc,
                        "Num Assets": non_zero_assets,
                        "Type": account_type,
                    }
                )

            df = pd.DataFrame(data)
            if not df.empty:
                # Convertir BTC a USDT aproximado
                btc_price = self._get_usdt_price("BTC")
                df["Total (USDT)"] = df["Total (BTC)"] * btc_price
                df = df.sort_values("Date").reset_index(drop=True)

            return df

        except Exception as e:
            print(f"[BinanceClient] Error fetching daily snapshots: {e}")
            return pd.DataFrame()
