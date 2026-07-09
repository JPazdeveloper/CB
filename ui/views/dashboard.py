"""
Vista: 📊 Mi Cartera (Dashboard principal) - v5.0 Lazy Loading + Métricas Cached + Pre-carga Paralela
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import yfinance as yf

from utils.formatting import formatear_fecha
from config.constants import INDICES_COMPARACION
from config.settings import logger
from utils.formatting import formatear_dinero_puro
from core.market_data import (
    obtener_precio_actual, obtener_divisa_ticker, convertir_a_divisa_base,
    obtener_info_ticker, obtener_historico
)
from core.portfolio import (
    calcular_metricas_posicion, interpretar_riesgo,
    estimar_acciones_en_fecha, calcular_fecha_inicio,
    obtener_metricas_cached
)


def mostrar_dashboard(cartera: list, cartera_abierta: list, divisa_base: str, datos: dict):
    """Renderiza la vista principal de Mi Cartera con lazy loading, métricas cached y pre-carga."""
    st.header("Mi cartera")

    def fmt(valor, divisa=None):
        return formatear_dinero_puro(valor, divisa if divisa else divisa_base)

    if len(cartera) == 0 and datos["efectivo"] == 0:
        st.info("Tu cartera está vacía. Ve a **⚙️ Gestión** para añadir posiciones.")
        return

    # ==========================================
    # CÁLCULOS BASE (Tabla y Resumen)
    # ==========================================
    precios_cache = st.session_state.get("precios_cache", {})
    
    with st.spinner("Cargando precios actuales..."):
        filas, total_invertido_base, total_mercado_base, valores = [], 0.0, 0.0, []
        for pos in cartera_abierta:
            ticker = pos["ticker"]
            # Usar cache si existe y tiene valor válido, si no obtener individualmente
            precio_actual = precios_cache.get(ticker) if ticker in precios_cache and precios_cache[ticker] > 0 else None
            if precio_actual is None:
                try:
                    precio_actual = obtener_precio_actual(ticker)
                except Exception as e:
                    logger.warning(f"No se pudo obtener precio de {ticker}: {e}")
                    precio_actual = 0.0
            
            metricas = calcular_metricas_posicion(pos["acciones"], pos["precio_compra"], precio_actual)
            divisa_ticker = obtener_divisa_ticker(ticker)
            valor_mercado_base = convertir_a_divisa_base(metricas["valor_mercado"], divisa_ticker, divisa_base)
            valor_invertido_base = convertir_a_divisa_base(metricas["valor_invertido"], divisa_ticker, divisa_base)
            valores.append((pos, precio_actual, metricas, divisa_ticker, valor_mercado_base, valor_invertido_base))
            total_invertido_base += valor_invertido_base
            total_mercado_base += valor_mercado_base

        efectivo_actual = datos["efectivo"]
        valor_total_base = total_mercado_base + efectivo_actual

        for pos, precio_actual, metricas, divisa_ticker, valor_mercado_base, valor_invertido_base in valores:
            peso = (valor_mercado_base / valor_total_base * 100) if valor_total_base > 0 else 0
            pnl_base = valor_mercado_base - valor_invertido_base
            filas.append({
                "Ticker": pos["ticker"], "Divisa": divisa_ticker,
                "Acciones": f"{pos['acciones']:.2f}",
                "P. Compra": fmt(pos['precio_compra'], divisa_ticker),
                "P. Actual": fmt(precio_actual, divisa_ticker),
                "Val. Invertido": fmt(valor_invertido_base),
                "Val. Mercado": fmt(valor_mercado_base),
                "P&L": fmt(pnl_base),
                "Rendimiento": f"{metricas['rendimiento']:.1f}%",
                "Peso": f"{peso:.1f}%"
            })

        if efectivo_actual > 0:
            peso_efectivo = (efectivo_actual / valor_total_base * 100) if valor_total_base > 0 else 0
            filas.append({
                "Ticker": f"💵 EFECTIVO ({divisa_base})", "Divisa": divisa_base,
                "Acciones": "-", "P. Compra": "-", "P. Actual": "-",
                "Val. Invertido": "-", "Val. Mercado": fmt(efectivo_actual),
                "P&L": "-", "Rendimiento": "-", "Peso": f"{peso_efectivo:.1f}%"
            })

        pnl_total_base = total_mercado_base - total_invertido_base
        rendimiento_total = (pnl_total_base / total_invertido_base * 100) if total_invertido_base > 0 else 0

    st.dataframe(filas, width='stretch', hide_index=True)

    st.subheader("Resumen")
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("💼 Valor total", fmt(valor_total_base))
    col2.metric("📥 Total invertido", fmt(total_invertido_base))
    col3.metric("📈 Valor de mercado", fmt(total_mercado_base))
    col4.metric("💰 P&L total", fmt(pnl_total_base), f"{rendimiento_total:.1f}%")

    st.divider()

    # ==========================================
    # LAZY LOADING: Pestañas independientes
    # ==========================================
    tab_analitica, tab_distribucion, tab_evolucion = st.tabs([
        "🎯 Analítica avanzada",
        "📊 Distribución",
        "📈 Evolución vs Índice"
    ])

    # --- TAB 1: ANALÍTICA AVANZADA (CON CACHÉ) ---
    with tab_analitica:
        if len(cartera) > 0:
            with st.spinner("Obteniendo métricas de riesgo..."):
                metricas_cartera = []
                for pos, precio_actual, metricas, divisa_ticker, valor_mercado_base, valor_invertido_base in valores:
                    peso = (valor_mercado_base / valor_total_base * 100) if valor_total_base > 0 else 0
                    m = obtener_metricas_cached(pos, precio_actual)
                    metricas_cartera.append({
                        "ticker": pos["ticker"], "peso": peso,
                        "vol": m["vol"], "dd": m["dd"],
                        "sharpe": m["sharpe"], "beta": m["beta"]
                    })

                vol_cartera = sum(m["vol"] * m["peso"] / 100 for m in metricas_cartera) if metricas_cartera else 0
                beta_cartera = sum(m["beta"] * m["peso"] / 100 for m in metricas_cartera) if metricas_cartera else 0
                sharpe_cartera = sum(m["sharpe"] * m["peso"] / 100 for m in metricas_cartera) if metricas_cartera else 0
                dd_cartera = min((m["dd"] for m in metricas_cartera), default=0)
                emoji, color_riesgo, texto_riesgo = interpretar_riesgo(vol_cartera, beta_cartera, dd_cartera)

                col_k1, col_k2, col_k3, col_k4 = st.columns(4)
                col_k1.metric("📉 Volatilidad", f"{vol_cartera * 100:.1f}%")
                col_k2.metric("📊 Beta", f"{beta_cartera:.2f}")
                col_k3.metric("⚖️ Sharpe", f"{sharpe_cartera:.2f}")
                col_k4.metric("📉 DD Máx", f"{dd_cartera * 100:.1f}%")

                st.markdown(
                    f"<div style='background-color:{color_riesgo}; color:white; padding:12px; "
                    f"border-radius:8px; text-align:center; font-weight:bold;'>"
                    f"{emoji} Perfil global: {texto_riesgo}</div>",
                    unsafe_allow_html=True
                )

                tabla_metricas = [{
                    "Ticker": m["ticker"], "Peso": f"{m['peso']:.1f}%",
                    "Vol": f"{m['vol']*100:.1f}%", "Beta": f"{m['beta']:.2f}",
                    "Sharpe": f"{m['sharpe']:.2f}", "DD": f"{m['dd']*100:.1f}%",
                    "Riesgo": f"{interpretar_riesgo(m['vol'], m['beta'], m['dd'])[0]} "
                              f"{interpretar_riesgo(m['vol'], m['beta'], m['dd'])[2]}"
                } for m in metricas_cartera]
                st.dataframe(tabla_metricas, width='stretch', hide_index=True)

                # Guardar caché de métricas en los datos de cartera
                from core.storage import guardar_datos
                guardar_datos(datos)
        else:
            st.info("Añade posiciones para ver la analítica.")

    # --- TAB 2: DISTRIBUCIÓN ---
    with tab_distribucion:
        with st.spinner("Generando gráficos..."):
            col_g1, col_g2, col_g3 = st.columns(3)

            with col_g1:
                st.markdown("**💼 Por activo**")
                df_peso = pd.DataFrame({
                    "Ticker": [f["Ticker"] for f in filas],
                    "Peso": [float(f["Peso"].replace("%", "")) for f in filas]
                })
                fig1 = px.pie(df_peso, names="Ticker", values="Peso", hole=0.4)
                fig1.update_traces(textposition="inside", textinfo="percent+label")
                fig1.update_layout(showlegend=False, margin=dict(t=20, b=20, l=20, r=20))
                st.plotly_chart(fig1, width='stretch', key="pie_activo")

            with col_g2:
                st.markdown("**🏭 Por sector**")
                sectores = {}
                for pos, _, _, _, vm_base, _ in valores:
                    info = obtener_info_ticker(pos["ticker"])
                    s = info.get("sector", "Desconocido") or "Desconocido"
                    sectores[s] = sectores.get(s, 0) + vm_base
                if efectivo_actual > 0:
                    sectores["💵 Efectivo"] = efectivo_actual
                if sectores:
                    df_s = pd.DataFrame([{"Sector": k, "Valor": v} for k, v in sectores.items()])
                    fig2 = px.pie(df_s, names="Sector", values="Valor", hole=0.4,
                                  color_discrete_sequence=px.colors.qualitative.Set3)
                    fig2.update_traces(textposition="inside", textinfo="percent+label")
                    fig2.update_layout(showlegend=True, margin=dict(t=20, b=20, l=20, r=20),
                                       legend=dict(orientation="h", y=-0.2))
                    st.plotly_chart(fig2, width='stretch', key="pie_sector")

            with col_g3:
                st.markdown("**🌍 Por país**")
                paises = {}
                for pos, _, _, _, vm_base, _ in valores:
                    info = obtener_info_ticker(pos["ticker"])
                    p = info.get("country", "Desconocido") or "Desconocido"
                    paises[p] = paises.get(p, 0) + vm_base
                if efectivo_actual > 0:
                    paises["💵 Efectivo"] = efectivo_actual
                if paises:
                    df_p = pd.DataFrame([{"País": k, "Valor": v} for k, v in paises.items()])
                    fig3 = px.pie(df_p, names="País", values="Valor", hole=0.4,
                                  color_discrete_sequence=px.colors.qualitative.Pastel)
                    fig3.update_traces(textposition="inside", textinfo="percent+label")
                    fig3.update_layout(showlegend=True, margin=dict(t=20, b=20, l=20, r=20),
                                       legend=dict(orientation="h", y=-0.2))
                    st.plotly_chart(fig3, width='stretch', key="pie_pais")

    # --- TAB 3: EVOLUCIÓN VS ÍNDICE ---
    with tab_evolucion:
        st.markdown("**📈 Rentabilidad Comparada (%)**")
        st.caption("💡 Ambas líneas muestran el % de crecimiento acumulado desde la primera fecha.")

        fechas_compra = [p.get("fecha_compra") for p in cartera if p.get("fecha_compra")]
        if not fechas_compra:
            st.info("Añade fechas de compra para ver la evolución.")
        else:
            fecha_ini = min(fechas_compra)
            c1, c2, c3 = st.columns([1, 1, 1])
            with c1:
                idx_sel = st.selectbox("Índice", list(INDICES_COMPARACION.keys()), key="idx_pct")
            with c2:
                comparar = st.toggle(f"Comparar con {idx_sel}", True, key="cmp_pct")
            with c3:
                periodo = st.selectbox("Periodo",
                                       ["Todo", "5 años", "1 año", "Año actual", "6 meses", "1 mes"],
                                       key="per_pct")

            fecha_start = calcular_fecha_inicio(periodo, fecha_ini)
            ticker_idx = INDICES_COMPARACION[idx_sel]

            try:
                with st.spinner("Calculando rentabilidad..."):
                    # --- SERIE CARTERA (%) ---
                    hists = {}
                    for p in cartera:
                        h = obtener_historico(p["ticker"], fecha_start)
                        if not h.empty:
                            h = h.ffill()
                            h.index = pd.to_datetime(h.index)
                            if h.index.tz is not None:
                                h.index = h.index.tz_localize(None)
                            hists[p["ticker"]] = h

                    if not hists:
                        st.warning("Sin datos históricos de cartera.")
                    else:
                        all_dates = sorted(set().union(*[set(h.index) for h in hists.values()]))
                        vals, dates_ok = [], []

                        for dt in all_dates:
                            total_dt = 0.0
                            ds = str(dt.date())
                            for p in cartera:
                                tk = p["ticker"]
                                if tk not in hists or dt not in hists[tk].index:
                                    continue
                                accs = estimar_acciones_en_fecha(tk, p.get("movimientos", []), ds)
                                if accs > 0:
                                    v = accs * float(hists[tk].loc[dt])
                                    dv = p.get("divisa", "USD")
                                    if dv != divisa_base:
                                        v = convertir_a_divisa_base(v, dv, divisa_base)
                                    total_dt += v
                            if total_dt > 0.01:
                                vals.append(total_dt)
                                dates_ok.append(dt)

                        if len(dates_ok) < 2:
                            st.warning("Datos insuficientes para calcular rentabilidad.")
                        else:
                            serie_valores = pd.Series(vals, index=pd.DatetimeIndex(dates_ok))
                            valor_inicial = serie_valores.iloc[0]
                            # Rentabilidad % acumulada: parte de 0%
                            serie_cartera_pct = ((serie_valores / valor_inicial) - 1) * 100

                            # --- SERIE ÍNDICE (%) ---
                            serie_idx_pct = None
                            if comparar:
                                try:
                                    raw = yf.Ticker(ticker_idx).history(
                                        start=str(pd.Timestamp(fecha_start).date()), auto_adjust=True
                                    )
                                    if raw is not None and not raw.empty:
                                        if isinstance(raw.columns, pd.MultiIndex):
                                            ci = raw[("Close", ticker_idx)].copy()
                                        else:
                                            ci = raw["Close"].copy()
                                        if isinstance(ci, pd.DataFrame):
                                            ci = ci.iloc[:, 0]
                                        ci.index = pd.to_datetime(ci.index)
                                        if ci.index.tz is not None:
                                            ci.index = ci.index.tz_localize(None)
                                        ci = ci.ffill().bfill()

                                        # Alinear con fecha inicio cartera
                                        fd = serie_cartera_pct.index[0]
                                        ok = ci.index[ci.index >= fd]
                                        if len(ok) > 0 and ci.loc[ok[0]] > 0:
                                            ci = ci.loc[ok[0]:]
                                            precio_inicial_idx = ci.iloc[0]
                                            serie_idx_pct = ((ci / precio_inicial_idx) - 1) * 100
                                except Exception as e:
                                    logger.warning(f"Error obteniendo índice {ticker_idx}: {e}")

                            # --- GRÁFICO SIMPLE DE % ---
                            fig = go.Figure()
                            fig.add_trace(go.Scatter(
                                x=serie_cartera_pct.index, y=serie_cartera_pct.values,
                                name="Mi Cartera", line=dict(color="#26a69a", width=2.5)
                            ))
                            if serie_idx_pct is not None:
                                fig.add_trace(go.Scatter(
                                    x=serie_idx_pct.index, y=serie_idx_pct.values,
                                    name=idx_sel, line=dict(color="#D32F2F", width=2.5, dash="dot")
                                ))
                            fig.add_hline(y=0, line_dash="dot", line_color="rgba(150,150,150,0.5)")

                            fig.update_layout(
                                yaxis_title="Rentabilidad Acumulada (%)",
                                xaxis_title="Fecha",
                                legend=dict(orientation="h", y=-0.2),
                                margin=dict(t=20, b=20, l=20, r=20),
                                hovermode="x unified",
                                xaxis=dict(tickformat="%d/%m/%Y"),
                            )
                            st.plotly_chart(fig, width='stretch', key="evol_pct")

                            # --- MÉTRICAS FINALES ---
                            rc = serie_cartera_pct.iloc[-1]
                            if serie_idx_pct is not None:
                                ri = serie_idx_pct.iloc[-1]
                                alpha = rc - ri
                                m1, m2, m3 = st.columns(3)
                                m1.metric("📈 Mi Cartera", f"{rc:+.2f}%")
                                m2.metric(f"📊 {idx_sel}", f"{ri:+.2f}%")
                                m3.metric("⚡ Alpha", f"{alpha:+.2f}%")
                            else:
                                m1, m2 = st.columns(2)
                                m1.metric("📈 Mi Cartera", f"{rc:+.2f}%")
                                m2.metric("💵 Valor Actual", fmt(serie_valores.iloc[-1]))

            except Exception as e:
                logger.error(f"Error evol %: {e}", exc_info=True)
                st.error(f"Error al calcular rentabilidad: {e}")