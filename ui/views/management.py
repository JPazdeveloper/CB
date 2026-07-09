"""
Vista: ⚙️ Gestión de Cartera
Incluye: Añadir/Vender posiciones, Efectivo, Posiciones cerradas,
Borrar cartera, Backup y Gestión de usuarios (admin).
"""
import streamlit as st
import json
import os
from datetime import date, datetime

from utils.formatting import formatear_fecha
from config.constants import DIVISA_BASE_DEFAULT, DIVISAS_INFO
from config.settings import logger
from utils.formatting import formatear_dinero_puro
from core.market_data import (
    detectar_divisa_inteligente, detectar_pais_fiscal,
    obtener_divisa_ticker, obtener_precio_actual, convertir_a_divisa_base,
    obtener_info_ticker
)
from core.portfolio import recalcular_posicion_desde_movimientos
from core.storage import (
    obtener_archivo_cartera, _validar_estructura, guardar_datos, registrar_operacion
)
from core.auth import (
    obtener_todos_usuarios, cambiar_rol_admin, eliminar_usuario,
    crear_usuario, es_ultimo_admin, cambiar_password, verificar_login
)

try:
    import yfinance as yf
except ImportError:
    yf = None


def _fmt(valor, divisa=None, divisa_base=None):
    """Helper local para formateo."""
    return formatear_dinero_puro(valor, divisa if divisa else divisa_base)


# ==========================================
# 🔍 SECCIÓN 1: AÑADIR POSICIÓN
# ==========================================
def _seccion_anadir_posicion(cartera, divisa_base, datos):
    with st.expander("➕ Añadir posición", expanded=False):
        st.markdown("**🔍 Buscar ticker**")
        tab_nombre, tab_directo = st.tabs(["🔎 Buscar por nombre", "✏️ Introducir ticker directo"])
        
        with tab_nombre:
            st.caption("Escribe el nombre de la empresa (ej: 'Apple', 'Microsoft', 'Inditex')")
            nombre_empresa = st.text_input("Nombre de la empresa", placeholder="Microsoft, Apple, Inditex...", key="buscar_empresa")
            with st.expander("ℹ️ Sufijos de mercados"):
                st.markdown("""
                **Mercados principales:**
                - 🇪🇸 España: `.MC` (ej: `MAP.MC` = Mapfre)
                - 🇺🇸 EE.UU.: sin sufijo (ej: `AAPL` = Apple)
                - 🇬🇧 Reino Unido: `.L` (ej: `ZEG.L` = Zegona)
                - 🇩🇪 Alemania: `.DE` (ej: `SIE.DE` = Siemens)
                - 🇫🇷 Francia: `.PA` (ej: `TTE.PA` = TotalEnergies)
                """)
            if st.button("🔍 Buscar", key="btn_buscar"):
                if nombre_empresa and yf:
                    try:
                        with st.spinner("Buscando..."):
                            resultados = yf.Search(nombre_empresa, max_results=30).quotes
                            if resultados:
                                opciones = {}
                                for r in resultados:
                                    if r.get('symbol'):
                                        symbol = r.get('symbol', '')
                                        name = r.get('longname', r.get('shortname', ''))
                                        exchange = r.get('exchange', '')
                                        quote_type = r.get('quoteType', r.get('typeDisp', 'EQUITY'))
                                        emoji = "💼" if quote_type == "MUTUALFUND" else ("📊" if quote_type == "ETF" else ("📈" if quote_type == "EQUITY" else "📦"))
                                        opciones[f"{emoji} {symbol} — {name} ({exchange})"] = symbol
                                st.session_state.opciones_ticker = opciones
                                if not opciones:
                                    st.warning("No se encontraron resultados.")
                                else:
                                    st.success(f"✓ {len(opciones)} resultados encontrados")
                            else:
                                st.warning("No se encontraron resultados.")
                    except Exception as e:
                        logger.error(f"Error búsqueda: {e}")
                        st.error(f"Error al buscar: {e}")
                else:
                    st.warning("Escribe el nombre de una empresa.")
        
        with tab_directo:
            st.caption("Introduce el ticker directamente si lo conoces (ej: `MAP.MC`)")
            ticker_directo = st.text_input("Ticker exacto", placeholder="MAP.MC, AAPL, ZEG.L...", key="ticker_directo_input").upper().strip()
            if st.button("✅ Validar ticker", key="btn_validar_ticker"):
                if ticker_directo and yf:
                    try:
                        with st.spinner(f"Validando {ticker_directo}..."):
                            info = yf.Ticker(ticker_directo).info
                            if info and info.get('symbol'):
                                symbol = info.get('symbol')
                                name = info.get('longName', info.get('shortName', 'Sin nombre'))
                                exchange = info.get('exchange', 'Desconocido')
                                currency = info.get('currency', 'Desconocido')
                                quote_type = info.get('quoteType', 'EQUITY')
                                if quote_type == "MUTUALFUND":
                                    emoji_tipo, texto_tipo = "💼", "Fondo de inversión"
                                elif quote_type == "ETF":
                                    emoji_tipo, texto_tipo = "📊", "ETF"
                                elif quote_type == "EQUITY":
                                    emoji_tipo, texto_tipo = "📈", "Acción"
                                else:
                                    emoji_tipo, texto_tipo = "📦", f"Otro ({quote_type})"
                                pais_detectado = detectar_pais_fiscal(ticker_directo, info)
                                st.session_state.tipo_detectado = "fondo" if quote_type == "MUTUALFUND" else ("etf" if quote_type == "ETF" else "accion")
                                st.session_state.pais_detectado = pais_detectado
                                st.session_state.divisa_detectada_auto = currency
                                st.session_state.opciones_ticker = {f"✅ {emoji_tipo} {symbol} — {name} ({exchange}) [{currency}]": symbol}
                                st.success(f"✓ Ticker válido: **{symbol}** — {name}")
                                st.info(f"{emoji_tipo} **Tipo:** {texto_tipo}\n🌍 **País:** {pais_detectado}\n💱 **Divisa:** {currency}")
                            else:
                                st.error(f"❌ El ticker `{ticker_directo}` no parece válido.")
                                st.session_state.opciones_ticker = {}
                    except Exception as e:
                        logger.error(f"Error validando ticker: {e}")
                        st.error(f"Error al validar: {e}")
                else:
                    st.warning("Introduce un ticker para validar.")
        
        if "opciones_ticker" in st.session_state and st.session_state.opciones_ticker:
            seleccion = st.selectbox("Selecciona el ticker correcto", list(st.session_state.opciones_ticker.keys()), key="sel_ticker")
            if st.button("Usar este ticker", key="btn_usar_ticker"):
                ticker_sel = st.session_state.opciones_ticker[seleccion]
                st.session_state.ticker_seleccionado = ticker_sel
                st.session_state.inp_ticker = ticker_sel
                try:
                    info = yf.Ticker(ticker_sel).info if yf else {}
                    divisa_detectada = detectar_divisa_inteligente(ticker_sel)
                    divisa_labels = list(DIVISAS_INFO.keys())
                    divisa_options = [f"{k} - {v['nombre']} ({v['simbolo']})" for k, v in DIVISAS_INFO.items()]
                    if divisa_detectada in divisa_labels:
                        st.session_state.divisa_nueva_posicion = divisa_options[divisa_labels.index(divisa_detectada)]
                    quote_type = info.get('quoteType', 'EQUITY') if info else 'EQUITY'
                    if quote_type == "MUTUALFUND":
                        st.session_state.tipo_detectado = "fondo"
                    elif quote_type == "ETF":
                        st.session_state.tipo_detectado = "etf"
                    else:
                        st.session_state.tipo_detectado = "accion"
                    st.session_state.pais_detectado = detectar_pais_fiscal(ticker_sel, info)
                except Exception as e:
                    logger.warning(f"No se pudo obtener info de {ticker_sel}: {e}")
                    st.session_state.tipo_detectado = "accion"
                    st.session_state.pais_detectado = "EE.UU."
                st.success(f"✓ Ticker seleccionado: {ticker_sel}")
                st.rerun()
        
        st.markdown("**Introduce los datos**")
        col1, col2, col3, col4, col5 = st.columns(5)
        with col1:
            if "inp_ticker" not in st.session_state and st.session_state.get("ticker_seleccionado"):
                st.session_state.inp_ticker = st.session_state.get("ticker_seleccionado", "")
            ticker = st.text_input("Ticker", placeholder="MSFT", key="inp_ticker").upper()
            if ticker and ticker != st.session_state.get("_ultimo_ticker", ""):
                st.session_state._ultimo_ticker = ticker
                divisa_detectada = detectar_divisa_inteligente(ticker)
                divisa_labels = list(DIVISAS_INFO.keys())
                divisa_options = [f"{k} - {v['nombre']} ({v['simbolo']})" for k, v in DIVISAS_INFO.items()]
                if divisa_detectada in divisa_labels:
                    st.session_state.divisa_nueva_posicion = divisa_options[divisa_labels.index(divisa_detectada)]
        with col2:
            acciones = st.number_input("Acciones", min_value=0.0, step=0.01, format="%.2f", key="inp_acciones")
        with col3:
            precio_compra = st.number_input("Precio de compra", min_value=0.0, step=0.01, format="%.2f", key="inp_precio")
        with col4:
            comision_compra = st.number_input("Comisión broker", min_value=0.0, step=0.01, format="%.2f", value=0.0, key="inp_comision_compra")
        with col5:
            fecha_compra = st.date_input("Fecha de compra", value=date.today(), key="inp_fecha")
        
        posicion_existente = st.checkbox("Es una posición existente (no descuenta efectivo)", key="chk_existente")
        
        divisa_detectada = detectar_divisa_inteligente(ticker) if ticker else "USD"
        divisa_labels = list(DIVISAS_INFO.keys())
        divisa_options = [f"{k} - {v['nombre']} ({v['simbolo']})" for k, v in DIVISAS_INFO.items()]
        indice_divisa = divisa_labels.index(divisa_detectada) if divisa_detectada in divisa_labels else 1
        divisa_seleccionada_label = st.selectbox("💱 Divisa de cotización", divisa_options, index=indice_divisa, key="divisa_nueva_posicion")
        divisa_seleccionada = divisa_labels[divisa_options.index(divisa_seleccionada_label)]
        
        if ticker:
            st.info(f"💱 Ticker **{ticker}** detectado en **{divisa_seleccionada}** ({DIVISAS_INFO[divisa_seleccionada]['nombre']}).")
        
        tipo_detectado = st.session_state.get("tipo_detectado", "accion")
        pais_detectado = st.session_state.get("pais_detectado", "EE.UU.")
        if tipo_detectado == "fondo":
            emoji_tipo, texto_tipo = "💼", "Fondo de inversión"
        elif tipo_detectado == "etf":
            emoji_tipo, texto_tipo = "📊", "ETF"
        else:
            emoji_tipo, texto_tipo = "📈", "Acción"
        st.info(f"{emoji_tipo} **Tipo:** {texto_tipo}\n🌍 **País fiscal:** {pais_detectado}\n💱 **Divisa:** {divisa_seleccionada}")
        pais_fiscal_nuevo = pais_detectado
        
        if st.button("Añadir", key="btn_anadir"):
            if ticker and acciones > 0 and precio_compra > 0:
                coste_total = (acciones * precio_compra) + comision_compra
                efectivo_actual = datos["efectivo"]
                coste_en_base = convertir_a_divisa_base(coste_total, divisa_seleccionada, divisa_base)
                if not posicion_existente and coste_en_base > efectivo_actual:
                    st.error(f"❌ Efectivo insuficiente. Necesitas {_fmt(coste_en_base, divisa_base=divisa_base)} pero tienes {_fmt(efectivo_actual, divisa_base=divisa_base)}")
                else:
                    nuevo_movimiento = {"tipo": "COMPRA", "acciones": acciones, "precio": precio_compra, "comision": comision_compra, "fecha": str(fecha_compra)}
                    encontrado = False
                    for pos in cartera:
                        if pos["ticker"] == ticker:
                            if pos.get("estado") == "abierta":
                                valor_anterior = pos["acciones"] * pos["precio_compra"]
                                pos["precio_compra"] = (valor_anterior + coste_total) / (pos["acciones"] + acciones)
                                pos["acciones"] += acciones
                                if "fecha_compra" not in pos or str(fecha_compra) < pos["fecha_compra"]:
                                    pos["fecha_compra"] = str(fecha_compra)
                            else:
                                pos["estado"] = "abierta"
                                pos["acciones"] = acciones
                                pos["precio_compra"] = coste_total / acciones
                                pos["fecha_compra"] = str(fecha_compra)
                                pos["tipo_activo"] = st.session_state.get("tipo_detectado", pos.get("tipo_activo", "accion"))
                                pos["pais_fiscal"] = pais_fiscal_nuevo
                                st.info(f"🔄 Posición {ticker} reabierta")
                            if "movimientos" not in pos:
                                pos["movimientos"] = []
                            pos["movimientos"].append(nuevo_movimiento)
                            pos["divisa"] = divisa_seleccionada
                            encontrado = True
                            break
                    if not encontrado:
                        precio_medio_inicial = coste_total / acciones
                        tipo_activo_nuevo = st.session_state.get("tipo_detectado", "accion")
                        cartera.append({
                            "ticker": ticker, "acciones": acciones, "precio_compra": precio_medio_inicial,
                            "fecha_compra": str(fecha_compra), "estado": "abierta", "movimientos": [nuevo_movimiento],
                            "dividendos_cobrados": [], "splits_aplicados": [], "divisa": divisa_seleccionada,
                            "tipo_activo": tipo_activo_nuevo, "pais_fiscal": pais_fiscal_nuevo
                        })
                    if not posicion_existente:
                        datos["efectivo"] -= coste_en_base
                    mensaje_comision = f" (comisión: {_fmt(comision_compra, divisa_seleccionada, divisa_base)})" if comision_compra > 0 else ""
                    registrar_operacion(datos, "COMPRA", ticker, acciones, precio_compra, f"Compra de {acciones} acciones a {_fmt(precio_compra, divisa_seleccionada, divisa_base)}{mensaje_comision}")
                    guardar_datos(datos)
                    st.success(f"✓ {ticker} añadido{mensaje_comision}")
                    st.rerun()
            else:
                st.warning("Completa todos los campos correctamente.")


# ==========================================
# 💸 SECCIÓN 2: VENTA DE POSICIÓN
# ==========================================
def _seccion_venta_posicion(cartera_abierta, divisa_base, datos):
    with st.expander("💸 Venta de posición", expanded=False):
        if not cartera_abierta:
            st.info("No tienes posiciones abiertas.")
            return
        
        ticker_vender = st.selectbox("Selecciona la posición a vender", [pos["ticker"] for pos in cartera_abierta], key="sel_vender")
        pos_a_vender = next((p for p in cartera_abierta if p["ticker"] == ticker_vender), None)
        if not pos_a_vender:
            return
        
        acciones_disponibles = pos_a_vender["acciones"]
        precio_actual_v = obtener_precio_actual(ticker_vender)
        divisa_vender = obtener_divisa_ticker(ticker_vender)
        st.markdown(f"**Acciones disponibles:** `{acciones_disponibles:.2f}` | **Precio actual:** `{_fmt(precio_actual_v, divisa_vender, divisa_base)}`")
        st.divider()
        
        col_v1, col_v2, col_v3, col_v4, col_v5 = st.columns(5)
        with col_v1:
            acciones_a_vender = st.number_input("Acciones a vender", min_value=0.01, max_value=float(acciones_disponibles), step=0.01, format="%.2f", value=float(acciones_disponibles), key="inp_acciones_vender")
        with col_v2:
            precio_venta = st.number_input("Precio de venta", min_value=0.0, value=float(precio_actual_v), step=0.01, format="%.2f", help="Precio real al que vendiste", key="inp_precio_venta")
        with col_v3:
            comision_venta = st.number_input("Comisión broker", min_value=0.0, step=0.01, format="%.2f", value=0.0, key="inp_comision_venta")
        with col_v4:
            fecha_venta = st.date_input("Fecha de venta", value=date.today(), key="inp_fecha_venta")
        with col_v5:
            retencion_venta = st.number_input("Retención aplicada", min_value=0.0, step=0.01, format="%.2f", value=0.0, help="Normalmente 0 para acciones cotizadas", key="inp_retencion_venta")
        
        valor_estimado = (acciones_a_vender * precio_venta) - comision_venta
        valor_estimado_base = convertir_a_divisa_base(valor_estimado, divisa_vender, divisa_base)
        st.markdown(f"**Ingreso neto estimado:** {_fmt(valor_estimado, divisa_vender, divisa_base)} ({_fmt(valor_estimado_base, divisa_base=divisa_base)})")
        
        es_venta_total = abs(acciones_a_vender - acciones_disponibles) < 0.01
        if st.checkbox(f"Confirmo que quiero vender {acciones_a_vender:.2f} acciones de {ticker_vender}" + (" (Cierre total)" if es_venta_total else ""), key="chk_vender"):
            if st.button("Ejecutar venta", key="btn_vender", type="primary"):
                valor_venta_bruto = acciones_a_vender * precio_venta
                valor_venta_neto = valor_venta_bruto - comision_venta - retencion_venta
                valor_venta_base = convertir_a_divisa_base(valor_venta_neto, divisa_vender, divisa_base)
                nuevo_movimiento = {"tipo": "VENTA", "acciones": acciones_a_vender, "precio": precio_venta, "comision": comision_venta, "retencion": retencion_venta, "fecha": str(fecha_venta)}
                if "movimientos" not in pos_a_vender:
                    pos_a_vender["movimientos"] = []
                pos_a_vender["movimientos"].append(nuevo_movimiento)
                mensaje_comision = f" (comisión: {_fmt(comision_venta, divisa_vender, divisa_base)})" if comision_venta > 0 else ""
                registrar_operacion(datos, "VENTA", ticker_vender, acciones_a_vender, precio_venta, f"Venta de {acciones_a_vender:.2f} acciones a {_fmt(precio_venta, divisa_vender, divisa_base)}{mensaje_comision} el {fecha_venta}")
                pos_a_vender["acciones"] -= acciones_a_vender
                if pos_a_vender["acciones"] <= 0.01:
                    pos_a_vender["acciones"] = 0.0
                    pos_a_vender["estado"] = "cerrada"
                    st.success(f"✓ {ticker_vender} cerrada — {_fmt(valor_venta_base, divisa_base=divisa_base)} añadidos al efectivo{mensaje_comision}")
                    st.info("💡 La posición se mantiene con su histórico.")
                else:
                    st.success(f"✓ Venta parcial: quedan **{pos_a_vender['acciones']:.2f}** acciones.")
                datos["efectivo"] += valor_venta_base
                guardar_datos(datos)
                st.rerun()


# ==========================================
# 💵 SECCIÓN 3: EFECTIVO
# ==========================================
def _seccion_efectivo(divisa_base, datos):
    with st.expander("💵 Efectivo", expanded=False):
        st.markdown(f"**Saldo actual:** {_fmt(datos['efectivo'], divisa_base=divisa_base)} ({divisa_base})")
        st.divider()
        
        st.markdown("**➕ Añadir efectivo**")
        col1, col2 = st.columns(2)
        with col1:
            efectivo_añadir = st.number_input(f"Cantidad a añadir ({divisa_base})", min_value=0.0, step=100.0, key="efectivo_in")
        with col2:
            concepto = st.text_input("Concepto", placeholder="Ahorro mensual", key="concepto_efectivo")
        
        if st.button("Añadir efectivo", key="btn_efectivo"):
            if efectivo_añadir > 0:
                datos["efectivo"] += efectivo_añadir
                registrar_operacion(datos, "EFECTIVO_IN", "-", 0, 0, concepto or "Ingreso de efectivo")
                guardar_datos(datos)
                st.success(f"✓ {_fmt(efectivo_añadir, divisa_base=divisa_base)} añadidos")
                st.rerun()
            else:
                st.warning("Introduce una cantidad mayor que 0.")
        
        st.divider()
        st.markdown("**🔧 Ajuste manual de saldo**")
        col_adj1, col_adj2 = st.columns([2, 1])
        with col_adj1:
            nuevo_efectivo = st.number_input(f"Nuevo saldo ({divisa_base})", min_value=0.0, value=float(datos["efectivo"]), step=10.0, key="nuevo_efectivo")
        with col_adj2:
            st.write("")
            st.write("")
            if st.button("💾 Guardar ajuste", type="primary"):
                diferencia = nuevo_efectivo - datos["efectivo"]
                if diferencia != 0:
                    datos["efectivo"] = nuevo_efectivo
                    concepto = "Ajuste manual al alza" if diferencia > 0 else "Ajuste manual a la baja"
                    registrar_operacion(datos, "AJUSTE_EFECTIVO", "-", 0, abs(diferencia), f"{concepto} de {_fmt(abs(diferencia), divisa_base=divisa_base)}")
                    guardar_datos(datos)
                    st.success(f"✓ Efectivo actualizado a {_fmt(nuevo_efectivo, divisa_base=divisa_base)}")
                    st.rerun()


# ==========================================
# 🗂️ SECCIÓN 4: POSICIONES CERRADAS
# ==========================================
def _seccion_posiciones_cerradas(cartera, cartera_cerrada, datos):
    if cartera_cerrada:
        with st.expander(f"🗂️ Posiciones cerradas ({len(cartera_cerrada)})", expanded=False):
            st.info("Posiciones vendidas completamente. Se mantienen con su histórico para consultas fiscales.")
            for pos_cerrada in cartera_cerrada:
                ticker_cerrado = pos_cerrada["ticker"]
                num_movimientos = len(pos_cerrada.get("movimientos", []))
                num_dividendos = len(pos_cerrada.get("dividendos_cobrados", []))
                fecha_compra_cerrada = formatear_fecha(pos_cerrada.get("fecha_compra", ""))
                st.markdown(f"**{ticker_cerrado}** — Compra: {fecha_compra_cerrada} — {num_movimientos} movimientos, {num_dividendos} dividendos")
                col1, col2 = st.columns([1, 3])
                with col1:
                    if st.button(f"🗑️ Borrar histórico", key=f"btn_borrar_historico_{ticker_cerrado}"):
                        cartera[:] = [p for p in cartera if p.get("ticker") != ticker_cerrado]
                        guardar_datos(datos)
                        st.success(f"✓ Histórico de {ticker_cerrado} eliminado")
                        st.rerun()
                with col2:
                    st.caption("El histórico se mantiene para consultas de dividendos pasados.")
    else:
        with st.expander("🗂️ Posiciones cerradas", expanded=False):
            st.info("No tienes posiciones cerradas con histórico.")


# ==========================================
# ⚠️ SECCIÓN 5: BORRAR CARTERA COMPLETA
# ==========================================
def _seccion_borrar_cartera(datos, divisa_base):
    with st.expander("⚠️ Borrar cartera completa", expanded=False):
        st.warning("Esto borrará todas las posiciones y el efectivo.")
        if st.text_input("Escribe BORRAR para confirmar", key="inp_borrar") == "BORRAR" and st.button("Reset completo", key="btn_reset"):
            st.session_state.datos = {"cartera": [], "efectivo": 0.0, "operaciones": [], "divisa_base": DIVISA_BASE_DEFAULT}
            guardar_datos(st.session_state.datos)
            st.success("✓ Cartera borrada completamente.")
            st.rerun()


# ==========================================
# 💾 SECCIÓN 6: BACKUP
# ==========================================
def _seccion_backup(datos, usuario_actual):
    with st.expander("💾 Backup de la cartera", expanded=False):
        col_exp1, col_exp2 = st.columns(2)
        with col_exp1:
            try:
                json_bytes = json.dumps(datos, indent=2, ensure_ascii=False).encode("utf-8")
                st.download_button(label="📥 Descargar cartera (JSON)", data=json_bytes, file_name=f"cartera_{usuario_actual}_{datetime.now().strftime('%Y%m%d')}.json", mime="application/json", width='stretch')
            except Exception as e:
                st.error(f"Error descarga: {e}")
        with col_exp2:
            archivo_subido = st.file_uploader("📤 Restaurar desde archivo", type=["json"], key="importar_cartera")
            if archivo_subido is not None and st.button("⚠️ Confirmar restauración", type="primary"):
                try:
                    st.session_state.datos = _validar_estructura(json.loads(archivo_subido.read().decode("utf-8")))
                    guardar_datos(st.session_state.datos)
                    st.success("✓ Cartera restaurada correctamente")
                    st.rerun()
                except Exception as e:
                    st.error(f"Error al restaurar: {e}")


# ==========================================
# 👥 SECCIÓN 7: GESTIÓN DE USUARIOS (solo admin)
# ==========================================
def _seccion_gestion_usuarios(usuario_actual, es_admin):
    if not es_admin:
        return
    
    with st.expander("👥 Gestión de usuarios", expanded=False):
        st.markdown("Como administrador, puedes gestionar las cuentas de los usuarios de la app.")
        usuarios = obtener_todos_usuarios()
        st.markdown(f"### 📋 Usuarios registrados ({len(usuarios)})")
        
        for username, info in usuarios.items():
            emoji_admin = "👑" if info["es_admin"] else "👤"
            estado = "⚠️ Pendiente primer login" if info.get("primer_login", False) else "✅ Activo"
            with st.container():
                col_u1, col_u2, col_u3, col_u4, col_u5 = st.columns([2, 2, 2, 2, 2])
                with col_u1:
                    st.markdown(f"{emoji_admin} **{info['nombre_completo']}**")
                    st.caption(f"@{username}")
                with col_u2:
                    st.caption(f"📅 {info['fecha_creacion']}")
                with col_u3:
                    st.caption(estado)
                with col_u4:
                    if username != usuario_actual:
                        nuevo_rol = st.checkbox("Admin", value=info["es_admin"], key=f"chk_admin_{username}", disabled=es_ultimo_admin(username) and info["es_admin"])
                        if nuevo_rol != info["es_admin"]:
                            if cambiar_rol_admin(username, nuevo_rol):
                                st.success(f"✓ Rol actualizado")
                                st.rerun()
                            else:
                                st.error("❌ No se puede quitar el último admin")
                    else:
                        st.caption("🔒 Tu cuenta")
                with col_u5:
                    if username != usuario_actual:
                        if st.button("🗑️ Eliminar", key=f"btn_eliminar_{username}"):
                            st.session_state[f"confirm_eliminar_{username}"] = True
                        if st.session_state.get(f"confirm_eliminar_{username}", False):
                            st.warning(f"⚠️ ¿Eliminar a **{info['nombre_completo']}**?")
                            col_conf1, col_conf2 = st.columns(2)
                            with col_conf1:
                                if st.button("✅ Sí, eliminar", key=f"btn_conf_yes_{username}"):
                                    if eliminar_usuario(username):
                                        archivo_cartera_user = obtener_archivo_cartera(username)
                                        backup_file = f"{archivo_cartera_user}.backup_{date.today()}"
                                        if os.path.exists(archivo_cartera_user):
                                            os.rename(archivo_cartera_user, backup_file)
                                        st.success(f"✓ Usuario eliminado. Cartera guardada como backup.")
                                        del st.session_state[f"confirm_eliminar_{username}"]
                                        st.rerun()
                                    else:
                                        st.error("❌ No se puede eliminar al último admin")
                            with col_conf2:
                                if st.button("❌ Cancelar", key=f"btn_conf_no_{username}"):
                                    del st.session_state[f"confirm_eliminar_{username}"]
                                    st.rerun()
                    else:
                        st.caption("🔒 Tu cuenta")
        
        st.divider()
        st.markdown("### ➕ Añadir nuevo usuario")
        with st.form("form_nuevo_usuario"):
            col_n1, col_n2 = st.columns(2)
            with col_n1:
                nuevo_username = st.text_input("Nombre de usuario", placeholder="alberto").lower().strip()
                nuevo_nombre = st.text_input("Nombre completo", placeholder="Alberto García")
            with col_n2:
                nuevo_es_admin = st.checkbox("Dar permisos de administrador", value=False)
                st.info("🔑 Se generará una **contraseña temporal aleatoria** que el usuario deberá cambiar en su primer inicio de sesión.")
            submit_nuevo = st.form_submit_button("➕ Crear usuario", width='stretch', type="primary")
            
            if submit_nuevo:
                if not nuevo_username or not nuevo_nombre:
                    st.error("❌ Completa todos los campos")
                elif len(nuevo_username) < 3:
                    st.error("❌ El nombre de usuario debe tener al menos 3 caracteres")
                else:
                    exito, password_generada = crear_usuario(nuevo_username, None, nuevo_nombre, nuevo_es_admin)
                    if exito:
                        st.success(f"✓ Usuario **{nuevo_nombre}** (@{nuevo_username}) creado correctamente")
                        st.markdown(f"""
                        <div style='background-color: #1f77b4; color: white; padding: 15px; border-radius: 8px; margin: 10px 0;'>
                        <h4 style='margin: 0 0 10px 0;'>🔑 Credenciales para el nuevo usuario</h4>
                        <p style='margin: 5px 0;'><strong>Usuario:</strong> <code style='background: rgba(255,255,255,0.2); padding: 2px 8px; border-radius: 4px;'>{nuevo_username}</code></p>
                        <p style='margin: 5px 0;'><strong>Contraseña temporal:</strong> <code style='background: rgba(255,255,255,0.2); padding: 2px 8px; border-radius: 4px; font-size: 1.1em;'>{password_generada}</code></p>
                        <p style='margin: 10px 0 0 0; font-size: 0.9em;'>⚠️ Comunica estas credenciales al usuario. Deberá cambiar la contraseña en su primer inicio de sesión.</p>
                        </div>
                        """, unsafe_allow_html=True)
                        st.code(f"Usuario: {nuevo_username}\nContraseña: {password_generada}", language=None)
                        st.caption("💡 Puedes copiar el texto de arriba para enviárselo al usuario")
                    else:
                        st.error(f"❌ El usuario @{nuevo_username} ya existe")


# ==========================================
# 🔐 SECCIÓN 8: CAMBIAR MI CONTRASEÑA
# ==========================================
def _seccion_cambiar_password(usuario_actual):
    with st.expander("🔐 Cambiar mi contraseña", expanded=False):
        with st.form("form_cambiar_mia_password"):
            password_actual = st.text_input("Contraseña actual", type="password")
            nueva_password_mia = st.text_input("Nueva contraseña", type="password")
            confirmar_nueva = st.text_input("Confirma nueva contraseña", type="password")
            
            if st.form_submit_button("💾 Cambiar mi contraseña", type="primary"):
                if not password_actual or not nueva_password_mia or not confirmar_nueva:
                    st.error("❌ Completa todos los campos")
                elif nueva_password_mia != confirmar_nueva:
                    st.error("❌ Las contraseñas no coinciden")
                elif len(nueva_password_mia) < 4:
                    st.error("❌ La contraseña debe tener al menos 4 caracteres")
                else:
                    resultado = verificar_login(usuario_actual, password_actual)
                    if not resultado:
                        st.error("❌ La contraseña actual es incorrecta")
                    elif cambiar_password(usuario_actual, nueva_password_mia):
                        st.session_state.password_usuario = nueva_password_mia
                        st.success("✓ Contraseña cambiada correctamente")
                        st.rerun()
                    else:
                        st.error("❌ Error al cambiar la contraseña")


# ==========================================
# 🎯 FUNCIÓN PRINCIPAL
# ==========================================
def mostrar_gestion(cartera, cartera_abierta, cartera_cerrada, divisa_base, usuario_actual, es_admin, datos):
    """Renderiza la vista completa de Gestión."""
    st.header("⚙️ Gestión de cartera")
    
    _seccion_anadir_posicion(cartera, divisa_base, datos)
    _seccion_venta_posicion(cartera_abierta, divisa_base, datos)
    _seccion_efectivo(divisa_base, datos)
    _seccion_posiciones_cerradas(cartera, cartera_cerrada, datos)
    _seccion_borrar_cartera(datos, divisa_base)
    _seccion_backup(datos, usuario_actual)
    _seccion_gestion_usuarios(usuario_actual, es_admin)
    _seccion_cambiar_password(usuario_actual)