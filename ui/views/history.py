"""
Vista: 📜 Historial de Operaciones
v5.0 - Con st.fragment para filtros aislados + Divisa original correcta
"""
import streamlit as st
import pandas as pd
from datetime import datetime

from utils.formatting import formatear_fecha
from utils.formatting import formatear_dinero_puro
from core.market_data import obtener_divisa_ticker, convertir_a_divisa_base


def mostrar_historial(datos: dict, divisa_base: str):
    """Renderiza la vista completa del historial de operaciones."""
    st.header("📜 Historial de Operaciones")
    st.markdown(f"Registro cronológico de todas las operaciones realizadas.")

    # ==========================================
    # PREPARACIÓN DE DATOS BASE
    # ==========================================
    operaciones = datos.get("operaciones", [])

    if not operaciones:
        st.info("No hay operaciones registradas todavía.")
        return

    df_ops = pd.DataFrame(operaciones)
    try:
        df_ops['timestamp'] = pd.to_datetime(df_ops['timestamp'])
    except Exception:
        pass

    df_ops = df_ops.sort_values(by="timestamp", ascending=False)

    # Obtener divisa original: usar divisa_orig si existe, si no obtener del ticker
    def _get_divisa_orig(row):
        if "divisa_orig" in row and row["divisa_orig"]:
            return row["divisa_orig"]
        if row["ticker"] != "-":
            return obtener_divisa_ticker(row["ticker"])
        return divisa_base

    df_ops["divisa_orig"] = df_ops.apply(_get_divisa_orig, axis=1)

    # Opciones para filtros
    tipos_disponibles = sorted(df_ops["tipo"].unique())

    # Resumen global (fuera del fragment)
    st.subheader("📊 Resumen Global")
    col1, col2, col3 = st.columns(3)
    total_operaciones = len(df_ops)

    # Volumen total convertido a divisa base para el resumen
    volumen_total = 0.0
    for _, row in df_ops.iterrows():
        try:
            volumen_total += convertir_a_divisa_base(float(row["total"]), row["divisa_orig"], divisa_base)
        except Exception:
            volumen_total += float(row.get("total", 0))

    col1.metric("📋 Total operaciones", f"{total_operaciones}")
    col2.metric("💰 Volumen total", formatear_dinero_puro(volumen_total, divisa_base))
    col3.metric("📅 Última operación", df_ops.iloc[0]["timestamp"].strftime("%d/%m/%Y") if not df_ops.empty else "-")

    st.divider()

    # ==========================================
    # FRAGMENT: Filtros + Tabla filtrada
    # ==========================================
    @st.fragment
    def _filtros_y_tabla_historial(df: pd.DataFrame, tipos: list, divisa: str):
        with st.expander("🔍 Filtros", expanded=True):
            col_f1, col_f2, col_f3 = st.columns(3)
            with col_f1:
                tipo_seleccionado = st.selectbox(
                    "Tipo de operación",
                    ["Todos"] + tipos,
                    key="filtro_hist_tipo"
                )
            with col_f2:
                fecha_inicio = st.date_input(
                    "Desde",
                    value=None,
                    key="filtro_hist_desde"
                )
            with col_f3:
                fecha_fin = st.date_input(
                    "Hasta",
                    value=None,
                    key="filtro_hist_hasta"
                )

        # Aplicar filtros
        df_filtrado = df.copy()

        if tipo_seleccionado != "Todos":
            df_filtrado = df_filtrado[df_filtrado["tipo"] == tipo_seleccionado]

        if fecha_inicio:
            df_filtrado = df_filtrado[df_filtrado["timestamp"] >= pd.Timestamp(fecha_inicio)]

        if fecha_fin:
            fecha_fin_ts = pd.Timestamp(fecha_fin).replace(hour=23, minute=59, second=59)
            df_filtrado = df_filtrado[df_filtrado["timestamp"] <= fecha_fin_ts]

        if df_filtrado.empty:
            st.warning("No hay operaciones que coincidan con los filtros seleccionados.")
            return

        # Métricas del filtro actual (convertidas a divisa base)
        volumen_filtrado = 0.0
        for _, row in df_filtrado.iterrows():
            try:
                volumen_filtrado += convertir_a_divisa_base(float(row["total"]), row["divisa_orig"], divisa)
            except Exception:
                volumen_filtrado += float(row.get("total", 0))

        st.info(f"**Operaciones mostradas:** {len(df_filtrado)} | **Volumen filtrado:** {formatear_dinero_puro(volumen_filtrado, divisa)}")

        # Preparar tabla: Precio y Total en DIVISA ORIGINAL del ticker
        # Los valores numéricos YA están en divisa original, solo formateamos con el símbolo correcto
        df_show = df_filtrado.copy()
        df_show["Fecha"] = df_show["timestamp"].apply(
            lambda x: f"{formatear_fecha(x)} {x.strftime('%H:%M')}" if hasattr(x, 'strftime') else formatear_fecha(x)
        )
                # Debug: Verificar formato antes de mostrar
        st.info(f"🔍 Ejemplo fecha raw: {df_filtrado.iloc[0]['timestamp']} | Formateada: {df_show.iloc[0]['Fecha']}")
        df_show["Precio"] = df_show.apply(
            lambda row: formatear_dinero_puro(float(row["precio"]), row["divisa_orig"]), axis=1
        )
        df_show["Total"] = df_show.apply(
            lambda row: formatear_dinero_puro(float(row["total"]), row["divisa_orig"]), axis=1
        )

        cols_display = ["Fecha", "tipo", "ticker", "acciones", "Precio", "Total", "concepto"]
        rename_map = {
            "tipo": "Tipo",
            "ticker": "Activo",
            "acciones": "Cantidad",
            "concepto": "Concepto"
        }

        st.dataframe(
            df_show[cols_display].rename(columns=rename_map),
            width='stretch',
            hide_index=True,
            column_config={
                "Fecha": st.column_config.TextColumn("Fecha", width="medium"),
                "Tipo": st.column_config.TextColumn("Tipo", width="small"),
                "Activo": st.column_config.TextColumn("Activo", width="medium"),
                "Cantidad": st.column_config.NumberColumn("Cantidad", format="%.2f", width="small"),
                "Precio": st.column_config.TextColumn("Precio Unit.", width="small"),
                "Total": st.column_config.TextColumn("Total", width="small"),
                "Concepto": st.column_config.TextColumn("Concepto", width="large")
            }
        )

        st.divider()

        # Descarga CSV (con divisa original incluida)
        csv = df_filtrado.to_csv(index=False, encoding='utf-8').encode('utf-8')
        nombre_archivo = f"historial_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        st.download_button(
            label="📥 Descargar CSV filtrado",
            data=csv,
            file_name=nombre_archivo,
            mime="text/csv",
            width='stretch'
        )

    _filtros_y_tabla_historial(df_ops, tipos_disponibles, divisa_base)