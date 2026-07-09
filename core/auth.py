"""
Módulo de autenticación y gestión de usuarios.
Maneja creación, eliminación, login y cambio de roles/passwords.
Incluye gestión de clave maestra para encriptación de datos.
"""
import os
import json
import hashlib
import secrets
from datetime import date

from config.settings import logger
from core.crypto import (
    generar_clave_maestra,
    derivar_clave_proteccion,
    encriptar_clave_maestra,
    desencriptar_clave_maestra,
)

# ==========================================
# 🔐 CONSTANTES DE AUTENTICACIÓN
# ==========================================
ARCHIVO_USUARIOS = "usuarios.json"
PASSWORD_INICIAL = "0000"
BACKUP_DIR = "backups"

os.makedirs(BACKUP_DIR, exist_ok=True)


def generar_salt() -> str:
    return secrets.token_hex(16)


def hash_password(password: str, salt: str) -> str:
    return hashlib.sha256((salt + password).encode()).hexdigest()


def verificar_password(password: str, hash_guardado: str, salt: str) -> bool:
    return hash_password(password, salt) == hash_guardado


def cargar_usuarios() -> dict:
    """
    Carga el archivo de usuarios. Si no existe, crea uno con el usuario inicial 'juan'.
    Incluye generación automática de clave maestra.
    """
    if not os.path.exists(ARCHIVO_USUARIOS):
        salt_juan = generar_salt()
        
        # Generar clave maestra y cifrarla con la contraseña inicial
        clave_maestra = generar_clave_maestra()
        clave_proteccion = derivar_clave_proteccion("juan", PASSWORD_INICIAL, salt_juan)
        clave_maestra_cifrada = encriptar_clave_maestra(clave_maestra, clave_proteccion)
        
        usuarios_inicial = {
            "usuarios": {
                "juan": {
                    "password_hash": hash_password(PASSWORD_INICIAL, salt_juan),
                    "salt": salt_juan,
                    "es_admin": True,
                    "nombre_completo": "Juan",
                    "fecha_creacion": str(date.today()),
                    "primer_login": True,
                    "clave_maestra_cifrada": clave_maestra_cifrada,
                }
            }
        }
        with open(ARCHIVO_USUARIOS, "w", encoding="utf-8") as f:
            json.dump(usuarios_inicial, f, indent=2, ensure_ascii=False)
        logger.info("✅ Archivo de usuarios creado con admin inicial: Juan (con clave maestra)")
        return usuarios_inicial
    
    try:
        with open(ARCHIVO_USUARIOS, "r", encoding="utf-8") as f:
            datos = json.load(f)
        if "usuarios" not in datos:
            datos["usuarios"] = {}
        return datos
    except Exception as e:
        logger.error(f"Error cargando usuarios: {e}")
        return {"usuarios": {}}


def guardar_usuarios(datos_usuarios: dict):
    try:
        with open(ARCHIVO_USUARIOS, "w", encoding="utf-8") as f:
            json.dump(datos_usuarios, f, indent=2, ensure_ascii=False)
    except Exception as e:
        logger.error(f"Error guardando usuarios: {e}")


def obtener_clave_maestra(username: str, password: str, datos_usuarios: dict = None) -> bytes:
    """
    Obtiene la clave maestra del usuario descifrándola con su contraseña.
    
    Args:
        username: Nombre de usuario
        password: Contraseña del usuario
        datos_usuarios: Diccionario con los datos de usuarios (opcional, si no se pasa se carga)
    
    Returns:
        bytes: La clave maestra desencriptada
    
    Raises:
        ValueError: Si el usuario no existe, no tiene clave maestra o la contraseña es incorrecta
    """
    if datos_usuarios is None:
        datos_usuarios = cargar_usuarios()
    
    username_lower = username.lower().strip()
    
    if username_lower not in datos_usuarios.get("usuarios", {}):
        raise ValueError(f"Usuario {username_lower} no encontrado")
    
    usuario = datos_usuarios["usuarios"][username_lower]
    clave_maestra_cifrada = usuario.get("clave_maestra_cifrada")
    
    if not clave_maestra_cifrada:
        raise ValueError(f"Usuario {username_lower} no tiene clave maestra (cuenta antigua)")
    
    salt = usuario["salt"]
    clave_proteccion = derivar_clave_proteccion(username_lower, password, salt)
    
    try:
        return desencriptar_clave_maestra(clave_maestra_cifrada, clave_proteccion)
    except Exception as e:
        logger.error(f"Error descifrando clave maestra de {username_lower}: {e}")
        raise ValueError("Contraseña incorrecta o clave maestra corrupta")


def crear_usuario(username: str, password: str = None, nombre_completo: str = "", es_admin: bool = False) -> tuple:
    """
    Crea un nuevo usuario con clave maestra.
    Si no se proporciona password, genera una aleatoria segura.
    
    Devuelve: (exito: bool, password_usada: str)
    """
    datos = cargar_usuarios()
    username_lower = username.lower().strip()
    if username_lower in datos["usuarios"]:
        return False, ""
    
    if not password:
        password = secrets.token_urlsafe(8)
    
    salt = generar_salt()
    
    # Generar clave maestra y cifrarla
    clave_maestra = generar_clave_maestra()
    clave_proteccion = derivar_clave_proteccion(username_lower, password, salt)
    clave_maestra_cifrada = encriptar_clave_maestra(clave_maestra, clave_proteccion)
    
    datos["usuarios"][username_lower] = {
        "password_hash": hash_password(password, salt),
        "salt": salt,
        "es_admin": es_admin,
        "nombre_completo": nombre_completo,
        "fecha_creacion": str(date.today()),
        "primer_login": True,
        "clave_maestra_cifrada": clave_maestra_cifrada,
    }
    guardar_usuarios(datos)
    logger.info(f"✅ Usuario {username_lower} creado con clave maestra")
    return True, password


def eliminar_usuario(username: str) -> bool:
    datos = cargar_usuarios()
    username_lower = username.lower().strip()
    if username_lower not in datos["usuarios"]:
        return False
    admins = [u for u, d in datos["usuarios"].items() if d.get("es_admin", False)]
    if datos["usuarios"][username_lower].get("es_admin", False) and len(admins) == 1:
        return False
    del datos["usuarios"][username_lower]
    guardar_usuarios(datos)
    return True


def cambiar_password(username: str, nueva_password: str, password_actual: str = None) -> bool:
    """
    Cambia la contraseña del usuario.
    
    IMPORTANTE: Necesita la contraseña actual para re-cifrar la clave maestra.
    Si no se proporciona password_actual, falla (salvo en migraciones).
    """
    datos = cargar_usuarios()
    username_lower = username.lower().strip()
    if username_lower not in datos["usuarios"]:
        return False
    
    usuario = datos["usuarios"][username_lower]
    
    if not password_actual:
        logger.error(f"No se puede cambiar contraseña de {username_lower} sin password_actual")
        return False
    
    # Obtener la clave maestra con la contraseña actual
    try:
        clave_maestra = obtener_clave_maestra(username_lower, password_actual, datos)
    except Exception as e:
        logger.error(f"Error obteniendo clave maestra para {username_lower}: {e}")
        return False
    
    # Generar nuevo salt y hash
    nuevo_salt = generar_salt()
    nuevo_hash = hash_password(nueva_password, nuevo_salt)
    
    # Re-cifrar la clave maestra con la nueva contraseña
    clave_proteccion_nueva = derivar_clave_proteccion(username_lower, nueva_password, nuevo_salt)
    nueva_clave_maestra_cifrada = encriptar_clave_maestra(clave_maestra, clave_proteccion_nueva)
    
    # Actualizar datos del usuario
    usuario["password_hash"] = nuevo_hash
    usuario["salt"] = nuevo_salt
    usuario["clave_maestra_cifrada"] = nueva_clave_maestra_cifrada
    usuario["primer_login"] = False
    
    guardar_usuarios(datos)
    logger.info(f"✅ Contraseña de {username_lower} cambiada (clave maestra re-cifrada)")
    return True


def verificar_login(username: str, password: str) -> dict:
    datos = cargar_usuarios()
    username_lower = username.lower().strip()
    if username_lower not in datos["usuarios"]:
        return {}
    usuario = datos["usuarios"][username_lower]
    if verificar_password(password, usuario["password_hash"], usuario["salt"]):
        return {
            "username": username_lower,
            "es_admin": usuario.get("es_admin", False),
            "nombre_completo": usuario.get("nombre_completo", username_lower),
            "primer_login": usuario.get("primer_login", False),
            "tiene_clave_maestra": "clave_maestra_cifrada" in usuario,
        }
    return {}


def obtener_todos_usuarios() -> dict:
    datos = cargar_usuarios()
    return {
        username: {
            "nombre_completo": d.get("nombre_completo", username),
            "es_admin": d.get("es_admin", False),
            "fecha_creacion": d.get("fecha_creacion", ""),
            "primer_login": d.get("primer_login", False),
        }
        for username, d in datos["usuarios"].items()
    }


def es_ultimo_admin(username: str) -> bool:
    datos = cargar_usuarios()
    username_lower = username.lower().strip()
    if not datos["usuarios"].get(username_lower, {}).get("es_admin", False):
        return False
    admins = [u for u, d in datos["usuarios"].items() if d.get("es_admin", False)]
    return len(admins) == 1


def cambiar_rol_admin(username: str, nuevo_rol: bool) -> bool:
    if nuevo_rol == False and es_ultimo_admin(username):
        return False
    datos = cargar_usuarios()
    username_lower = username.lower().strip()
    if username_lower not in datos["usuarios"]:
        return False
    datos["usuarios"][username_lower]["es_admin"] = nuevo_rol
    guardar_usuarios(datos)
    return True