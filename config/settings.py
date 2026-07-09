"""
Configuración global de la aplicación y sistema de logging.
"""
import logging

# ==========================================
# 📝 CONFIGURACIÓN DE LOGGING
# ==========================================
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("app.log", encoding="utf-8"),
        logging.StreamHandler()
    ]
)

# Creamos el logger global que usará toda la aplicación
logger = logging.getLogger("cartera_bursatil")