"""
Vista: ✏️ Editar Movimientos
Permite editar, añadir y eliminar movimientos de una posición específica.
"""
import streamlit as st
from datetime import date, datetime

from utils.formatting import formatear_dinero_puro
from core.portfolio import recalcular_posicion_desde_movimientos
from core.storage import guardar_datos


def mostrar_editar_movimientos(ticker_edit: str, cartera: list, divisa_base: str, datos: dict):
    """Renderiza la vista completa de edición de movimientos de una posición."""
    pos_edit = next((p for p in cartera if p["ticker"] == ticker_edit), None)
    if pos_edit is None:
        st.warning(f"❌ Posición {ticker_edit} no encontrada.")
        if st.button("← Volver a la cartera"):
            st.session_state.vista_actual = "📊 Mi Cartera"
            st.rerun()
        return
    
    divisa_ticker = pos_edit.get("divisa", "USD")
    movimientos = pos_edit.get("movimientos", [])
    
    # Helper local para formateo
    def fmt(valor, divisa=None):
        return formatear_dinero_puro(valor, divisa if divisa else divisa_base)
    
    st.header(f"✏️ Editar movimientos de {ticker_edit}")
    
    # Resumen actual
    col_r1, col_r2, col_r3, col_r4 = st.columns(4)
    col_r1.metric("📊 Acciones actuales", f"{pos_edit['acciones']:.2f}")
    col_r2.metric("💰 Precio medio", fmt(pos_edit['precio_compra'], divisa_ticker))
    col_r3.metric("📅 Fecha primera compra", pos_edit.get("fecha_compra", "—"))
    col_r4.metric("📋 Total movimientos", len(movimientos))
    st.divider()
    
    # ==========================================
    # LISTA DE MOVIMIENTOS
    # ==========================================
    st.markdown("### 📋 Historial de movimientos")
    if not movimientos:
        st.info("No hay movimientos registrados para esta posición.")
    else:
        movimientos_ordenados = sorted(movimientos, key=lambda x: x.get("fecha", ""), reverse=True)
        for idx, mov in enumerate(movimientos_ordenados):
            tipo = mov.get("tipo", "COMPRA")
            emoji = "🟢" if tipo == "COMPRA" else "🔴"
            fecha = mov.get("fecha", "")
            acciones = mov.get("acciones", 0)
            precio = mov.get("precio", 0)
            comision = mov.get("comision", 0)
            retencion = mov.get("retencion", 0)
            
            with st.expander(f"{emoji} {tipo} — {fecha} — {acciones:.2f} acciones a {fmt(precio, divisa_ticker)}", expanded=False):
                col_m1, col_m2, col_m3, col_m4, col_m5 = st.columns(5)
                with col_m1:
                    nuevo_tipo = st.selectbox("Tipo", ["COMPRA", "VENTA"],
                                              index=0 if tipo == "COMPRA" else 1,
                                              key=f"edit_tipo_{ticker_edit}_{idx}")
                with col_m2:
                    nueva_fecha = st.date_input("Fecha",
                                                value=datetime.strptime(fecha, "%Y-%m-%d").date() if fecha else date.today(),
                                                key=f"edit_fecha_{ticker_edit}_{idx}")
                with col_m3:
                    nuevas_acciones = st.number_input("Acciones", min_value=0.01, value=float(acciones),
                                                      step=0.01, format="%.2f", key=f"edit_acc_{ticker_edit}_{idx}")
                with col_m4:
                    nuevo_precio = st.number_input("Precio", min_value=0.0, value=float(precio),
                                                   step=0.01, format="%.2f", key=f"edit_precio_{ticker_edit}_{idx}")
                with col_m5:
                    nueva_comision = st.number_input("Comisión", min_value=0.0, value=float(comision),
                                                     step=0.01, format="%.2f", key=f"edit_com_{ticker_edit}_{idx}")
                
                nueva_retencion = 0.0
                if nuevo_tipo == "VENTA":
                    nueva_retencion = st.number_input("Retención", min_value=0.0, value=float(retencion),
                                                      step=0.01, format="%.2f", key=f"edit_ret_{ticker_edit}_{idx}")
                
                col_b1, col_b2, col_b3 = st.columns(3)
                with col_b1:
                    if st.button("💾 Guardar cambios", key=f"btn_guardar_mov_{ticker_edit}_{idx}", type="primary"):
                        mov_original_idx = movimientos.index(mov)
                        movimientos[mov_original_idx] = {
                            "tipo": nuevo_tipo, "fecha": str(nueva_fecha),
                            "acciones": nuevas_acciones, "precio": nuevo_precio,
                            "comision": nueva_comision, "retencion": nueva_retencion
                        }
                        recalcular_posicion_desde_movimientos(pos_edit)
                        guardar_datos(datos)
                        st.success("✓ Movimiento actualizado y posición recalculada")
                        st.rerun()
                with col_b2:
                    if st.button("🗑️ Eliminar movimiento", key=f"btn_eliminar_mov_{ticker_edit}_{idx}"):
                        movimientos.remove(mov)
                        recalcular_posicion_desde_movimientos(pos_edit)
                        guardar_datos(datos)
                        st.success("✓ Movimiento eliminado y posición recalculada")
                        st.rerun()
                st.divider()
    
    # ==========================================
    # AÑADIR NUEVO MOVIMIENTO
    # ==========================================
    with st.expander("➕ Añadir nuevo movimiento", expanded=False):
        col_n1, col_n2, col_n3, col_n4, col_n5 = st.columns(5)
        with col_n1:
            nuevo_tipo_mov = st.selectbox("Tipo", ["COMPRA", "VENTA"], key=f"nuevo_tipo_{ticker_edit}")
        with col_n2:
            nueva_fecha_mov = st.date_input("Fecha", value=date.today(), key=f"nuevo_fecha_{ticker_edit}")
        with col_n3:
            nuevas_acciones_mov = st.number_input("Acciones", min_value=0.01, step=0.01, format="%.2f", key=f"nuevo_acc_{ticker_edit}")
        with col_n4:
            nuevo_precio_mov = st.number_input("Precio", min_value=0.0, step=0.01, format="%.2f", key=f"nuevo_precio_{ticker_edit}")
        with col_n5:
            nueva_comision_mov = st.number_input("Comisión", min_value=0.0, value=0.0, step=0.01, format="%.2f", key=f"nuevo_com_{ticker_edit}")
        
        nueva_retencion_mov = 0.0
        if nuevo_tipo_mov == "VENTA":
            nueva_retencion_mov = st.number_input("Retención", min_value=0.0, value=0.0,
                                                   step=0.01, format="%.2f", key=f"nuevo_ret_{ticker_edit}")
        
        if st.button("➕ Añadir movimiento", key=f"btn_anadir_mov_{ticker_edit}", type="primary"):
            nuevo_mov = {
                "tipo": nuevo_tipo_mov, "fecha": str(nueva_fecha_mov),
                "acciones": nuevas_acciones_mov, "precio": nuevo_precio_mov,
                "comision": nueva_comision_mov, "retencion": nueva_retencion_mov
            }
            if "movimientos" not in pos_edit:
                pos_edit["movimientos"] = []
            pos_edit["movimientos"].append(nuevo_mov)
            recalcular_posicion_desde_movimientos(pos_edit)
            guardar_datos(datos)
            st.success("✓ Movimiento añadido y posición recalculada")
            st.rerun()
    
    st.divider()
    
    # ==========================================
    # BOTONES FINALES
    # ==========================================
    col_f1, col_f2, col_f3 = st.columns(3)
    with col_f1:
        if st.button("🔄 Recalcular todo", width='stretch'):
            recalcular_posicion_desde_movimientos(pos_edit)
            guardar_datos(datos)
            st.success("✓ Posición recalculada desde todos los movimientos")
            st.rerun()
    with col_f2:
        if st.button("← Volver a la cartera", width='stretch', type="primary"):
            st.session_state.vista_actual = "📊 Mi Cartera"
            st.rerun()
    with col_f3:
        if st.button(f"📈 Ver detalle de {ticker_edit}", width='stretch'):
            st.session_state.vista_actual = f"POSICION_{ticker_edit}"
            st.rerun()