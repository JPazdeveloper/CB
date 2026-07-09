"""
Módulo de pantallas de autenticación.
v5.0 - Login limpio sin textos de ayuda
"""
import streamlit as st
from config.settings import logger
from core.auth import verificar_login, cambiar_password, obtener_clave_maestra, PASSWORD_INICIAL
from core.market_data import precargar_precios_cartera
from core.storage import cargar_datos


def mostrar_login() -> bool:
    """Muestra la pantalla de login limpia. Devuelve True si el login fue exitoso."""
    st.markdown("""
    <div style='text-align: center; padding: 2rem 0;'>
    <h1>🔐 Mi Cartera Bursátil</h1>
    </div>
    """, unsafe_allow_html=True)

    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        with st.form("form_login"):
            username = st.text_input("👤 Usuario", key="login_username")
            password = st.text_input("🔑 Contraseña", type="password", key="login_password")
            submit = st.form_submit_button("🚀 Iniciar sesión", width='stretch', type="primary")

            if submit:
                if not username or not password:
                    st.error("❌ Completa todos los campos")
                    return False

                resultado = verificar_login(username, password)

                if resultado:
                    st.session_state.usuario_actual = resultado["username"]
                    st.session_state.es_admin = resultado["es_admin"]
                    st.session_state.nombre_completo = resultado["nombre_completo"]
                    st.session_state.primer_login = resultado["primer_login"]
                    st.session_state.password_usuario = password

                    # Obtener y guardar clave maestra
                    if resultado.get("tiene_clave_maestra", False):
                        try:
                            clave_maestra = obtener_clave_maestra(username, password)
                            st.session_state.clave_maestra_usuario = clave_maestra
                            logger.info(f"✅ Clave maestra obtenida para {username}")
                        except Exception as e:
                            logger.error(f"Error obteniendo clave maestra para {username}: {e}")
                            st.error("❌ Error al obtener la clave de encriptación")
                            return False
                    else:
                        logger.warning(f"⚠️ Usuario {username} no tiene clave maestra. Se migrará automáticamente.")

                    # Pre-carga paralela de precios
                    with st.spinner("📡 Cargando precios de tu cartera..."):
                        datos = cargar_datos()
                        precios_cache = precargar_precios_cartera(datos.get("cartera", []))
                        st.session_state.precios_cache = precios_cache
                        logger.info(f"✅ Cache de precios listo: {len(precios_cache)} tickers")

                    st.success(f"✓ Bienvenido, {resultado['nombre_completo']}")
                    return True
                else:
                    st.error("❌ Usuario o contraseña incorrectos")
                    return False

    return False


def mostrar_cambio_password_obligatorio() -> bool:
    """Muestra la pantalla de cambio obligatorio de contraseña. Devuelve True si se cambió."""
    st.markdown("""
    <div style='text-align: center; padding: 2rem 0;'>
    <h1>🔐 Cambia tu contraseña</h1>
    </div>
    """, unsafe_allow_html=True)

    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        with st.form("form_cambio_password"):
            nueva_password = st.text_input("🔑 Nueva contraseña", type="password", key="cambio_new_pass")
            confirmar_password = st.text_input("🔑 Confirma la contraseña", type="password", key="cambio_confirm_pass")
            submit = st.form_submit_button("💾 Guardar nueva contraseña", width='stretch', type="primary")

            if submit:
                if not nueva_password or not confirmar_password:
                    st.error("❌ Completa todos los campos")
                    return False
                if len(nueva_password) < 4:
                    st.error("❌ La contraseña debe tener al menos 4 caracteres")
                    return False
                if nueva_password != confirmar_password:
                    st.error("❌ Las contraseñas no coinciden")
                    return False
                if nueva_password == PASSWORD_INICIAL:
                    st.error("❌ No puedes usar la contraseña inicial")
                    return False

                password_actual = st.session_state.get("password_usuario")
                if cambiar_password(st.session_state.usuario_actual, nueva_password, password_actual):
                    st.session_state.primer_login = False
                    st.session_state.password_usuario = nueva_password

                    try:
                        clave_maestra = obtener_clave_maestra(st.session_state.usuario_actual, nueva_password)
                        st.session_state.clave_maestra_usuario = clave_maestra
                    except Exception as e:
                        logger.error(f"Error actualizando clave maestra: {e}")

                    st.success("✓ Contraseña cambiada correctamente")
                    return True
                else:
                    st.error("❌ Error al cambiar la contraseña")
                    return False