"""
Módulo de la barra lateral de navegación.
v5.0 - Selectores gestionados desde app_juan.py
"""
import streamlit as st


def mostrar_sidebar(cartera: list, usuario_actual: str, es_admin: bool, nombre_completo: str):
    """Renderiza la barra lateral sin selectores ni versión (se gestionan desde app_juan.py)."""
    # Usuario y logout
    col_user, col_logout = st.sidebar.columns([3, 1])
    with col_user:
        emoji_admin = "👑" if es_admin else "👤"
        st.markdown(f"{emoji_admin} **{nombre_completo}**")
    with col_logout:
        if st.button("🚪", key="btn_logout", help="Cerrar sesión"):
            for key in ["usuario_actual", "es_admin", "nombre_completo", "primer_login",
                        "archivo_cartera", "datos", "vista_actual", "clave_maestra_usuario",
                        "password_temporal_login", "password_usuario"]:
                if key in st.session_state:
                    del st.session_state[key]
            st.rerun()

    st.sidebar.divider()

    # Navegación
    st.sidebar.title("🧭 Navegación")

    if "vista_actual" not in st.session_state:
        st.session_state.vista_actual = "📊 Mi Cartera"
    if "ticker_seleccionado_sidebar" not in st.session_state:
        st.session_state.ticker_seleccionado_sidebar = "-- Elige una empresa --"

    def cambiar_vista_seccion(seccion):
        st.session_state.vista_actual = seccion
        st.session_state.ticker_seleccionado_sidebar = "-- Elige una empresa --"

    cartera_abierta = [pos for pos in cartera if pos.get("estado") == "abierta"]

    st.sidebar.markdown("**📂 Secciones**")
    col1, col2 = st.sidebar.columns(2)

    with col1:
        if st.button("📊 Cartera", key="btn_cartera", width='stretch',
                     type="primary" if st.session_state.vista_actual == "📊 Mi Cartera" and st.session_state.ticker_seleccionado_sidebar == "-- Elige una empresa --" else "secondary"):
            cambiar_vista_seccion("📊 Mi Cartera")
            st.rerun()

        if st.button("💰 Dividendos", key="btn_dividendos", width='stretch',
                     type="primary" if st.session_state.vista_actual == "💰 Dividendos" and st.session_state.ticker_seleccionado_sidebar == "-- Elige una empresa --" else "secondary"):
            cambiar_vista_seccion("💰 Dividendos")
            st.rerun()

        if st.button("🧾 Renta", key="btn_renta", width='stretch',
                     type="primary" if st.session_state.vista_actual == "🧾 Renta" else "secondary"):
            cambiar_vista_seccion("🧾 Renta")
            st.rerun()

    with col2:
        if st.button("⚙️ Gestión", key="btn_gestionar", width='stretch',
                     type="primary" if st.session_state.vista_actual == "⚙️ Gestión" and st.session_state.ticker_seleccionado_sidebar == "-- Elige una empresa --" else "secondary"):
            cambiar_vista_seccion("⚙️ Gestión")
            st.rerun()

        if st.button("📜 Historial", key="btn_historial", width='stretch',
                     type="primary" if st.session_state.vista_actual == "📜 Historial" and st.session_state.ticker_seleccionado_sidebar == "-- Elige una empresa --" else "secondary"):
            cambiar_vista_seccion("📜 Historial")
            st.rerun()

        if st.button("📚 Glosario", key="btn_glosario", width='stretch',
                     type="primary" if st.session_state.vista_actual == "📚 Glosario" else "secondary"):
            cambiar_vista_seccion("📚 Glosario")
            st.rerun()