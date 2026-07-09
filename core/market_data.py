"""
Módulo de datos de mercado y divisas.
Gestiona la obtención de datos de Yahoo Finance, tipos de cambio y detección de divisas/países.
"""
import streamlit as st
import yfinance as yf
import pandas as pd

from config.settings import logger
from config.constants import DIVISAS_INFO, SUFIJO_A_DIVISA, EXCHANGE_A_DIVISA


# ==========================================
# 🔴 CACHÉ YFINANCE
# ==========================================
@st.cache_data(ttl=300, show_spinner=False)
def obtener_info_ticker(ticker: str) -> dict:
    try:
        return yf.Ticker(ticker).info
    except Exception as e:
        logger.warning(f"Error info {ticker}: {e}")
        return {}

@st.cache_data(ttl=300, show_spinner=False)
def obtener_precio_actual(ticker: str) -> float:
    try:
        info = obtener_info_ticker(ticker)
        precio = info.get("currentPrice") or info.get("regularMarketPrice") or info.get("previousClose") or info.get("regularMarketOpen") or 0
        precio = float(precio) if precio else 0.0
        if ticker.upper().endswith(".L") and precio > 100:
            precio = precio / 100
            logger.info(f"💷 Precio de {ticker} corregido de peniques a libras: {precio}")
        return precio
    except Exception as e:
        return 0.0

@st.cache_data(ttl=3600, show_spinner=False)
def obtener_historico(ticker: str, start: str, end: str = None) -> pd.Series:
    try:
        ticker_obj = yf.Ticker(ticker)
        if start:
            hist = ticker_obj.history(start=start, end=end, auto_adjust=True)
        else:
            hist = ticker_obj.history(period="max", auto_adjust=True)
        
        if hist is None or hist.empty or "Close" not in hist.columns:
            return pd.Series(dtype=float)
            
        serie = hist["Close"].copy()
        if not isinstance(serie.index, pd.DatetimeIndex):
            serie.index = pd.to_datetime(serie.index, errors='coerce')
        serie = serie[~serie.index.isna()]
        
        if len(serie) > 0 and serie.index.min().year < 1990:
            logger.warning(f"⚠️ Histórico de {ticker} tiene fechas sospechosas. Descartando.")
            return pd.Series(dtype=float)
            
        if ticker.upper().endswith(".L") and not serie.empty:
            if serie.mean() > 100:
                serie = serie / 100
                logger.info(f"💷 Precios históricos de {ticker} corregidos de peniques a libras")
                
        if serie.index.tz is not None:
            serie.index = serie.index.tz_localize(None)
            
        return serie.astype(float)
    except Exception as e:
        logger.warning(f"Error histórico {ticker}: {e}")
        return pd.Series(dtype=float)

@st.cache_data(ttl=3600, show_spinner=False)
def obtener_dividendos(ticker: str) -> pd.Series:
    try:
        divs = yf.Ticker(ticker).dividends
        if not divs.empty:
            divs.index = pd.to_datetime(divs.index).tz_localize(None)
            if ticker.upper().endswith(".L"):
                divs = divs / 100
                logger.info(f"💷 Dividendos de {ticker} convertidos de peniques a libras")
        return divs
    except Exception:
        return pd.Series()

@st.cache_data(ttl=3600, show_spinner=False)
def obtener_splits_df(ticker: str) -> pd.Series:
    try:
        splits = yf.Ticker(ticker).splits
        if not splits.empty:
            splits.index = pd.to_datetime(splits.index).tz_localize(None)
        return splits
    except Exception:
        return pd.Series()

@st.cache_data(ttl=86400, show_spinner=False)
def obtener_noticias(ticker: str) -> list:
    try:
        return yf.Ticker(ticker).news or []
    except Exception:
        return []

@st.cache_data(ttl=86400, show_spinner=False)
def obtener_calendar(ticker: str) -> dict:
    try:
        return yf.Ticker(ticker).calendar or {}
    except Exception:
        return {}

@st.cache_data(ttl=86400, show_spinner=False)
def obtener_proximos_resultados(ticker: str) -> dict:
    resultado = {"fechas_futuras": [], "fechas_pasadas": [], "fuente": None, "error": None}
    
    try:
        ticker_yf = yf.Ticker(ticker)
        calendar = ticker_yf.calendar
        if calendar is not None and not (hasattr(calendar, 'empty') and calendar.empty):
            earnings_date = None
            if isinstance(calendar, dict):
                earnings_date = calendar.get("Earnings Date") or calendar.get("earningsDate")
            elif isinstance(calendar, pd.DataFrame):
                if "Earnings Date" in calendar.index:
                    earnings_date = calendar.loc["Earnings Date"].values[0]
                elif "Value" in calendar.columns:
                    try:
                        earnings_date = calendar.loc["Earnings Date", "Value"]
                    except:
                        pass
                        
            if earnings_date is not None:
                fechas = []
                if isinstance(earnings_date, (list, tuple)):
                    for ed in earnings_date:
                        try:
                            if hasattr(ed, 'to_pydatetime'): fechas.append(ed.to_pydatetime())
                            else: fechas.append(pd.Timestamp(ed).to_pydatetime())
                        except: pass
                else:
                    try:
                        if hasattr(earnings_date, 'to_pydatetime'): fechas.append(earnings_date.to_pydatetime())
                        else: fechas.append(pd.Timestamp(earnings_date).to_pydatetime())
                    except: pass
                    
                if fechas:
                    hoy = pd.Timestamp.today().normalize()
                    resultado["fechas_futuras"] = [f for f in fechas if pd.Timestamp(f) >= hoy]
                    resultado["fechas_pasadas"] = [f for f in fechas if pd.Timestamp(f) < hoy]
                    resultado["fuente"] = "yfinance (calendar)"
                    return resultado
    except Exception as e:
        logger.warning(f"⚠️ yfinance calendar falló para {ticker}: {e}")

    try:
        earnings = yf.Ticker(ticker).earnings_dates
        if earnings is not None and not earnings.empty:
            fechas = []
            hoy = pd.Timestamp.today().normalize()
            for idx, row in earnings.iterrows():
                try:
                    fecha = pd.Timestamp(idx)
                    fechas.append(fecha.to_pydatetime())
                except: pass
            if fechas:
                resultado["fechas_futuras"] = [f for f in fechas if pd.Timestamp(f) >= hoy]
                resultado["fechas_pasadas"] = [f for f in fechas if pd.Timestamp(f) < hoy]
                resultado["fuente"] = "yfinance (earnings_dates)"
                return resultado
    except Exception as e:
        logger.warning(f"⚠️ yfinance earnings_dates falló para {ticker}: {e}")

    if "datos" in st.session_state:
        for pos in st.session_state.datos.get("cartera", []):
            if pos.get("ticker") == ticker and "fechas_resultados_manuales" in pos:
                fechas_manuales = pos["fechas_resultados_manuales"]
                if fechas_manuales:
                    hoy = pd.Timestamp.today().normalize()
                    fechas = [pd.Timestamp(f).to_pydatetime() for f in fechas_manuales]
                    resultado["fechas_futuras"] = [f for f in fechas if pd.Timestamp(f) >= hoy]
                    resultado["fechas_pasadas"] = [f for f in fechas if pd.Timestamp(f) < hoy]
                    resultado["fuente"] = "Manual (guardada)"
                    return resultado
                    
    resultado["error"] = "No se pudo obtener automáticamente. Usa el formulario manual o consulta las fuentes externas."
    return resultado

@st.cache_data(ttl=3600, show_spinner=False)
def obtener_historico_precios(ticker: str, period: str = "5y") -> pd.Series:
    try:
        df = yf.Ticker(ticker).history(period=period)
        return df["Close"].ffill() if not df.empty else pd.Series(dtype=float)
    except Exception:
        return pd.Series(dtype=float)


# ==========================================
# 💱 SISTEMA DE DIVISAS
# ==========================================
@st.cache_data(ttl=300, show_spinner=False)
def obtener_tipo_cambio(divisa_origen: str, divisa_destino: str) -> float:
    if divisa_origen == divisa_destino:
        return 1.0
    try:
        if divisa_origen == "USD":
            ticker_par = f"USD{divisa_destino}=X"
            try:
                info = yf.Ticker(ticker_par).info
                precio = info.get("regularMarketPrice") or info.get("previousClose") or 0
                if precio and float(precio) > 0: return float(precio)
            except: pass
            ticker_par_inv = f"{divisa_destino}USD=X"
            try:
                info = yf.Ticker(ticker_par_inv).info
                precio = info.get("regularMarketPrice") or info.get("previousClose") or 0
                if precio and float(precio) > 0: return 1.0 / float(precio)
            except: pass
            
        if divisa_destino == "USD":
            ticker_par = f"{divisa_origen}USD=X"
            try:
                info = yf.Ticker(ticker_par).info
                precio = info.get("regularMarketPrice") or info.get("previousClose") or 0
                if precio and float(precio) > 0: return float(precio)
            except: pass
            
        ticker_origen = f"{divisa_origen}USD=X"
        info_origen = yf.Ticker(ticker_origen).info
        precio_origen = info_origen.get("regularMarketPrice") or info_origen.get("previousClose") or 0
        
        ticker_destino = f"{divisa_destino}USD=X"
        info_destino = yf.Ticker(ticker_destino).info
        precio_destino = info_destino.get("regularMarketPrice") or info_destino.get("previousClose") or 0
        
        if precio_origen and precio_destino and float(precio_destino) > 0:
            resultado = float(precio_origen) / float(precio_destino)
            if resultado > 50: resultado = resultado / 100
            return resultado
        return 1.0
    except Exception as e:
        logger.error(f"💱 Error en tipo de cambio: {e}")
        return 1.0

@st.cache_data(ttl=86400, show_spinner=False)
def detectar_divisa_inteligente(ticker: str) -> str:
    ticker_upper = ticker.upper().strip()
    for sufijo, divisa in SUFIJO_A_DIVISA.items():
        if ticker_upper.endswith(sufijo.upper()):
            return divisa
    try:
        info = obtener_info_ticker(ticker)
        exchange = info.get("exchange", "") or info.get("fullExchangeName", "")
        if exchange:
            for key_exchange, divisa in EXCHANGE_A_DIVISA.items():
                if key_exchange.upper() in exchange.upper():
                    return divisa
        currency = info.get("currency", "")
        if currency:
            currency_upper = currency.upper()
            if currency_upper in DIVISAS_INFO: return currency_upper
            variantes = {"GBX": "GBP", "GBP": "GBP", "GBp": "GBP", "USX": "USD", "EUR": "EUR"}
            if currency_upper in variantes: return variantes[currency_upper]
    except Exception as e:
        logger.warning(f"Error detectando divisa para {ticker}: {e}")
    return "USD"

def detectar_pais_fiscal(ticker: str, info_yf: dict = None) -> str:
    try:
        if info_yf is None:
            info_yf = yf.Ticker(ticker).info
        country = info_yf.get('country', '').lower()
        if country:
            mapa_paises = {
                'spain': 'España', 'españa': 'España', 'united states': 'EE.UU.', 'usa': 'EE.UU.', 
                'united states of america': 'EE.UU.', 'united kingdom': 'Reino Unido', 'uk': 'Reino Unido',
                'germany': 'Alemania', 'france': 'Francia', 'italy': 'Italia', 'netherlands': 'Países Bajos', 
                'switzerland': 'Suiza', 'portugal': 'Portugal', 'belgium': 'Bélgica', 'sweden': 'Suecia',
                'canada': 'Canadá', 'japan': 'Japón', 'australia': 'Australia', 'ireland': 'Irlanda'
            }
            for key, pais in mapa_paises.items():
                if key in country: return pais
                
        exchange = info_yf.get('exchange', '').upper()
        mapa_exchanges = {
            'MCE': 'España', 'MAD': 'España', 'MC': 'España', 'NMS': 'EE.UU.', 'NAS': 'EE.UU.', 
            'NYQ': 'EE.UU.', 'PCX': 'EE.UU.', 'LSE': 'Reino Unido', 'IOB': 'Reino Unido',
            'GER': 'Alemania', 'FRA': 'Francia', 'PAR': 'Francia', 'MIL': 'Italia', 'AMS': 'Países Bajos', 
            'EBS': 'Suiza', 'LIS': 'Portugal', 'BRU': 'Bélgica', 'STO': 'Suecia', 'TOR': 'Canadá', 
            'VAN': 'Canadá', 'TKS': 'Japón', 'ASX': 'Australia', 'IRE': 'Irlanda'
        }
        if exchange in mapa_exchanges: return mapa_exchanges[exchange]
        
        if '.MC' in ticker.upper(): return 'España'
        if '.L' in ticker.upper(): return 'Reino Unido'
        if '.DE' in ticker.upper(): return 'Alemania'
        if '.PA' in ticker.upper(): return 'Francia'
        if '.MI' in ticker.upper(): return 'Italia'
        if '.AS' in ticker.upper(): return 'Países Bajos'
        if '.SW' in ticker.upper(): return 'Suiza'
        if '.PT' in ticker.upper(): return 'Portugal'
        if '.BR' in ticker.upper(): return 'Bélgica'
        if '.ST' in ticker.upper(): return 'Suecia'
        if '.TO' in ticker.upper() or '.V' in ticker.upper(): return 'Canadá'
        if '.T' in ticker.upper(): return 'Japón'
        if '.AX' in ticker.upper(): return 'Australia'
        if '.IR' in ticker.upper(): return 'Irlanda'
        
        currency = info_yf.get('currency', '').upper()
        mapa_divisas = {'EUR': 'España', 'USD': 'EE.UU.', 'GBP': 'Reino Unido', 'CHF': 'Suiza', 'CAD': 'Canadá', 'JPY': 'Japón', 'AUD': 'Australia'}
        if currency in mapa_divisas: return mapa_divisas[currency]
        
        return 'EE.UU.'
    except Exception as e:
        logger.warning(f"No se pudo detectar país fiscal para {ticker}: {e}")
        return 'EE.UU.'

def obtener_divisa_ticker(ticker: str) -> str:
    if "datos" in st.session_state:
        for pos in st.session_state.datos.get("cartera", []):
            if pos.get("ticker") == ticker and "divisa" in pos and pos["divisa"] in DIVISAS_INFO:
                return pos["divisa"]
    return detectar_divisa_inteligente(ticker)

def convertir_a_divisa_base(cantidad: float, divisa_origen: str, divisa_base: str) -> float:
    if cantidad == 0 or divisa_origen == divisa_base:
        return cantidad
    tipo_cambio = obtener_tipo_cambio(divisa_origen, divisa_base)
    return cantidad * tipo_cambio
# ==========================================
# 🚀 PRE-CARGA PARALELA DE PRECIOS
# ==========================================
def precargar_precios_cartera(cartera: list) -> dict:
    """
    Descarga los precios actuales de todos los tickers de la cartera en paralelo.
    Devuelve un dict {ticker: precio_actual}.
    Usa ThreadPoolExecutor para maximizar velocidad.
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed
    
    tickers = list(set(pos["ticker"] for pos in cartera if pos.get("estado") == "abierta"))
    
    if not tickers:
        return {}
    
    resultados = {}
    
    def _obtener_precio(ticker: str) -> tuple:
        try:
            precio = obtener_precio_actual(ticker)
            return (ticker, precio)
        except Exception as e:
            logger.warning(f"Error pre-cargando precio de {ticker}: {e}")
            return (ticker, 0.0)
    
    # Descargar en paralelo con hasta 8 hilos
    with ThreadPoolExecutor(max_workers=min(3, len(tickers))) as executor:
        futures = {executor.submit(_obtener_precio, t): t for t in tickers}
        for future in as_completed(futures):
            ticker, precio = future.result()
            resultados[ticker] = precio
    
    logger.info(f"✅ Pre-cargados {len(resultados)} precios en paralelo")
    return resultados