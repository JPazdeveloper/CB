"""
Módulo de persistencia de datos.
Gestiona la carga, guardado y backup de los archivos de cartera.
Usa clave maestra para encriptación, con fallback automático para migración.
"""
import os
import json
import shutil
import tempfile
from datetime import datetime

import streamlit as st

from config.settings import logger
from config.constants import DIVISA_BASE_DEFAULT, DIVISAS_INFO
from core.crypto import (
    encriptar_datos, desencriptar_datos, archivo_esta_encriptado,
    derivar_clave_usuario
)


def obtener_archivo_cartera(username: str) -> str:
    """Devuelve el nombre del archivo de cartera para un usuario."""
    return f"cartera_{username}.json"


def obtener_archivo_usuario(usuario: str = None) -> str:
    """Devuelve el archivo de cartera del usuario actual o del especificado."""
    if usuario is None:
        usuario = st.session_state.get("usuario_actual", "default")
    return f"cartera_{usuario}.json"


def obtener_dir_backup_usuario(usuario: str = None) -> str:
    """Devuelve el directorio de backups del usuario actual o del especificado."""
    if usuario is None:
        usuario = st.session_state.get("usuario_actual", "default")
    backup_dir = os.path.join("backups", usuario)
    os.makedirs(backup_dir, exist_ok=True)
    return backup_dir


def _crear_backup():
    """Crea un backup del archivo de cartera actual."""
    archivo_usuario = obtener_archivo_usuario()
    if not os.path.exists(archivo_usuario):
        return
    
    try:
        fecha = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_dir = obtener_dir_backup_usuario()
        backup_path = os.path.join(backup_dir, f"cartera_backup_{fecha}.json")
        shutil.copy2(archivo_usuario, backup_path)
        
        # Mantener solo los últimos 10 backups
        backups = sorted(
            [f for f in os.listdir(backup_dir) if f.startswith("cartera_backup_")],
            reverse=True
        )
        for viejo in backups[10:]:
            try:
                os.remove(os.path.join(backup_dir, viejo))
            except Exception:
                pass
    except Exception as e:
        logger.error(f"Error creando backup: {e}")


def _validar_estructura(datos: dict) -> dict:
    """Valida y repara la estructura de los datos de cartera."""
    if not isinstance(datos, dict):
        return {
            "cartera": [], "efectivo": 0.0, "operaciones": [],
            "divisa_base": DIVISA_BASE_DEFAULT,
            "perdidas_anteriores": {}, "dividendos_detalle": {}
        }
    
    if "cartera" not in datos or not isinstance(datos["cartera"], list):
        datos["cartera"] = []
    if "efectivo" not in datos:
        datos["efectivo"] = 0.0
    if "operaciones" not in datos or not isinstance(datos["operaciones"], list):
        datos["operaciones"] = []
    if "divisa_base" not in datos or datos["divisa_base"] not in DIVISAS_INFO:
        datos["divisa_base"] = DIVISA_BASE_DEFAULT
    if "perdidas_anteriores" not in datos:
        datos["perdidas_anteriores"] = {}
    if "dividendos_detalle" not in datos:
        datos["dividendos_detalle"] = {}
    
    # Migrar y normalizar posiciones
    for pos in datos["cartera"]:
        if not isinstance(pos, dict):
            continue
        if "movimientos" not in pos:
            if "compras" in pos and pos["compras"]:
                pos["movimientos"] = [
                    {"tipo": "COMPRA", "acciones": c.get("acciones", 0), "precio": c.get("precio", 0),
                     "comision": c.get("comision", 0), "retencion": 0.0, "fecha": c.get("fecha", "")}
                    for c in pos["compras"]
                ]
            else:
                pos["movimientos"] = []
        
        if "estado" not in pos:
            pos["estado"] = "abierta" if pos.get("acciones", 0) > 0 else "cerrada"
        if "tipo_activo" not in pos:
            pos["tipo_activo"] = "accion"
        if "pais_fiscal" not in pos:
            divisa = pos.get("divisa", "USD")
            pos["pais_fiscal"] = "España" if divisa == "EUR" else ("EE.UU." if divisa == "USD" else ("Reino Unido" if divisa == "GBP" else "Desconocido"))
        
        for mov in pos.get("movimientos", []):
            if "retencion" not in mov:
                mov["retencion"] = 0.0
        if "dividendos_cobrados" not in pos:
            pos["dividendos_cobrados"] = []
        if "splits_aplicados" not in pos:
            pos["splits_aplicados"] = []
            
    return datos


def cargar_datos() -> dict:
    """
    Carga los datos de la cartera del usuario actual.
    Usa clave maestra si está disponible, con fallback automático para migración.
    """
    archivo_usuario = obtener_archivo_usuario()
    
    if os.path.exists(archivo_usuario):
        try:
            if archivo_esta_encriptado(archivo_usuario):
                username = st.session_state.get("usuario_actual", "default")
                password = st.session_state.get("password_usuario", "")
                
                with open(archivo_usuario, 'rb') as f:
                    datos_encriptados = f.read()
                
                # Intentar primero con clave maestra (sistema nuevo)
                clave_maestra = st.session_state.get("clave_maestra_usuario")
                
                if clave_maestra:
                    try:
                        # Sistema nuevo: intentar con clave maestra
                        datos = desencriptar_datos(datos_encriptados, clave_maestra)
                        logger.info(f"✅ Datos desencriptados con clave maestra para {username}")
                        return _validar_estructura(datos)
                    except Exception as e:
                        # Fallback: los datos están encriptados con método antiguo
                        logger.warning(f"⚠️ No se pudo desencriptar con clave maestra. Intentando método antiguo para {username}...")
                        
                        # Intentar con método antiguo (derivada de contraseña)
                        try:
                            clave_antigua = derivar_clave_usuario(username, password)
                            datos = desencriptar_datos(datos_encriptados, clave_antigua)
                            logger.info(f"✅ Datos migrados exitosamente para {username}. Se re-encriptarán con clave maestra al guardar.")
                            
                            # Guardar inmediatamente con la clave maestra para completar la migración
                            from core.storage import guardar_datos
                            datos_validados = _validar_estructura(datos)
                            # Guardar de forma silenciosa (sin crear backup redundante)
                            _guardar_con_clave_maestra(datos_validados, clave_maestra, archivo_usuario)
                            logger.info(f"✅ Migración completada: {archivo_usuario} ahora usa clave maestra")
                            return datos_validados
                        except Exception as e2:
                            logger.error(f"❌ Fallo también con método antiguo: {e2}")
                            raise
                else:
                    # Sistema antiguo: migración automática sin clave maestra en sesión
                    logger.warning(f"⚠️ {username} no tiene clave maestra en sesión. Intentando método antiguo...")
                    clave_antigua = derivar_clave_usuario(username, password)
                    datos = desencriptar_datos(datos_encriptados, clave_antigua)
                    return _validar_estructura(datos)
            else:
                # Archivo no encriptado (JSON plano)
                with open(archivo_usuario, 'r', encoding='utf-8') as f:
                    datos = json.load(f)
                return _validar_estructura(datos)
        except Exception as e:
            logger.error(f"Error al cargar datos de {archivo_usuario}: {e}")
            
    return {"cartera": [], "efectivo": 0.0, "operaciones": [], "divisa_base": DIVISA_BASE_DEFAULT}


def _guardar_con_clave_maestra(datos: dict, clave_maestra: bytes, archivo_usuario: str):
    """Función auxiliar para guardar datos con clave maestra durante la migración."""
    try:
        datos_encriptados = encriptar_datos(datos, clave_maestra)
        fd, tmp_path = tempfile.mkstemp(dir=".", suffix=".json", prefix=".cartera_tmp_")
        try:
            with os.fdopen(fd, 'wb') as f:
                f.write(datos_encriptados)
            os.replace(tmp_path, archivo_usuario)
        except Exception as e:
            try:
                os.remove(tmp_path)
            except:
                pass
            raise e
    except Exception as e:
        logger.error(f"Error guardando datos migrados: {e}")


def guardar_datos(datos: dict):
    """
    Guarda los datos encriptados en el archivo del usuario actual.
    Usa clave maestra si está disponible, con fallback a método antiguo.
    """
    archivo_usuario = obtener_archivo_usuario()
    
    try:
        _crear_backup()
        
        username = st.session_state.get("usuario_actual", "default")
        password = st.session_state.get("password_usuario", "")
        
        # Intentar usar clave maestra (sistema nuevo)
        clave_maestra = st.session_state.get("clave_maestra_usuario")
        
        if clave_maestra:
            # Sistema nuevo: encriptar con clave maestra
            datos_encriptados = encriptar_datos(datos, clave_maestra)
        else:
            # Sistema antiguo: fallback para migración
            logger.warning(f"⚠️ {username} no tiene clave maestra. Usando método antiguo (solo para migración).")
            clave_antigua = derivar_clave_usuario(username, password)
            datos_encriptados = encriptar_datos(datos, clave_antigua)
        
        # Guardado atómico para evitar corrupción
        fd, tmp_path = tempfile.mkstemp(dir=".", suffix=".json", prefix=".cartera_tmp_")
        try:
            with os.fdopen(fd, 'wb') as f:
                f.write(datos_encriptados)
            os.replace(tmp_path, archivo_usuario)
        except Exception as e:
            try: 
                os.remove(tmp_path)
            except: 
                pass
            raise e
    except Exception as e:
        logger.error(f"Error al guardar datos en {archivo_usuario}: {e}")


def registrar_operacion(datos: dict, tipo: str, ticker: str, acciones: float, precio: float, concepto: str = ""):
    """Registra una operación en el historial."""
    if "operaciones" not in datos:
        datos["operaciones"] = []
    
    datos["operaciones"].append({
        "timestamp": datetime.now().isoformat(),
        "tipo": tipo, "ticker": ticker, "acciones": acciones,
        "precio": precio, "total": acciones * precio, "concepto": concepto
    })