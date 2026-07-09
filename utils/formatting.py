"""
Funciones de formateo para mostrar valores monetarios y porcentajes.
Módulo puro sin dependencias de Streamlit.
"""
from config.constants import DIVISAS_INFO, DIVISA_BASE_DEFAULT


def formatear_dinero_puro(valor: float, divisa: str = None) -> str:
    """
    Formatea un valor monetario con el símbolo de la divisa correspondiente.
    
    Args:
        valor: Cantidad numérica a formatear
        divisa: Código de divisa (EUR, USD, GBP, etc.). Si es None, usa EUR por defecto.
    
    Returns:
        String formateado, ej: "€1.234,56" o "$1,234.56"
    """
    if valor is None:
        valor = 0.0
    
    if divisa is None:
        divisa = DIVISA_BASE_DEFAULT
    
    # Obtener símbolo de la divisa
    simbolo = DIVISAS_INFO.get(divisa, {"simbolo": "$"})["simbolo"]
    
    # Formateo especial para yenes (sin decimales)
    if divisa == "JPY":
        return f"{simbolo}{valor:,.0f}"
    
    # Formateo estándar con 2 decimales
    return f"{simbolo}{valor:,.2f}"


def formatear_porcentaje(valor: float, decimales: int = 2, con_signo: bool = False) -> str:
    """
    Formatea un valor como porcentaje.
    
    Args:
        valor: Valor numérico (ej: 12.5 para 12.5%)
        decimales: Número de decimales a mostrar
        con_signo: Si True, muestra + para valores positivos
    
    Returns:
        String formateado, ej: "+12.50%" o "12.50%"
    """
    if valor is None:
        valor = 0.0
    
    if con_signo:
        return f"{valor:+.{decimales}f}%"
    return f"{valor:.{decimales}f}%"


def formatear_numero(valor: float, decimales: int = 2) -> str:
    """
    Formatea un número con separadores de miles.
    
    Args:
        valor: Número a formatear
        decimales: Número de decimales
    
    Returns:
        String formateado, ej: "1.234,56"
    """
    if valor is None:
        valor = 0.0
    return f"{valor:,.{decimales}f}"
def formatear_fecha(fecha) -> str:
    """Formatea cualquier tipo de fecha a DD/MM/YYYY para mostrar en la UI."""
    from datetime import date, datetime
    import pandas as pd
    
    if fecha is None or fecha == "" or fecha == "-":
        return "-"
    
    # Si ya es date o datetime
    if isinstance(fecha, (date, datetime)):
        return fecha.strftime("%d/%m/%Y")
    
    # Si es Timestamp de pandas
    if isinstance(fecha, pd.Timestamp):
        return fecha.strftime("%d/%m/%Y")
    
    # Si es string
    if isinstance(fecha, str):
        fecha_limpia = fecha.strip()
        if not fecha_limpia:
            return "-"
        
        # Intentar parsear ISO (YYYY-MM-DD o YYYY-MM-DD HH:MM:SS)
        for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%d/%m/%Y"):
            try:
                dt = datetime.strptime(fecha_limpia.split(".")[0].split("+")[0], fmt)
                return dt.strftime("%d/%m/%Y")
            except ValueError:
                continue
        
        # Fallback con pandas
        try:
            dt = pd.to_datetime(fecha_limpia)
            return dt.strftime("%d/%m/%Y")
        except Exception:
            return fecha_limpia
    
    return str(fecha)