"""
Vista: 📚 Glosario de Términos Financieros
"""
import streamlit as st


def mostrar_glosario():
    """Renderiza la vista completa del glosario."""
    st.header("📚 Glosario de Términos Financieros")
    st.markdown("Esta sección explica los conceptos y métricas que utiliza la app para analizar tu cartera.")
    
    with st.expander("📊 Métricas de Rendimiento", expanded=False):
        st.markdown("""
        ### 💰 Precio Medio de Compra
        **Definición:** Precio promedio al que has comprado las acciones, incluyendo comisiones.
        **Fórmula:** `Precio Medio = (Suma de todas las compras + comisiones) / Total de acciones`
        **Ejemplo:** Si compraste 100 acciones a 10€ y luego 50 acciones a 12€, con 3€ de comisión en cada compra:
        - Total invertido: (100×10 + 3) + (50×12 + 3) = 1.606€
        - Precio medio: 1.606 / 150 = **10,71€**
        
        ### 📈 Rendimiento (%)
        **Definición:** Porcentaje de ganancia o pérdida respecto a tu inversión inicial.
        **Fórmula:** `Rendimiento = [(Valor actual - Inversión total) / Inversión total] × 100`
        **Interpretación:**
        - 🔵 **Positivo (+):** Has ganado dinero
        - 🔴 **Negativo (-):** Has perdido dinero
        
        ### 💵 P&L (Profit & Loss)
        **Definición:** Ganancia o pérdida absoluta en dinero (no en porcentaje).
        **Fórmula:** `P&L = Valor actual de mercado - Inversión total (incluyendo comisiones)`
        """)
    
    with st.expander("⚠️ Métricas de Riesgo", expanded=False):
        st.markdown("""
        ### 📉 Volatilidad Anualizada
        **Definición:** Medida de cuánto varía el precio de un activo. Indica la incertidumbre o riesgo.
        **Interpretación:**
        - 🟢 **Baja (<15%):** Precio estable
        - 🟡 **Media (15-25%):** Variaciones moderadas
        - 🔴 **Alta (>25%):** Precio muy variable
        
        ### 📊 Beta (β)
        **Definición:** Mide cuánto se mueve una acción en relación con el mercado (S&P 500).
        **Interpretación:**
        - **Beta = 1.0:** Se mueve igual que el mercado
        - **Beta > 1.0:** Más volátil que el mercado
        - **Beta < 1.0:** Menos volátil que el mercado
        
        ### 📉 Drawdown Máximo
        **Definición:** Mayor caída porcentual desde un máximo histórico hasta un mínimo posterior.
        
        ### ⚖️ Ratio de Sharpe
        **Definición:** Mide la rentabilidad ajustada al riesgo. Cuánto ganas por cada unidad de riesgo asumido.
        **Interpretación:**
        - ⭐ **>2.0:** Excelente
        - ✅ **1.0-2.0:** Bueno
        - ⚠️ **0-1.0:** Aceptable
        - ❌ **<0:** Malo
        """)
    
    with st.expander("📈 Análisis Técnico", expanded=False):
        st.markdown("""
        ### 📏 SMA (Media Móvil Simple)
        **Definición:** Promedio del precio de cierre de los últimos N días.
        **Tipos:**
        - **SMA 50:** Media de los últimos 50 días (tendencia medio plazo)
        - **SMA 200:** Media de los últimos 200 días (tendencia largo plazo)
        
        ### 📊 Bandas de Bollinger
        **Definición:** Tres líneas que muestran la volatilidad del precio.
        **Componentes:**
        1. **Banda central:** SMA 20
        2. **Banda superior:** SMA 20 + (2 × desviación estándar)
        3. **Banda inferior:** SMA 20 - (2 × desviación estándar)
        """)
    
    with st.expander("💰 Dividendos", expanded=False):
        st.markdown("""
        ### 💵 Dividendo por Acción
        **Definición:** Cantidad de dinero que la empresa reparte a cada accionista por acción poseída.
        
        ### 📅 Fecha Ex-Dividendo
        **Definición:** Fecha límite para ser accionista y tener derecho a cobrar el próximo dividendo.
        
        ### 📊 Rentabilidad por Dividendo (Dividend Yield)
        **Definición:** Porcentaje que representa el dividendo anual respecto al precio de la acción.
        **Fórmula:** `Dividend Yield = (Dividendo anual / Precio actual) × 100`
        """)
    
    with st.expander("📚 Conceptos Generales", expanded=False):
        st.markdown("""
        ### 🏢 Ticker (Símbolo)
        **Definición:** Código único que identifica una acción en bolsa.
        **Ejemplos:**
        - AAPL = Apple (NASDAQ)
        - SAN.MC = Santander (Bolsa de Madrid)
        - ZEG.L = Zegona (Bolsa de Londres)
        
        ### 💱 Divisa de Cotización
        **Definición:** Moneda en la que se negocia la acción.
        
        ### 💸 Comisión del Broker
        **Definición:** Cantidad que cobra tu bróker por cada operación de compra/venta.
        
        ### 📊 Split (Desdoblamiento de Acciones)
        **Definición:** División de una acción en varias. El valor total no cambia, solo el número de acciones.
        """)
    
    with st.expander("🎯 Perfil de Riesgo", expanded=False):
        st.markdown("""
        **Definición:** Clasificación del riesgo de una inversión basada en múltiples factores.
        **Clasificación:**
        
        #### 🟢 Bajo Riesgo
        - Volatilidad <15%
        - Beta <0.8
        - Drawdown >-30%
        
        #### 🟡 Riesgo Medio
        - Volatilidad 15-25%
        - Beta 0.8-1.3
        - Drawdown -30% a -50%
        
        #### 🔴 Alto Riesgo
        - Volatilidad >25%
        - Beta >1.3
        - Drawdown <-50%
        """)
    
    st.divider()
    st.info("""
    💡 **¿Tienes dudas sobre algún término?**
    - Consulta la documentación de tu bróker
    - Busca en fuentes fiables (Investopedia, CNMV, SEC)
    - Considera asesorarte con un profesional financiero
    """)