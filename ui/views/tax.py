"""
Vista: 🧾 Declaración de la Renta (FIFO)
v5.0 - Con st.fragment para filtro de año fiscal aislado
"""
import streamlit as st
import pandas as pd
from datetime import datetime

from utils.formatting import formatear_dinero_puro, formatear_fecha
from config.constants import TRAMOS_AHORRO_ESPANA, calcular_impuesto_ahorro_espana
from utils.formatting import formatear_dinero_puro
from core.market_data import obtener_divisa_ticker, convertir_a_divisa_base
from core.portfolio import estimar_acciones_en_fecha


def mostrar_renta(cartera: list, divisa_base: str):
    """Renderiza la vista completa de declaración de la renta."""
    st.header("🧾 Declaración de la Renta")
    st.markdown(f"Cálculo FIFO de ganancias/pérdidas patrimoniales en **{divisa_base}**.")

    # ==========================================
    # CÁLCULO DE DATOS FISCALES BASE
    # ==========================================
    todas_las_operaciones = []

    for pos in cartera:
        ticker = pos["ticker"]
        divisa_ticker = obtener_divisa_ticker(ticker)
        movimientos = pos.get("movimientos", [])

        if not movimientos:
            continue

        compras_pendientes = []
        movimientos_ordenados = sorted(movimientos, key=lambda x: x.get("fecha", ""))

        for mov in movimientos_ordenados:
            tipo = mov.get("tipo", "COMPRA")
            fecha = mov.get("fecha", "")
            acciones = float(mov.get("acciones", 0))
            precio = float(mov.get("precio", 0))
            comision = float(mov.get("comision", 0))
            retencion = float(mov.get("retencion", 0))

            if tipo == "COMPRA":
                coste_total = (acciones * precio) + comision
                compras_pendientes.append({
                    "fecha": fecha, "acciones": acciones,
                    "precio": precio, "coste_total": coste_total,
                    "restante": acciones
                })

            elif tipo == "VENTA" and acciones > 0:
                acciones_por_vender = acciones
                ingreso_neto = (acciones * precio) - comision - retencion
                ingreso_base = convertir_a_divisa_base(ingreso_neto, divisa_ticker, divisa_base)
                coste_fifo_base = 0.0
                fecha_compra_original = ""

                while acciones_por_vender > 0.001 and compras_pendientes:
                    compra = compras_pendientes[0]
                    acciones_usadas = min(acciones_por_vender, compra["restante"])
                    coste_proporcional = (compra["coste_total"] / compra["acciones"]) * acciones_usadas if compra["acciones"] > 0 else 0
                    coste_fifo_base += convertir_a_divisa_base(coste_proporcional, divisa_ticker, divisa_base)

                    if not fecha_compra_original:
                        fecha_compra_original = compra["fecha"]

                    compra["restante"] -= acciones_usadas
                    acciones_por_vender -= acciones_usadas

                    if compra["restante"] <= 0.001:
                        compras_pendientes.pop(0)

                ganancia = ingreso_base - coste_fifo_base
                year_venta = int(fecha[:4]) if fecha else datetime.now().year

                todas_las_operaciones.append({
                    "Año Fiscal": year_venta,
                    "Ticker": ticker,
                    "Fecha Venta": fecha,
                    "Fecha Compra (FIFO)": fecha_compra_original,
                    "Acciones Vendidas": f"{acciones:.2f}",
                    "Ingreso Neto": ingreso_base,
                    "Coste FIFO": coste_fifo_base,
                    "Ganancia/Pérdida": ganancia,
                    "Divisa Orig.": divisa_ticker
                })

    if not todas_las_operaciones:
        st.info("No hay ventas registradas. La declaración de renta estará vacía hasta que vendas alguna posición.")
        return

    df_ops = pd.DataFrame(todas_las_operaciones)
    df_ops = df_ops.sort_values(by="Fecha Venta", ascending=False)
    años_fiscales = sorted(df_ops["Año Fiscal"].unique(), reverse=True)

    # Resumen global (fuera del fragment)
    st.subheader("📊 Resumen Global")
    col1, col2, col3 = st.columns(3)
    total_ganancias = df_ops[df_ops["Ganancia/Pérdida"] > 0]["Ganancia/Pérdida"].sum()
    total_perdidas = df_ops[df_ops["Ganancia/Pérdida"] < 0]["Ganancia/Pérdida"].sum()
    neto = total_ganancias + total_perdidas
    col1.metric("💚 Ganancias totales", formatear_dinero_puro(total_ganancias, divisa_base))
    col2.metric("🔴 Pérdidas totales", formatear_dinero_puro(total_perdidas, divisa_base))
    col3.metric("⚖️ Resultado neto", formatear_dinero_puro(neto, divisa_base))

    st.divider()

    # ==========================================
    # FRAGMENT: Filtro año fiscal + Tabla + Impuestos
    # ==========================================
    @st.fragment
    def _filtro_y_tabla_renta(df: pd.DataFrame, años: list, divisa: str):
        año_seleccionado = st.selectbox(
            "📅 Selecciona año fiscal",
            años,
            index=0,
            key="filtro_renta_año"
        )

        df_filtrado = df[df["Año Fiscal"] == año_seleccionado].copy()

        if df_filtrado.empty:
            st.warning(f"No hay operaciones en el año fiscal {año_seleccionado}.")
            return

        # Métricas del año seleccionado
        ganancias_año = df_filtrado[df_filtrado["Ganancia/Pérdida"] > 0]["Ganancia/Pérdida"].sum()
        perdidas_año = df_filtrado[df_filtrado["Ganancia/Pérdida"] < 0]["Ganancia/Pérdida"].sum()
        base_imponible = max(0, ganancias_año + perdidas_año)
        impuesto = calcular_impuesto_ahorro_espana(base_imponible)

        col_m1, col_m2, col_m3, col_m4 = st.columns(4)
        col_m1.metric("💚 Ganancias", formatear_dinero_puro(ganancias_año, divisa))
        col_m2.metric("🔴 Pérdidas", formatear_dinero_puro(perdidas_año, divisa))
        col_m3.metric("📋 Base imponible", formatear_dinero_puro(base_imponible, divisa))
        col_m4.metric("💸 Impuesto estimado", formatear_dinero_puro(impuesto, divisa))

        # Desglose por tramos
        if base_imponible > 0:
            with st.expander("📊 Desglose por tramos IRPF", expanded=False):
                tramos_rows = []
                restante = base_imponible
                for tramo in TRAMOS_AHORRO_ESPANA:
                    if restante <= 0:
                        break
                    base_tramo = min(restante, tramo["hasta"] - tramo["desde"])
                    cuota_tramo = base_tramo * tramo["tipo"] / 100
                    tramos_rows.append({
                        "Tramo": f"{tramo['desde']:,.0f}€ – {tramo['hasta']:,.0f}€",
                        "Tipo": f"{tramo['tipo']}%",
                        "Base": formatear_dinero_puro(base_tramo, divisa),
                        "Cuota": formatear_dinero_puro(cuota_tramo, divisa)
                    })
                    restante -= base_tramo
                st.dataframe(pd.DataFrame(tramos_rows), width='stretch', hide_index=True)

        st.divider()

        # Tabla de operaciones
        st.markdown(f"**📋 Operaciones del ejercicio {año_seleccionado}**")
        df_mostrar = df_filtrado.copy()
        df_mostrar["Fecha Venta"] = df_mostrar["Fecha Venta"].apply(formatear_fecha)
        df_mostrar["Fecha Compra (FIFO)"] = df_mostrar["Fecha Compra (FIFO)"].apply(formatear_fecha)
        df_mostrar["Ingreso Neto"] = df_mostrar["Ingreso Neto"].apply(lambda x: formatear_dinero_puro(x, divisa))
        df_mostrar["Coste FIFO"] = df_mostrar["Coste FIFO"].apply(lambda x: formatear_dinero_puro(x, divisa))
        df_mostrar["Ganancia/Pérdida"] = df_mostrar["Ganancia/Pérdida"].apply(lambda x: formatear_dinero_puro(x, divisa))

        st.dataframe(
            df_mostrar[["Ticker", "Fecha Venta", "Fecha Compra (FIFO)", "Acciones Vendidas",
                        "Ingreso Neto", "Coste FIFO", "Ganancia/Pérdida", "Divisa Orig."]],
            width='stretch', hide_index=True
        )

        st.divider()

        # Descarga CSV
        csv = df_filtrado.to_csv(index=False, encoding='utf-8').encode('utf-8')
        st.download_button(
            label=f"📥 Descargar declaración {año_seleccionado}",
            data=csv,
            file_name=f"renta_{año_seleccionado}.csv",
            mime="text/csv",
            width='stretch'
        )

    _filtro_y_tabla_renta(df_ops, años_fiscales, divisa_base)