"""
Vista: 💰 Dividendos
v5.0 - Con st.fragment para filtros aislados
"""
import streamlit as st
import pandas as pd
from datetime import datetime

from utils.formatting import formatear_fecha
from config.constants import DIVISAS_INFO
from utils.formatting import formatear_dinero_puro
from core.market_data import obtener_divisa_ticker, obtener_dividendos, convertir_a_divisa_base
from core.portfolio import estimar_acciones_en_fecha


def mostrar_dividendos(cartera: list, divisa_base: str):
    """Renderiza la vista completa del historial de dividendos."""
    st.header("💰 Historial de Dividendos")
    st.markdown(f"Cálculo **exacto** de dividendos. Importes en **divisa original** y **{divisa_base}**.")

    # ==========================================
    # CÁLCULO DE DATOS BASE (solo una vez por rerun global)
    # ==========================================
    todos_los_dividendos = []
    for pos in cartera:
        ticker = pos["ticker"]
        divisa_ticker = obtener_divisa_ticker(ticker)
        dividendos_yf = obtener_dividendos(ticker)
        if not dividendos_yf.empty:
            fecha_compra_pos = pd.Timestamp(pos.get("fecha_compra", "2000-01-01"))
            divs_desde_compra = dividendos_yf[dividendos_yf.index >= fecha_compra_pos]
            for fecha_ex, importe in divs_desde_compra.items():
                fecha_ex_str = str(fecha_ex.date())
                acciones_en_es_momento = estimar_acciones_en_fecha(ticker, pos.get("movimientos", []), fecha_ex_str)
                if acciones_en_es_momento > 0:
                    importe_total = float(importe) * acciones_en_es_momento
                    importe_total_base = convertir_a_divisa_base(importe_total, divisa_ticker, divisa_base)
                    cobrado = fecha_ex_str in pos.get("dividendos_cobrados", [])
                    if cobrado:
                        year = fecha_ex.year
                        todos_los_dividendos.append({
                            "Año": year, "Fecha Ex-Div": fecha_ex_str, "Ticker": ticker, "Divisa": divisa_ticker,
                            "Acciones en esa fecha": acciones_en_es_momento, "Importe/Acción": float(importe),
                            "Total Original": importe_total, "Total Base": importe_total_base, "Estado": "✅ Cobrado"
                        })

    if not todos_los_dividendos:
        st.info("Aún no hay dividendos cobrados registrados en tu cartera.")
        return

    df_divs = pd.DataFrame(todos_los_dividendos)
    df_divs = df_divs.sort_values(by="Fecha Ex-Div", ascending=False)

    # Resumen global (fuera del fragment: no cambia con filtros)
    st.subheader("📊 Resumen")
    años_disponibles = sorted(df_divs["Año"].unique(), reverse=True)
    tickers_disponibles = sorted(df_divs["Ticker"].unique())

    col1, col2, col3, col4 = st.columns(4)
    col1.metric(f"💰 Total histórico ({divisa_base})", formatear_dinero_puro(df_divs["Total Base"].sum(), divisa_base))
    col2.metric("💱 Pagos totales", f"{df_divs.shape[0]}")
    col3.metric(f"💰 {datetime.now().year} ({divisa_base})", formatear_dinero_puro(df_divs[df_divs["Año"] == datetime.now().year]["Total Base"].sum(), divisa_base))
    col4.metric("🏢 Empresas con dividendos", f"{len(tickers_disponibles)}")

    st.divider()

    # ==========================================
    # FRAGMENT: Filtros + Tabla filtrada (rerun aislado)
    # ==========================================
    @st.fragment
    def _filtros_y_tabla(df: pd.DataFrame, años: list, tickers: list, divisa: str):
        with st.expander("🔍 Filtros", expanded=True):
            col_f1, col_f2 = st.columns(2)
            with col_f1:
                años_con_opcion = ["Todos"] + años
                año_seleccionado = st.selectbox("📅 Filtrar por año", años_con_opcion, key="filtro_div_año")
            with col_f2:
                tickers_con_opcion = ["Todas"] + tickers
                ticker_seleccionado = st.selectbox("🏢 Filtrar por empresa", tickers_con_opcion, key="filtro_div_ticker")

        filtros_activos = []
        if año_seleccionado != "Todos":
            filtros_activos.append(f"📅 Año: {año_seleccionado}")
        if ticker_seleccionado != "Todas":
            filtros_activos.append(f"🏢 Empresa: {ticker_seleccionado}")

        if filtros_activos:
            st.info(f"**Filtros activos:** {' | '.join(filtros_activos)}")
        else:
            st.info("**Sin filtros:** Mostrando todos los dividendos")

        df_filtrado = df.copy()
        if año_seleccionado != "Todos":
            df_filtrado = df_filtrado[df_filtrado["Año"] == año_seleccionado]
        if ticker_seleccionado != "Todas":
            df_filtrado = df_filtrado[df_filtrado["Ticker"] == ticker_seleccionado]

        if not df_filtrado.empty:
            with st.expander(f"📋 Detalle ({len(df_filtrado)} dividendos)", expanded=True):
                col_r1, col_r2, col_r3 = st.columns(3)
                col_r1.metric(f"💰 Total filtrado ({divisa})", formatear_dinero_puro(df_filtrado["Total Base"].sum(), divisa))
                col_r2.metric("📊 Pagos", f"{df_filtrado.shape[0]}")
                col_r3.metric("🏢 Empresas", f"{df_filtrado['Ticker'].nunique()}")

                st.divider()

                df_mostrar = df_filtrado.copy()
                df_mostrar["Importe/Acción"] = df_mostrar.apply(
                    lambda row: f"{DIVISAS_INFO.get(row['Divisa'], {}).get('simbolo', '')}{row['Importe/Acción']:.4f}", axis=1)
                df_mostrar["Total Original"] = df_mostrar.apply(
                    lambda row: f"{DIVISAS_INFO.get(row['Divisa'], {}).get('simbolo', '')}{row['Total Original']:.2f}", axis=1)
                df_mostrar["Total Base"] = df_mostrar["Total Base"].apply(lambda x: formatear_dinero_puro(x, divisa))
                df_mostrar["Acciones en esa fecha"] = df_mostrar["Acciones en esa fecha"].apply(lambda x: f"{x:.2f}")
                df_mostrar["Fecha Ex-Div"] = df_mostrar["Fecha Ex-Div"].apply(formatear_fecha)
            
                st.dataframe(
                    df_mostrar[["Fecha Ex-Div", "Ticker", "Divisa", "Acciones en esa fecha",
                                "Importe/Acción", "Total Original", "Total Base", "Estado"]].rename(
                        columns={"Fecha Ex-Div": "Fecha Ex-Dividendo", "Importe/Acción": "Importe/Acción (orig.)",
                                 "Total Original": "Total (orig.)", "Total Base": f"Total ({divisa})"}
                    ), width='stretch', hide_index=True)
        else:
            st.warning("No hay dividendos que coincidan con los filtros.")

        st.divider()

        # Botón de descarga (dentro del fragment para usar el df_filtrado actual)
        col_btn, _ = st.columns([1, 3])
        with col_btn:
            if año_seleccionado != "Todos" and ticker_seleccionado != "Todas":
                nombre_archivo = f"dividendos_{ticker_seleccionado}_{año_seleccionado}.csv"
                etiqueta = f"📥 Descargar {ticker_seleccionado} {año_seleccionado}"
            elif año_seleccionado != "Todos":
                nombre_archivo = f"dividendos_{año_seleccionado}.csv"
                etiqueta = f"📥 Descargar {año_seleccionado}"
            elif ticker_seleccionado != "Todas":
                nombre_archivo = f"dividendos_{ticker_seleccionado}.csv"
                etiqueta = f"📥 Descargar {ticker_seleccionado}"
            else:
                nombre_archivo = "dividendos_historico.csv"
                etiqueta = "📥 Descargar histórico completo"

            csv = df_filtrado.to_csv(index=False, encoding='utf-8').encode('utf-8')
            st.download_button(label=etiqueta, data=csv, file_name=nombre_archivo, mime="text/csv", width='stretch')

    # Llamar al fragment con los datos base
    _filtros_y_tabla(df_divs, años_disponibles, tickers_disponibles, divisa_base)