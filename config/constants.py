"""
Constantes globales de la aplicación.
Incluye divisas, índices de comparación, mapeos de exchange/sufijos,
retenciones fiscales por país y tramos del IRPF español.
"""

# ==========================================
# 🌍 DIVISAS
# ==========================================
DIVISA_BASE_DEFAULT = "EUR"

DIVISAS_INFO = {
    "EUR": {"nombre": "Euro", "simbolo": "€"},
    "USD": {"nombre": "Dólar USA", "simbolo": "$"},
    "GBP": {"nombre": "Libra Esterlina", "simbolo": "£"},
    "CHF": {"nombre": "Franco Suizo", "simbolo": "CHF"},
    "JPY": {"nombre": "Yen Japonés", "simbolo": "¥"},
    "CAD": {"nombre": "Dólar Canadiense", "simbolo": "C$"},
    "AUD": {"nombre": "Dólar Australiano", "simbolo": "A$"},
    "SEK": {"nombre": "Corona Sueca", "simbolo": "kr"},
    "NOK": {"nombre": "Corona Noruega", "simbolo": "kr"},
    "DKK": {"nombre": "Corona Danesa", "simbolo": "kr"},
    "HKD": {"nombre": "Dólar HK", "simbolo": "HK$"},
    "SGD": {"nombre": "Dólar Singapur", "simbolo": "S$"},
}

# ==========================================
# 📊 ÍNDICES DE COMPARACIÓN
# ==========================================
INDICES_COMPARACION = {
    "S&P 500": "^GSPC",
    "Nasdaq Composite": "^IXIC",
    "Dow Jones": "^DJI",
    "MSCI World (ETF)": "URTH",
    "Russell 2000": "^RUT"
}

# ==========================================
# 🔗 MAPEOS DE SUFIJOS Y EXCHANGES A DIVISAS
# ==========================================
SUFIJO_A_DIVISA = {
    ".L": "GBP", ".MC": "EUR", ".DE": "EUR", ".SW": "CHF", ".PA": "EUR",
    ".MI": "EUR", ".AS": "EUR", ".BR": "EUR", ".SG": "EUR", ".F": "EUR",
    ".TO": "CAD", ".AX": "AUD", ".HK": "HKD", ".SI": "SGD", ".SA": "USD",
    ".SS": "USD", ".SZ": "USD", ".T": "JPY", ".KS": "USD", ".KL": "USD",
    ".JK": "USD", ".TW": "USD", ".OL": "NOK", ".CO": "DKK", ".ST": "SEK",
    ".HE": "EUR",
}

EXCHANGE_A_DIVISA = {
    "NYQ": "USD", "NMS": "USD", "NAS": "USD", "NCM": "USD", "NGM": "USD",
    "NYSE": "USD", "NASDAQ": "USD", "AMEX": "USD",
    "LSE": "GBP", "IOB": "GBP",
    "MCE": "EUR", "MAD": "EUR",
    "GER": "EUR", "FRA": "EUR", "ETR": "EUR",
    "SWI": "CHF", "EBS": "CHF",
    "PAR": "EUR", "BRC": "EUR", "AMS": "EUR",
    "TLO": "EUR", "MIL": "EUR",
    "OSL": "NOK", "CPH": "DKK", "STO": "SEK", "HEL": "EUR",
    "TOR": "CAD", "CNQ": "USD", "TSX": "CAD",
    "ASX": "AUD",
    "HKG": "HKD", "HKGSE": "HKD",
    "SES": "SGD", "SGX": "SGD",
    "SAO": "USD", "SHH": "USD", "SHZ": "USD",
    "TSE": "JPY", "JPX": "JPY",
    "KSC": "USD", "KOE": "USD",
    "KLS": "USD", "JKT": "USD", "TAI": "USD",
}

# ==========================================
# 💰 RETENCIONES FISCALES POR PAÍS
# ==========================================
RETENCIONES_PAIS = {
    "EE.UU.": {"nombre": "Estados Unidos", "retencion_origen": 0.15, "retencion_espana": 0.19, "codigo_iso": "US"},
    "Reino Unido": {"nombre": "Reino Unido", "retencion_origen": 0.00, "retencion_espana": 0.19, "codigo_iso": "GB"},
    "Alemania": {"nombre": "Alemania", "retencion_origen": 0.15, "retencion_espana": 0.19, "codigo_iso": "DE"},
    "Francia": {"nombre": "Francia", "retencion_origen": 0.128, "retencion_espana": 0.19, "codigo_iso": "FR"},
    "España": {"nombre": "España", "retencion_origen": 0.19, "retencion_espana": 0.19, "codigo_iso": "ES"},
    "Países Bajos": {"nombre": "Países Bajos", "retencion_origen": 0.15, "retencion_espana": 0.19, "codigo_iso": "NL"},
    "Suiza": {"nombre": "Suiza", "retencion_origen": 0.15, "retencion_espana": 0.19, "codigo_iso": "CH"},
    "Italia": {"nombre": "Italia", "retencion_origen": 0.125, "retencion_espana": 0.19, "codigo_iso": "IT"},
    "Portugal": {"nombre": "Portugal", "retencion_origen": 0.10, "retencion_espana": 0.19, "codigo_iso": "PT"},
    "Bélgica": {"nombre": "Bélgica", "retencion_origen": 0.15, "retencion_espana": 0.19, "codigo_iso": "BE"},
    "Suecia": {"nombre": "Suecia", "retencion_origen": 0.15, "retencion_espana": 0.19, "codigo_iso": "SE"},
    "Canadá": {"nombre": "Canadá", "retencion_origen": 0.15, "retencion_espana": 0.19, "codigo_iso": "CA"},
    "Japón": {"nombre": "Japón", "retencion_origen": 0.10, "retencion_espana": 0.19, "codigo_iso": "JP"},
    "Australia": {"nombre": "Australia", "retencion_origen": 0.00, "retencion_espana": 0.19, "codigo_iso": "AU"},
    "Irlanda": {"nombre": "Irlanda", "retencion_origen": 0.00, "retencion_espana": 0.19, "codigo_iso": "IE"},
}

RETENCION_POR_DEFECTO = {"retencion_origen": 0.15, "retencion_espana": 0.19}

# ==========================================
# 🇪🇸 TRAMOS DEL AHORRO - IRPF ESPAÑA
# ==========================================
TRAMOS_AHORRO_ESPANA = [
    (0, 6000, 0.19),
    (6000, 50000, 0.21),
    (50000, 200000, 0.23),
    (200000, 300000, 0.27),
    (300000, float('inf'), 0.28)
]


def calcular_impuesto_ahorro_espana(base_imponible: float) -> float:
    """Calcula el impuesto según los tramos del ahorro en España."""
    impuesto = 0.0
    restante = base_imponible
    for limite_inf, limite_sup, tipo in TRAMOS_AHORRO_ESPANA:
        if restante <= 0:
            break
        tramo = min(restante, limite_sup - limite_inf)
        impuesto += tramo * tipo
        restante -= tramo
    return impuesto