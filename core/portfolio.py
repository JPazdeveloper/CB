"""
Módulo de lógica de cartera y cálculos financieros.
Incluye métricas de rendimiento, riesgo, análisis técnico y gestión de posiciones.
v5.0 - Con caché automática de métricas de riesgo
"""
import pandas as pd
import numpy as np
import yfinance as yf
import streamlit as st
from datetime import datetime, timedelta

from config.settings import logger
from core.market_data import obtener_splits_df, obtener_historico_precios


# ==========================================
# ⏱️ CONSTANTES DE CACHÉ DE MÉTRICAS
# ==========================================
METRICAS_TTL_DIAS = 7          # Recalcular si han pasado más de 7 días
METRICAS_PRECIO_UMBRAL = 0.05  # Recalcular si el precio cambió >5%


# ==========================================
# 📅 CÁLCULO DE FECHAS
# ==========================================
def calcular_fecha_inicio(periodo: str, fecha_minima: str = None) -> str:
    hoy = pd.Timestamp.today().normalize()
    periodos = {
        "Todo": None, "5 años": hoy - pd.DateOffset(years=5),
        "1 año": hoy - pd.DateOffset(years=1),
        "Año actual": hoy.replace(month=1, day=1),
        "6 meses": hoy - pd.DateOffset(months=6),
        "1 mes": hoy - pd.DateOffset(months=1),
        "1 semana": hoy - pd.DateOffset(weeks=1),
        "1 día": hoy - pd.DateOffset(days=1)
    }
    fecha = periodos.get(periodo, hoy)
    if fecha is None:
        return fecha_minima if fecha_minima else str((hoy - pd.DateOffset(years=5)).date())
    if fecha_minima:
        fecha = max(fecha, pd.Timestamp(fecha_minima))
    return str(fecha.date())


# ==========================================
# 📊 MÉTRICAS DE POSICIÓN
# ==========================================
def calcular_metricas_posicion(acciones: float, precio_compra: float, precio_actual: float) -> dict:
    valor_invertido = acciones * precio_compra
    valor_mercado = acciones * precio_actual
    pnl = valor_mercado - valor_invertido
    rendimiento = (pnl / valor_invertido * 100) if valor_invertido > 0 else 0
    return {
        "valor_invertido": valor_invertido, "valor_mercado": valor_mercado,
        "pnl": pnl, "rendimiento": rendimiento
    }


# ==========================================
# 📉 MÉTRICAS DE RIESGO (CÁLCULO PURO)
# ==========================================
def calcular_volatilidad_anualizada(precios: pd.Series, ventana: int = 252) -> float:
    if precios.empty or len(precios) < ventana:
        return 0.0
    try:
        return float(precios.pct_change().dropna().std() * np.sqrt(252))
    except Exception:
        return 0.0


def calcular_drawdown_maximo(precios: pd.Series) -> float:
    if precios.empty or len(precios) < 2:
        return 0.0
    try:
        rendimientos_acum = (1 + precios.pct_change()).cumprod()
        return float(((rendimientos_acum - rendimientos_acum.cummax()) / rendimientos_acum.cummax()).min())
    except Exception:
        return 0.0


def calcular_sharpe(precios: pd.Series, tasa_libre_riesgo: float = 0.045) -> float:
    if precios.empty or len(precios) < 252:
        return 0.0
    try:
        rendimientos = precios.pct_change().dropna()
        vol_anual = rendimientos.std() * np.sqrt(252)
        return float((rendimientos.mean() * 252 - tasa_libre_riesgo) / vol_anual) if vol_anual > 0 else 0.0
    except Exception:
        return 0.0


def calcular_beta(ticker: str, precios_ticker: pd.Series = None, benchmark: pd.Series = None) -> float:
    try:
        end_date = pd.Timestamp.today()
        start_date = end_date - pd.DateOffset(years=5)
        ticker_obj = yf.Ticker(ticker)
        df_ticker = ticker_obj.history(start=str(start_date.date()), end=str(end_date.date()), auto_adjust=True)
        benchmark_obj = yf.Ticker("^GSPC")
        df_benchmark = benchmark_obj.history(start=str(start_date.date()), end=str(end_date.date()), auto_adjust=True)
        if df_ticker.empty or df_benchmark.empty:
            return 0.0
        def get_close(df, symbol):
            if isinstance(df, pd.Series): return df
            if isinstance(df.columns, pd.MultiIndex): return df[("Close", symbol)]
            if symbol in df.columns: return df[symbol]
            if "Close" in df.columns: return df["Close"]
            return pd.Series()
        close_ticker = get_close(df_ticker, ticker)
        close_benchmark = get_close(df_benchmark, "^GSPC")
        df_aligned = pd.DataFrame({"ticker": close_ticker, "benchmark": close_benchmark}).dropna()
        df_monthly = df_aligned.resample('ME').last().dropna()
        if len(df_monthly) < 48:
            return 0.0
        returns = df_monthly.pct_change().dropna()
        if len(returns) < 36:
            return 0.0
        cov = returns["ticker"].cov(returns["benchmark"])
        var = returns["benchmark"].var()
        if var == 0 or pd.isna(var) or pd.isna(cov):
            return 0.0
        beta = float(cov / var)
        return round(beta, 2) if -3 < beta < 4 else 0.0
    except Exception as e:
        logger.error(f"Error calculando beta {ticker}: {e}")
        return 0.0


def interpretar_riesgo(volatilidad: float, beta: float, drawdown: float) -> tuple:
    score = 0
    if volatilidad > 0.4: score += 2
    elif volatilidad > 0.25: score += 1
    if beta > 1.3: score += 2
    elif beta > 1.0: score += 1
    if drawdown < -0.5: score += 2
    elif drawdown < -0.3: score += 1
    if score >= 5:
        return "🔴", "#ef5350", "Alto riesgo"
    elif score >= 2:
        return "🟡", "#ff9800", "Riesgo medio"
    else:
        return "🟢", "#26a69a", "Bajo riesgo"


# ==========================================
# 🔄 CACHÉ AUTOMÁTICA DE MÉTRICAS POR POSICIÓN
# ==========================================
def _necesita_recalculo(pos: dict, precio_actual: float) -> bool:
    """Determina si las métricas de una posición necesitan recalcularse."""
    cache = pos.get("_metricas_cache", {})
    if not cache:
        return True
    # Condición 1: Han pasado más de 7 días
    ultima_fecha = cache.get("fecha_calculo", "")
    if ultima_fecha:
        try:
            dias_transcurridos = (datetime.now() - datetime.fromisoformat(ultima_fecha)).days
            if dias_transcurridos > METRICAS_TTL_DIAS:
                return True
        except (ValueError, TypeError):
            return True
    else:
        return True
    # Condición 2: El precio cambió más del 5%
    precio_cache = cache.get("precio_referencia", 0)
    if precio_cache > 0 and precio_actual > 0:
        variacion = abs(precio_actual - precio_cache) / precio_cache
        if variacion > METRICAS_PRECIO_UMBRAL:
            return True
    return False


def obtener_metricas_cached(pos: dict, precio_actual: float) -> dict:
    """
    Obtiene las métricas de riesgo de una posición.
    Usa caché si está vigente, recalcula automáticamente si no.
    Devuelve dict con: vol, dd, sharpe, beta
    """
    if not _necesita_recalculo(pos, precio_actual):
        cache = pos["_metricas_cache"]
        return {
            "vol": cache.get("vol", 0.0),
            "dd": cache.get("dd", 0.0),
            "sharpe": cache.get("sharpe", 0.0),
            "beta": cache.get("beta", 0.0),
        }
    # Recalcular
    ticker = pos["ticker"]
    precios = obtener_historico_precios(ticker, "5y")
    metricas = {
        "vol": calcular_volatilidad_anualizada(precios),
        "dd": calcular_drawdown_maximo(precios),
        "sharpe": calcular_sharpe(precios),
        "beta": calcular_beta(ticker, precios),
    }
    # Guardar en caché dentro de la posición
    pos["_metricas_cache"] = {
        "fecha_calculo": datetime.now().isoformat(),
        "precio_referencia": precio_actual,
        "vol": metricas["vol"],
        "dd": metricas["dd"],
        "sharpe": metricas["sharpe"],
        "beta": metricas["beta"],
    }
    logger.info(f"📊 Métricas recalculadas para {ticker}")
    return metricas


# ==========================================
# 📈 ANÁLISIS TÉCNICO
# ==========================================
def calcular_sma(precios: pd.Series, ventana: int) -> pd.Series:
    return precios.rolling(window=ventana, min_periods=1).mean()


def calcular_bollinger(precios: pd.Series, ventana: int = 20, desv: float = 2.0) -> tuple:
    media = precios.rolling(window=ventana, min_periods=1).mean()
    std = precios.rolling(window=ventana, min_periods=1).std()
    return media, media + (std * desv), media - (std * desv)


# ==========================================
# 🔄 GESTIÓN DE SPLITS
# ==========================================
def detectar_splits_pendientes(pos: dict) -> list:
    splits = obtener_splits_df(pos["ticker"])
    if splits.empty:
        return []
    splits_aplicados = set(pos.get("splits_aplicados", []))
    fecha_compra = pd.Timestamp(pos.get("fecha_compra", "2000-01-01"))
    return [
        {"fecha": str(fecha.date()), "ratio": float(ratio)}
        for fecha, ratio in splits.items()
        if fecha >= fecha_compra and str(fecha.date()) not in splits_aplicados
    ]


def aplicar_split_a_posicion(pos: dict, fecha_split: str, ratio: float):
    pos["acciones"] *= ratio
    pos["precio_compra"] /= ratio
    for compra in pos.get("movimientos", []):
        if compra.get("tipo") == "COMPRA" and str(compra.get("fecha", "")) <= fecha_split:
            compra["acciones"] *= ratio
            compra["precio"] /= ratio
    if "splits_aplicados" not in pos:
        pos["splits_aplicados"] = []
    pos["splits_aplicados"].append(fecha_split)
    # Invalidar caché de métricas tras split
    pos.pop("_metricas_cache", None)


# ==========================================
# 📅 CÁLCULO DE ACCIONES EN FECHA
# ==========================================
@st.cache_data(ttl=3600, show_spinner=False)
def estimar_acciones_en_fecha(ticker: str, movimientos: list, fecha_objetivo: str) -> float:
    fecha_obj = pd.Timestamp(fecha_objetivo)
    acciones = 0.0
    splits = obtener_splits_df(ticker)
    movimientos_ordenados = sorted(movimientos, key=lambda x: x.get("fecha", ""))
    for mov in movimientos_ordenados:
        fecha_mov = pd.Timestamp(mov.get("fecha", "2000-01-01"))
        if fecha_mov > fecha_obj:
            break
        tipo = mov.get("tipo", "COMPRA")
        acc_mov = float(mov.get("acciones", 0))
        for fecha_split, ratio in splits.items():
            if fecha_mov <= pd.Timestamp(fecha_split) <= fecha_obj:
                acc_mov *= float(ratio)
        if tipo == "COMPRA":
            acciones += acc_mov
        elif tipo == "VENTA":
            acciones -= acc_mov
    return max(0.0, acciones)


# ==========================================
# 🔄 RECÁLCULO DE POSICIÓN
# ==========================================
def recalcular_posicion_desde_movimientos(pos: dict) -> dict:
    movimientos = pos.get("movimientos", [])
    if not movimientos:
        pos["acciones"] = 0.0
        pos["precio_compra"] = 0.0
        pos["estado"] = "cerrada"
        return pos
    movimientos_ordenados = sorted(movimientos, key=lambda x: x.get("fecha", ""))
    total_acciones = 0.0
    coste_total = 0.0
    primera_fecha = None
    for mov in movimientos_ordenados:
        tipo = mov.get("tipo", "COMPRA")
        acciones = float(mov.get("acciones", 0))
        precio = float(mov.get("precio", 0))
        comision = float(mov.get("comision", 0))
        fecha = mov.get("fecha", "")
        if primera_fecha is None or (fecha and fecha < primera_fecha):
            primera_fecha = fecha
        if tipo == "COMPRA":
            coste_total += (acciones * precio) + comision
            total_acciones += acciones
        elif tipo == "VENTA":
            if total_acciones > 0:
                precio_medio_actual = coste_total / total_acciones if total_acciones > 0 else 0
                coste_reducido = precio_medio_actual * acciones
                coste_total -= coste_reducido
                total_acciones -= acciones
    pos["acciones"] = max(0.0, total_acciones)
    pos["precio_compra"] = coste_total / total_acciones if total_acciones > 0 else 0.0
    pos["estado"] = "abierta" if total_acciones > 0.01 else "cerrada"
    if primera_fecha:
        pos["fecha_compra"] = primera_fecha
    # Invalidar caché de métricas tras recálculo de movimientos
    pos.pop("_metricas_cache", None)
    return pos