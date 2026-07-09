# 🚀 VERSIÓN 5.0: Arquitectura modular + Clave Maestra + UX Fluida

# Parchear ConnectionResetError en Python 3.14 + Windows
# Esto soluciona tanto el spam en terminal como el bloqueo de Ctrl+C
import sys
if sys.platform == "win32":
    import asyncio.proactor_events
    import logging

    _original_call_connection_lost = asyncio.proactor_events._ProactorBasePipeTransport._call_connection_lost

    def _patched_call_connection_lost(self, exc):
        try:
            _original_call_connection_lost(self, exc)
        except ConnectionResetError:
            pass  # Silenciar sin romper el signal handler

    asyncio.proactor_events._ProactorBasePipeTransport._call_connection_lost = _patched_call_connection_lost
    logging.getLogger("asyncio").setLevel(logging.CRITICAL)

# Suprimir warnings internos de yfinance
import logging
logging.getLogger("yfinance").setLevel(logging.ERROR)

import streamlit as st

from config.constants import DIVISA_BASE_DEFAULT, DIVISAS_INFO
from core.storage import cargar_datos, guardar_datos
from ui.login import mostrar_login, mostrar_cambio_password_obligatorio
from ui.sidebar import mostrar_sidebar
from ui.views.glossary import mostrar_glosario
from ui.views.history import mostrar_historial
from ui.views.dividends import mostrar_dividendos
from ui.views.tax import mostrar_renta
from ui.views.dashboard import mostrar_dashboard
from ui.views.management import mostrar_gestion
from ui.views.position import mostrar_posicion
from ui.views.edit_movements import mostrar_editar_movimientos

# ==========================================
# 🔧 CONFIGURACIÓN INICIAL
# ==========================================
st.set_page_config(page_title="Mi Cartera Bursátil", page_icon="📈", layout="wide")

# ==========================================
# 🔐 CONTROL DE ACCESO
# ==========================================
if "usuario_actual" not in st.session_state:
    if mostrar_login():
        st.rerun()
    st.stop()

if st.session_state.get("primer_login", False):
    if mostrar_cambio_password_obligatorio():
        st.rerun()
    st.stop()

usuario_actual = st.session_state.usuario_actual
es_admin = st.session_state.get("es_admin", False)
nombre_completo = st.session_state.get("nombre_completo", usuario_actual)

# ==========================================
# 📂 CARGA DE DATOS
# ==========================================
if "datos" not in st.session_state:
    st.session_state.datos = cargar_datos()

cartera = st.session_state.datos["cartera"]
cartera_abierta = [pos for pos in cartera if pos.get("estado") == "abierta"]
cartera_cerrada = [pos for pos in cartera if pos.get("estado") == "cerrada"]
divisa_base = st.session_state.datos.get("divisa_base", DIVISA_BASE_DEFAULT)

# ==========================================
# 🎨 SIDEBAR (navegación + usuario)
# ==========================================
mostrar_sidebar(cartera, usuario_actual, es_admin, nombre_completo)

# ==========================================
# 📈 SELECTOR DE POSICIÓN (en sidebar, orden correcto)
# ==========================================
tickers_en_cartera = [pos["ticker"] for pos in cartera_abierta]

st.sidebar.markdown("---")
st.sidebar.markdown("**📈 Mis posiciones**")

if len(cartera) > 0:
    def on_change_ticker():
        sel = st.session_state.ticker_seleccionado_sidebar
        if sel != "-- Elige una empresa --":
            st.session_state.vista_actual = f"POSICION_{sel}"
        else:
            st.session_state.vista_actual = "📊 Mi Cartera"

    st.sidebar.selectbox(
        "Selecciona una empresa:",
        ["-- Elige una empresa --"] + tickers_en_cartera,
        key="ticker_seleccionado_sidebar",
        on_change=on_change_ticker,
        label_visibility="collapsed"
    )
else:
    st.sidebar.caption("_Aún no tienes posiciones_")

# ==========================================
# 💱 SELECTOR DE DIVISA (en sidebar, orden correcto)
# ==========================================
st.sidebar.markdown("---")
st.sidebar.markdown("**💱 Divisa de la cartera**")

divisa_base_options = [f"{k} - {v['nombre']} ({v['simbolo']})" for k, v in DIVISAS_INFO.items()]
divisa_base_labels = list(DIVISAS_INFO.keys())
indice_actual = divisa_base_labels.index(divisa_base) if divisa_base in divisa_base_labels else 0

nueva_divisa = st.sidebar.selectbox(
    "Mostrar totales en:",
    divisa_base_options,
    index=indice_actual,
    key="selector_divisa_base",
    label_visibility="collapsed"
)

nueva_divisa_codigo = divisa_base_labels[divisa_base_options.index(nueva_divisa)]
if nueva_divisa_codigo != divisa_base:
    st.session_state.datos["divisa_base"] = nueva_divisa_codigo
    guardar_datos(st.session_state.datos)
    st.rerun()

# ==========================================
# 📌 VERSIÓN (al final del sidebar)
# ==========================================
st.sidebar.markdown("---")
st.sidebar.caption("📌 Versión 5.0")

# ==========================================
# 🚀 CONTENEDOR DINÁMICO CON LIMPIEZA INSTANTÁNEA
# ==========================================
main_area = st.empty()

with main_area.container():
    st.title("📈 Mi Cartera Bursátil")

    vista_actual = st.session_state.get("vista_actual", "📊 Mi Cartera")

    with st.spinner("Cargando sección..."):
        if vista_actual == "📊 Mi Cartera":
            mostrar_dashboard(cartera, cartera_abierta, divisa_base, st.session_state.datos)

        elif vista_actual == "⚙️ Gestión":
            mostrar_gestion(cartera, cartera_abierta, cartera_cerrada, divisa_base, usuario_actual, es_admin, st.session_state.datos)

        elif vista_actual == "💰 Dividendos":
            mostrar_dividendos(cartera, divisa_base)

        elif vista_actual == "📜 Historial":
            mostrar_historial(st.session_state.datos, divisa_base)

        elif vista_actual.startswith("EDITAR_MOV_"):
            ticker_edit = vista_actual.replace("EDITAR_MOV_", "")
            mostrar_editar_movimientos(ticker_edit, cartera, divisa_base, st.session_state.datos)

        elif vista_actual.startswith("POSICION_"):
            ticker_actual = vista_actual.replace("POSICION_", "")
            mostrar_posicion(ticker_actual, cartera, divisa_base, st.session_state.datos)

        elif vista_actual == "📚 Glosario":
            mostrar_glosario()

        elif vista_actual == "🧾 Renta":
            mostrar_renta(cartera, divisa_base)