"""
Vista: 📈 Posición Individual
Detalle completo de una empresa: métricas, gráficos, earnings, dividendos, noticias, SEC.
"""
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from datetime import date

from utils.formatting import formatear_fecha
from config.settings import logger
from utils.formatting import formatear_dinero_puro
from core.market_data import (
    obtener_info_ticker, obtener_precio_actual, obtener_divisa_ticker,
    convertir_a_divisa_base, obtener_historico, obtener_historico_precios,
    obtener_dividendos, obtener_noticias, obtener_calendar,
    obtener_proximos_resultados
)
from core.portfolio import (
    calcular_metricas_posicion, detectar_splits_pendientes, aplicar_split_a_posicion,
    recalcular_posicion_desde_movimientos, estimar_acciones_en_fecha,
    calcular_fecha_inicio, calcular_sma, calcular_bollinger,
    calcular_volatilidad_anualizada, calcular_drawdown_maximo,
    calcular_sharpe, calcular_beta, interpretar_riesgo
)
from core.storage import guardar_datos, registrar_operacion


def _fmt(valor, divisa=None, divisa_base=None):
    """Helper local para formateo."""
    return formatear_dinero_puro(valor, divisa if divisa else divisa_base)


def mostrar_posicion(ticker_actual: str, cartera: list, divisa_base: str, datos: dict):
    """Renderiza la vista completa de una posición individual."""
    pos = next((p for p in cartera if p["ticker"] == ticker_actual and p.get("estado") == "abierta"), None)
    if pos is None:
        st.warning("Posición no encontrada.")
        return
    
    ticker = pos["ticker"]
    with st.spinner(f"Cargando datos de {ticker}..."):
        info = obtener_info_ticker(ticker)
        precio_actual = obtener_precio_actual(ticker)
        divisa_ticker = obtener_divisa_ticker(ticker)
        
        # Splits pendientes
        splits_pendientes = detectar_splits_pendientes(pos)
        if splits_pendientes:
            st.warning(f"⚠️ Se han detectado {len(splits_pendientes)} split(s) posterior(es) a tu compra:")
            for sp in splits_pendientes:
                st.markdown(f"- **{sp['fecha']}**: ratio {sp['ratio']}:1")
            st.info("💡 Aplicar el split ajustará tu número de acciones y precio medio.")
            if st.button("✅ Aplicar splits automáticamente", key=f"btn_split_{ticker}"):
                for sp in splits_pendientes:
                    aplicar_split_a_posicion(pos, sp["fecha"], sp["ratio"])
                    registrar_operacion(datos, "AJUSTE_SPLIT", ticker, pos["acciones"], pos["precio_compra"], f"Split {sp['ratio']}:1 aplicado ({sp['fecha']})")
                guardar_datos(datos)
                st.success("✓ Splits aplicados correctamente")
                st.rerun()
        
        # Cabecera
        col_logo, col_info = st.columns([1, 4])
        with col_logo:
            if info.get("logo_url"):
                st.image(info["logo_url"], width=80)
            else:
                st.markdown(f"### {ticker}")
        with col_info:
            st.markdown(f"## {info.get('longName', ticker)}")
            st.markdown(f"**Sector:** {info.get('sector', '—')} | **Industria:** {info.get('industry', '—')} | **País:** {info.get('country', '—')} | 💱 **Divisa:** {divisa_ticker}")
        
        st.divider()
        
        # Métricas principales
        metricas = calcular_metricas_posicion(pos["acciones"], pos["precio_compra"], precio_actual)
        valor_invertido_base = convertir_a_divisa_base(metricas["valor_invertido"], divisa_ticker, divisa_base)
        valor_mercado_base = convertir_a_divisa_base(metricas["valor_mercado"], divisa_ticker, divisa_base)
        pnl_base = valor_mercado_base - valor_invertido_base
        
        col1, col2, col3, col4, col5, col6 = st.columns(6)
        col1.metric("Acciones", f"{pos['acciones']:.2f}")
        col2.metric("P. Medio Compra", _fmt(pos["precio_compra"], divisa_ticker))
        col3.metric("P. Actual", _fmt(precio_actual, divisa_ticker))
        col4.metric("Val. Invertido", _fmt(valor_invertido_base))
        col5.metric("Val. Mercado", _fmt(valor_mercado_base))
        col6.metric("P&L", _fmt(pnl_base), f"{metricas['rendimiento']:.1f}%")
        st.divider()
        
        # ==========================================
        # EXPANDER: HISTORIAL DE MOVIMIENTOS
        # ==========================================
        with st.expander("📋 Historial de movimientos", expanded=False, key=f"hist_mov_{id(pos)}"):
            movimientos = pos.get("movimientos", [])
            if movimientos:
                movimientos_ordenados = sorted(movimientos, key=lambda x: x.get("fecha", ""), reverse=True)
                total_compras = sum(1 for m in movimientos if m.get("tipo") == "COMPRA")
                total_ventas = sum(1 for m in movimientos if m.get("tipo") == "VENTA")
                st.caption(f"📊 Total: {total_compras} compras, {total_ventas} ventas")
                st.divider()
                
                for idx_mov, mov in enumerate(movimientos_ordenados):
                    tipo = mov.get("tipo", "COMPRA")
                    emoji = "🟢" if tipo == "COMPRA" else "🔴"
                    fecha = mov.get("fecha", "")
                    acciones = mov.get("acciones", 0)
                    precio = mov.get("precio", 0)
                    comision = mov.get("comision", 0)
                    retencion = mov.get("retencion", 0)
                    
                    if tipo == "COMPRA":
                        coste = (acciones * precio) + comision
                        val_actual = acciones * precio_actual
                        pnl = val_actual - coste
                        rendimiento = ((val_actual - coste) / coste * 100) if coste > 0 else 0
                        resumen_mov = f"{_fmt(coste, divisa_ticker)} | P&L: {_fmt(pnl, divisa_ticker)} ({rendimiento:.1f}%)"
                    else:
                        ingreso_neto = (acciones * precio) - comision - retencion
                        resumen_mov = f"Ingreso neto: {_fmt(ingreso_neto, divisa_ticker)}"
                    
                    with st.expander(f"{emoji} {tipo} — {formatear_fecha(fecha)} — {acciones:.2f} acciones a {_fmt(precio, divisa_ticker)}"):
                        st.markdown(f"**{resumen_mov}**")
                        st.divider()
                        
                        col_acc1, col_acc2 = st.columns(2)
                        with col_acc1:
                            if st.button("✏️ Editar", key=f"btn_edit_mov_{ticker}_{idx_mov}", width='stretch'):
                                st.session_state[f"editando_mov_{ticker}_{idx_mov}"] = True
                        with col_acc2:
                            if st.button("🗑️ Eliminar", key=f"btn_del_mov_{ticker}_{idx_mov}", width='stretch'):
                                st.session_state[f"confirm_del_mov_{ticker}_{idx_mov}"] = True
                        
                        if st.session_state.get(f"confirm_del_mov_{ticker}_{idx_mov}", False):
                            st.warning(f"⚠️ ¿Eliminar este movimiento de {tipo}?")
                            col_conf1, col_conf2 = st.columns(2)
                            with col_conf1:
                                if st.button("✅ Sí, eliminar", key=f"btn_conf_del_{ticker}_{idx_mov}"):
                                    # Eliminar movimiento de la posición
                                    movimientos.remove(mov)
                                    
                                    # Eliminar operación correspondiente del historial global
                                    # Buscar la última operación que coincida en ticker y tipo
                                    if "operaciones" in datos:
                                        ops_reversas = list(reversed(datos["operaciones"]))
                                        for i, op in enumerate(ops_reversas):
                                            if (op.get("ticker") == ticker 
                                                and op.get("tipo") == mov.get("tipo")
                                                and abs(float(op.get("acciones", 0)) - float(mov.get("acciones", 0))) < 0.001):
                                                # Encontrada: eliminar por índice real
                                                idx_real = len(datos["operaciones"]) - 1 - i
                                                datos["operaciones"].pop(idx_real)
                                                break
                                    
                                    # Si no quedan movimientos, eliminar posición COMPLETAMENTE
                                    if not movimientos:
                                        datos["cartera"] = [p for p in datos["cartera"] if p.get("ticker") != ticker]
                                        guardar_datos(datos)
                                        st.session_state.pop(f"confirm_del_mov_{ticker}_{idx_mov}", None)
                                        st.success("✓ Posición y todas sus operaciones eliminadas correctamente")
                                        st.rerun()
                                    else:
                                        recalcular_posicion_desde_movimientos(pos)
                                        guardar_datos(datos)
                                        st.session_state.pop(f"confirm_del_mov_{ticker}_{idx_mov}", None)
                                        st.success("✓ Movimiento y operación eliminados correctamente")
                                        st.rerun()
                            with col_conf2:
                                if st.button("❌ Cancelar", key=f"btn_cancel_del_{ticker}_{idx_mov}"):
                                    st.session_state.pop(f"confirm_del_mov_{ticker}_{idx_mov}", None)
                                    st.rerun()
                        
                        if st.session_state.get(f"editando_mov_{ticker}_{idx_mov}", False):
                            st.divider()
                            st.markdown("**✏️ Editar movimiento:**")
                            col_ed1, col_ed2, col_ed3, col_ed4, col_ed5 = st.columns(5)
                            with col_ed1:
                                nuevo_tipo = st.selectbox("Tipo", ["COMPRA", "VENTA"], index=0 if tipo == "COMPRA" else 1, key=f"ed_tipo_{ticker}_{idx_mov}")
                            with col_ed2:
                                try:
                                    from datetime import datetime
                                    fecha_actual = datetime.strptime(fecha, "%Y-%m-%d").date()
                                except:
                                    fecha_actual = date.today()
                                nueva_fecha = st.date_input("Fecha", value=fecha_actual, key=f"ed_fecha_{ticker}_{idx_mov}")
                            with col_ed3:
                                nuevas_acciones = st.number_input("Acciones", min_value=0.01, value=float(acciones), step=0.01, format="%.2f", key=f"ed_acc_{ticker}_{idx_mov}")
                            with col_ed4:
                                nuevo_precio = st.number_input("Precio", min_value=0.0, value=float(precio), step=0.01, format="%.2f", key=f"ed_precio_{ticker}_{idx_mov}")
                            with col_ed5:
                                nueva_comision = st.number_input("Comisión", min_value=0.0, value=float(comision), step=0.01, format="%.2f", key=f"ed_com_{ticker}_{idx_mov}")
                            
                            nueva_retencion = 0.0
                            if nuevo_tipo == "VENTA":
                                nueva_retencion = st.number_input("Retención", min_value=0.0, value=float(retencion), step=0.01, format="%.2f", key=f"ed_ret_{ticker}_{idx_mov}")
                            
                            col_btn1, col_btn2 = st.columns(2)
                            with col_btn1:
                                if st.button("💾 Guardar cambios", key=f"btn_save_mov_{ticker}_{idx_mov}", type="primary", width='stretch'):
                                    idx_original = movimientos.index(mov)
                                    movimientos[idx_original] = {
                                        "tipo": nuevo_tipo, "fecha": str(nueva_fecha),
                                        "acciones": nuevas_acciones, "precio": nuevo_precio,
                                        "comision": nueva_comision, "retencion": nueva_retencion
                                    }
                                    recalcular_posicion_desde_movimientos(pos)
                                    guardar_datos(datos)
                                    st.session_state.pop(f"editando_mov_{ticker}_{idx_mov}", None)
                                    st.success("✓ Movimiento actualizado y posición recalculada")
                                    st.rerun()
                            with col_btn2:
                                if st.button("❌ Cancelar", key=f"btn_cancel_ed_{ticker}_{idx_mov}", width='stretch'):
                                    st.session_state.pop(f"editando_mov_{ticker}_{idx_mov}", None)
                                    st.rerun()
                            st.divider()
            else:
                st.warning("⚠️ No hay movimientos registrados para esta posición.")
        
        # ==========================================
        # EXPANDER: EVOLUCIÓN DEL PRECIO
        # ==========================================
        with st.expander("📈 Evolución del precio", expanded=False, key=f"evol_{ticker}"):
            fecha_inicio_pos = pos.get("fecha_compra", "2020-01-01")
            col_ctrl1, col_ctrl2 = st.columns(2)
            with col_ctrl1:
                periodo_pos = st.selectbox("Periodo", ["Todo", "5 años", "1 año", "Año actual", "6 meses", "1 mes", "1 semana", "1 día"], index=0, key=f"periodo_{ticker}")
            with col_ctrl2:
                col_ctrl3, col_ctrl4 = st.columns(2)
                with col_ctrl3:
                    mostrar_sma = st.checkbox("📏 SMA 50/200", value=True, key=f"sma_{ticker}")
                with col_ctrl4:
                    mostrar_bollinger = st.checkbox("📊 Bollinger", value=False, key=f"boll_{ticker}")
            
            fecha_graf = calcular_fecha_inicio(periodo_pos, fecha_inicio_pos)
            try:
                precio_hist = obtener_historico(ticker, fecha_graf)
                if precio_hist.empty:
                    st.warning("No hay datos históricos disponibles.")
                else:
                    precio_hist = precio_hist.ffill()
                    rend_periodo = (precio_hist.iloc[-1] / precio_hist.iloc[0] - 1) * 100
                    fig_pos = go.Figure()
                    
                    if mostrar_bollinger:
                        media_bb, sup_bb, inf_bb = calcular_bollinger(precio_hist)
                        fig_pos.add_trace(go.Scatter(x=precio_hist.index, y=sup_bb, name="Bollinger Sup.", line=dict(color="rgba(100,100,100,0.4)", dash="dot", width=1), showlegend=True))
                        fig_pos.add_trace(go.Scatter(x=precio_hist.index, y=inf_bb, name="Bollinger Inf.", line=dict(color="rgba(100,100,100,0.4)", dash="dot", width=1), fill="tonext", fillcolor="rgba(150,150,150,0.1)", showlegend=True))
                        fig_pos.add_trace(go.Scatter(x=precio_hist.index, y=precio_hist.values, name=ticker, line=dict(color="#26a69a", width=2), fill=None, showlegend=True))
                    else:
                        fig_pos.add_trace(go.Scatter(x=precio_hist.index, y=precio_hist.values, name=ticker, line=dict(color="#26a69a", width=2), fill="tozeroy", fillcolor="rgba(38,166,154,0.1)"))
                    
                    if mostrar_sma:
                        fig_pos.add_trace(go.Scatter(x=precio_hist.index, y=calcular_sma(precio_hist, 50), name="SMA 50", line=dict(color="#ff9800", width=1.5, dash="dot")))
                        fig_pos.add_trace(go.Scatter(x=precio_hist.index, y=calcular_sma(precio_hist, 200), name="SMA 200", line=dict(color="#9c27b0", width=1.5, dash="dot")))
                    
                    fig_pos.add_hline(y=pos["precio_compra"], line_dash="dash", line_color="#ef5350", annotation_text=f"P. Compra {_fmt(pos['precio_compra'], divisa_ticker)}", annotation_position="bottom right")
                    
                    movimientos = pos.get("movimientos", [])
                    for mov in movimientos:
                        if mov.get("tipo") == "COMPRA" and mov.get("fecha", "") >= fecha_graf:
                            fig_pos.add_trace(go.Scatter(x=[mov["fecha"]], y=[mov["precio"]], mode="markers", marker=dict(color="#ff9800", size=10, symbol="triangle-up"), showlegend=False, hoverinfo="text", text=f"📅 {formatear_fecha(mov['fecha'])}<br>Compra: {mov['acciones']:.2f} acciones a {_fmt(mov['precio'], divisa_ticker)}"))
                    for mov in movimientos:
                        if mov.get("tipo") == "VENTA" and mov.get("fecha", "") >= fecha_graf:
                            fig_pos.add_trace(go.Scatter(x=[mov["fecha"]], y=[mov["precio"]], mode="markers", marker=dict(color="#ef5350", size=10, symbol="triangle-down"), showlegend=False, hoverinfo="text", text=f"Venta: {mov['acciones']:.2f} acciones a {_fmt(mov['precio'], divisa_ticker)}"))
                    
                    fig_pos.update_layout(yaxis_title=f"Precio ({divisa_ticker})", xaxis_title="Fecha", margin=dict(t=20, b=20, l=20, r=20), legend=dict(orientation="h", y=-0.2))
                    st.plotly_chart(fig_pos, width='stretch', key=f"grafico_precio_{ticker}")
                    
                    precios_completos = obtener_historico_precios(ticker, "5y")
                    vol = calcular_volatilidad_anualizada(precios_completos)
                    dd = calcular_drawdown_maximo(precios_completos)
                    sharpe = calcular_sharpe(precios_completos)
                    beta = calcular_beta(ticker, precios_completos)
                    emoji, color_riesgo, texto_riesgo = interpretar_riesgo(vol, beta, dd)
                    
                    st.markdown("#### 🎯 Analítica avanzada")
                    col_m1, col_m2, col_m3, col_m4, col_m5 = st.columns(5)
                    col_m1.metric(f"Rend. ({periodo_pos})", f"{rend_periodo:.2f}%", delta=f"{rend_periodo:.2f}%")
                    col_m2.metric("📉 Volatilidad", f"{vol * 100:.1f}%")
                    col_m3.metric("📉 Drawdown máx.", f"{dd * 100:.1f}%")
                    col_m4.metric("⚖️ Sharpe", f"{sharpe:.2f}")
                    col_m5.metric("📊 Beta", f"{beta:.2f}")
                    
                    st.markdown(f"<div style='background-color:{color_riesgo}; color:white; padding:10px; border-radius:8px; text-align:center; font-weight:bold;'>{emoji} Perfil de riesgo: {texto_riesgo}</div>", unsafe_allow_html=True)
                    
                    st.markdown("#### 💡 Interpretación")
                    interpretaciones = []
                    if vol < 0.15:
                        interpretaciones.append("✅ **Volatilidad baja**: el activo es relativamente estable.")
                    elif vol > 0.4:
                        interpretaciones.append("⚠️ **Volatilidad alta**: prepárate para movimientos bruscos del ±30% o más.")
                    if beta > 1.2:
                        interpretaciones.append(f"📈 **Beta {beta:.2f}**: el activo se mueve un {int(beta*100)}% respecto al mercado.")
                    elif beta < 0.8:
                        interpretaciones.append(f"🛡️ **Beta {beta:.2f}**: el activo es defensivo.")
                    if sharpe > 1.5:
                        interpretaciones.append(f"⭐ **Sharpe {sharpe:.2f}**: excelente rentabilidad ajustada al riesgo.")
                    elif sharpe < 0:
                        interpretaciones.append(f"❌ **Sharpe negativo**: el activo no compensa el riesgo asumido.")
                    if dd < -0.5:
                        interpretaciones.append(f"🚨 **Drawdown del {dd*100:.1f}%**: este activo llegó a perder más del 50% desde su máximo.")
                    for interp in interpretaciones:
                        st.markdown(f"- {interp}")
            except Exception as e:
                logger.error(f"Error gráfico {ticker}: {e}")
                st.error(f"Error al cargar gráfico: {e}")
        
        # ==========================================
        # EXPANDER: RESULTADOS (EARNINGS)
        # ==========================================
        with st.expander("📅 Resultados (Earnings)", expanded=False, key=f"earnings_{id(pos)}"):
            try:
                resultados = obtener_proximos_resultados(ticker)
                fechas_futuras = resultados["fechas_futuras"]
                fechas_pasadas = resultados["fechas_pasadas"]
                fuente = resultados["fuente"]
                
                if fuente:
                    st.caption(f"📊 **Fuente de datos:** {fuente}")
                
                if fechas_futuras or fechas_pasadas:
                    if fechas_futuras:
                        st.markdown("**🔜 Próximos resultados:**")
                        for fecha in sorted(fechas_futuras)[:3]:
                            fecha_ts = pd.Timestamp(fecha)
                            dias_hasta = (fecha_ts - pd.Timestamp.today().normalize()).days
                            fecha_str = formatear_fecha(fecha_ts)
                            if dias_hasta == 0:
                                st.warning(f"📢 **HOY** - {fecha_str}")
                            elif dias_hasta <= 7:
                                st.error(f"🔴 **En {dias_hasta} días** - {fecha_str}")
                            elif dias_hasta <= 30:
                                st.warning(f"🟡 **En {dias_hasta} días** - {fecha_str}")
                            else:
                                st.info(f"🟢 **En {dias_hasta} días** - {fecha_str}")
                        st.divider()
                    if fechas_pasadas:
                        st.markdown("**📊 Resultados recientes:**")
                        for fecha in sorted(fechas_pasadas, reverse=True)[:4]:
                            fecha_str = pd.Timestamp(fecha).strftime("%d/%m/%Y")
                            st.markdown(f"✅ **{fecha_str}**: Resultados publicados")
                else:
                    st.info(f"ℹ️ {resultados.get('error', 'No hay información disponible')}")
                
                st.divider()
                with st.expander("➕ Añadir fecha manualmente"):
                    st.caption("Si falta alguna fecha, puedes añadirla manualmente.")
                    col1, col2 = st.columns(2)
                    with col1:
                        nueva_fecha = st.date_input("Fecha de resultados", min_value=date.today(), key=f"fecha_resultados_{ticker}")
                    with col2:
                        tipo_resultado = st.selectbox("Tipo", ["Trimestral (Q)", "Anual"], key=f"tipo_resultado_{ticker}")
                    if st.button("💾 Guardar fecha", key=f"guardar_fecha_{ticker}"):
                        if "fechas_resultados_manuales" not in pos:
                            pos["fechas_resultados_manuales"] = []
                        fecha_str = str(nueva_fecha)
                        if fecha_str not in pos["fechas_resultados_manuales"]:
                            pos["fechas_resultados_manuales"].append(fecha_str)
                            pos["fechas_resultados_manuales"].sort()
                            guardar_datos(datos)
                            st.success(f"✓ Fecha {fecha_str} guardada")
                            st.rerun()
                        else:
                            st.warning("Esa fecha ya está guardada")
                
                st.divider()
                st.markdown("**🔗 Ver en fuentes externas:**")
                ticker_limpio = ticker.split('.')[0]
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    st.link_button("📊 Yahoo Finance", f"https://finance.yahoo.com/quote/{ticker_limpio}/analysis", width='stretch')
                with col2:
                    st.link_button("📈 Nasdaq", f"https://www.nasdaq.com/market-activity/stocks/{ticker_limpio}/earnings", width='stretch')
                with col3:
                    st.link_button("💹 Investing.com", f"https://www.investing.com/equities/{ticker_limpio.lower()}-earnings", width='stretch')
                with col4:
                    st.link_button("📰 MarketWatch", f"https://www.marketwatch.com/investing/stock/{ticker_limpio}", width='stretch')
            except Exception as e:
                logger.error(f"Error mostrando resultados de {ticker}: {e}")
                st.error(f"Error al cargar información de resultados: {e}")
        
        # ==========================================
        # EXPANDER: DIVIDENDOS
        # ==========================================
        with st.expander("💰 Dividendos", expanded=False, key=f"dividendos_{id(pos)}"):
            try:
                fecha_compra_pos = pos.get("fecha_compra", "2000-01-01")
                dividendos_yf = obtener_dividendos(ticker)
                if dividendos_yf.empty:
                    st.info("Esta empresa no reparte dividendos o no hay datos.")
                else:
                    dividendos_desde_compra = dividendos_yf[dividendos_yf.index >= pd.Timestamp(fecha_compra_pos)]
                    if "dividendos_cobrados" not in pos:
                        pos["dividendos_cobrados"] = []
                    hoy = pd.Timestamp.today().normalize()
                    filas_div = []
                    total_dividendos_historicos = 0.0
                    
                    for fecha_ex, importe in dividendos_desde_compra.items():
                        fecha_ex_str = str(fecha_ex.date())
                        acciones_en_es_momento = estimar_acciones_en_fecha(ticker, pos.get("movimientos", []), fecha_ex_str)
                        importe_total_real = float(importe) * acciones_en_es_momento if acciones_en_es_momento > 0 else 0.0
                        importe_total_real_base = convertir_a_divisa_base(importe_total_real, divisa_ticker, divisa_base)
                        cobrado = fecha_ex_str in pos["dividendos_cobrados"]
                        
                        if fecha_ex <= hoy:
                            if not cobrado:
                                pos["dividendos_cobrados"].append(fecha_ex_str)
                            estado = "🏛️ Cobrado (Histórico)"
                            total_dividendos_historicos += importe_total_real
                        else:
                            estado = "⏳ Pendiente"
                        
                        filas_div.append({
                            "Fecha Ex-Div.": formatear_fecha(fecha_ex_str),
                            "Importe/Acción": _fmt(float(importe), divisa_ticker),
                            "Acciones en esa fecha": f"{acciones_en_es_momento:.2f}",
                            "Total (orig.)": _fmt(importe_total_real, divisa_ticker),
                            f"Total ({divisa_base})": _fmt(importe_total_real_base),
                            "Estado": estado
                        })
                    
                    guardar_datos(datos)
                    
                    try:
                        calendar = obtener_calendar(ticker)
                        col_d1, col_d2, col_d3 = st.columns(3)
                        col_d1.metric("📅 Próx. Ex-Dividend", str(calendar.get("Ex-Dividend Date", "—")))
                        col_d2.metric("💳 Próx. Fecha de Pago", str(calendar.get("Dividend Date", "—")))
                        col_d3.metric("📊 Rentab. dividendo", f"{info.get('dividendYield', 0) * 100:.2f}%" if info.get('dividendYield') else "—")
                    except Exception:
                        pass
                    
                    total_base = convertir_a_divisa_base(total_dividendos_historicos, divisa_ticker, divisa_base)
                    st.markdown(f"**Total dividendos cobrados históricamente:** {_fmt(total_dividendos_historicos, divisa_ticker)} ≈ {_fmt(total_base)}")
                    filas_div = sorted(filas_div, key=lambda x: x["Fecha Ex-Div."], reverse=True)
                    st.dataframe(filas_div, width='stretch', hide_index=True)
            except Exception as e:
                logger.error(f"Error dividendos {ticker}: {e}")
        
        # ==========================================
        # EXPANDER: NOTICIAS RECIENTES
        # ==========================================
        with st.expander("📰 Noticias recientes", expanded=False, key=f"noticias_{id(pos)}"):
            try:
                try:
                    from deep_translator import GoogleTranslator
                    USE_DEEP_TRANSLATOR = True
                except ImportError:
                    USE_DEEP_TRANSLATOR = False
                
                import urllib.request, urllib.parse, json
                
                @st.cache_data(ttl=3600)
                def traducir_texto(texto: str) -> str:
                    if not texto or len(texto.strip()) == 0:
                        return ""
                    try:
                        if USE_DEEP_TRANSLATOR:
                            return GoogleTranslator(source='auto', target='es').translate(texto[:4000])
                        else:
                            url = "https://api.mymemory.translated.net/get"
                            params = {"q": texto[:450], "langpair": "en|es"}
                            req = urllib.request.Request(f"{url}?{urllib.parse.urlencode(params)}", headers={'User-Agent': 'Mozilla/5.0'})
                            with urllib.request.urlopen(req, timeout=3) as response:
                                return json.loads(response.read().decode()).get('responseData', {}).get('translatedText', texto)
                    except Exception:
                        return texto
                
                noticias = obtener_noticias(ticker)
                if not noticias:
                    st.info("No hay noticias disponibles.")
                else:
                    mostrar_traduccion = st.toggle("🌐 Mostrar traducciones al español", value=True, key=f"trad_{ticker}")
                    mostradas = 0
                    for noticia in noticias:
                        if mostradas >= 10:
                            break
                        if "content" in noticia:
                            titulo = noticia.get("content", {}).get("title", "Sin título")
                            resumen = noticia.get("content", {}).get("summary", "")
                            url = noticia.get("content", {}).get("canonicalUrl", {}).get("url", "")
                            fuente = noticia.get("content", {}).get("provider", {}).get("displayName", "")
                            fecha_pub = noticia.get("content", {}).get("pubDate", "")
                        else:
                            titulo = noticia.get("title", "Sin título")
                            resumen = noticia.get("summary", "")
                            url = noticia.get("link", "")
                            fuente = noticia.get("publisher", "")
                            fecha_pub = noticia.get("providerPublishTime", "")
                        
                        nombre_empresa = info.get("longName", ticker).lower()
                        if ticker.lower() not in (titulo + resumen).lower() and nombre_empresa.split()[0].lower() not in (titulo + resumen).lower():
                            continue
                        
                        fecha_pub_fmt = ""
                        if fecha_pub:
                            try:
                                if isinstance(fecha_pub, (int, float)):
                                    fecha_pub_fmt = f"{formatear_fecha(pd.to_datetime(fecha_pub, unit='s'))} {pd.to_datetime(fecha_pub, unit='s').strftime('%H:%M')}"
                                else:
                                    dt = pd.to_datetime(fecha_pub)
                                    fecha_pub_fmt = f"{formatear_fecha(dt)} {dt.strftime('%H:%M')}"
                            except Exception:
                                fecha_pub_fmt = str(fecha_pub)
                        
                        titulo_trad = traducir_texto(titulo) if mostrar_traduccion else titulo
                        resumen_trad = traducir_texto(resumen) if mostrar_traduccion and resumen else ""
                        
                        with st.expander(f"📰 {titulo_trad}", expanded=False):
                            st.caption(f"📌 {fuente} | 🕐 {fecha_pub_fmt}")
                            if mostrar_traduccion and titulo != titulo_trad:
                                st.markdown("**🔤 Original (EN):**")
                                st.markdown(titulo)
                                st.markdown("---")
                            if resumen_trad:
                                st.markdown(resumen_trad)
                            if url:
                                st.link_button("🔗 Leer noticia completa →", url)
                        mostradas += 1
                    
                    if mostradas == 0:
                        st.info("No se encontraron noticias recientes relevantes.")
            except Exception as e:
                logger.error(f"Error noticias {ticker}: {e}")
        
        # ==========================================
        # EXPANDER: INFORMES SEC
        # ==========================================
        with st.expander("📄 Informes SEC (8-K y 10-K)", expanded=False, key=f"sec_{id(pos)}"):
            pais = info.get("country", "")
            
            # Sección SEC (solo empresas US)
            if pais != "United States":
                st.info(f"🌍 Los informes SEC solo están disponibles para empresas estadounidenses. {ticker} opera en {pais}.")
            else:
                st.markdown(f"##### 🔍 Buscando informes oficiales para: **{ticker}**")
                col_sec1, col_sec2 = st.columns(2)
                with col_sec1:
                    st.markdown("##### 📋 Informes 10-K (Anuales)")
                    st.link_button("🔗 Ver informes 10-K en SEC EDGAR", f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={ticker}&type=10-K&dateb=&owner=exclude&count=40", width='stretch')
                with col_sec2:
                    st.markdown("##### 📋 Informes 8-K (Eventos relevantes)")
                    st.link_button("🔗 Ver informes 8-K en SEC EDGAR", f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={ticker}&type=8-K&dateb=&owner=exclude&count=40", width='stretch')
                st.divider()
                st.link_button(f"🔎 Buscar TODOS los informes de {ticker} en SEC EDGAR", f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={ticker}&type=&dateb=&owner=exclude&count=40", width='stretch')
            
            # Configuración de Investor Relations (SIEMPRE visible)
            st.divider()
            st.markdown("**🏢 Enlace a Investor Relations**")
            ir_url_actual = pos.get("ir_url", "")
            if ir_url_actual:
                st.link_button("🏢 Ir a Investor Relations", ir_url_actual, width='stretch')
            nueva_ir_url = st.text_input(
                "URL de Investor Relations",
                value=ir_url_actual,
                placeholder="https://investors.empresa.com",
                key=f"ir_url_input_{ticker}"
            )
            if st.button("💾 Guardar enlace IR", key=f"btn_save_ir_{ticker}"):
                if nueva_ir_url != ir_url_actual:
                    pos["ir_url"] = nueva_ir_url.strip() if nueva_ir_url else ""
                    guardar_datos(datos)
                    st.success("✓ Enlace de Investor Relations guardado")
                    st.rerun()