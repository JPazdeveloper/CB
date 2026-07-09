"""
Módulo de criptografía y encriptación de datos.
Gestiona la clave maestra, derivación de claves y encriptación/desencriptación
de los archivos de cartera usando Fernet (AES-128-CBC + HMAC).
"""
import base64
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from config.settings import logger


# ==========================================
# 🔐 CLAVE MAESTRA (SISTEMA NUEVO)
# ==========================================

def generar_clave_maestra() -> bytes:
    """
    Genera una nueva clave maestra aleatoria.
    Esta es la clave que realmente cifra los datos de la cartera.
    """
    return Fernet.generate_key()


def derivar_clave_proteccion(username: str, password: str, salt: str) -> bytes:
    """
    Deriva una clave para proteger (cifrar/descifrar) la clave maestra.
    Usa PBKDF2 con SHA-256 y 100.000 iteraciones.
    """
    material = f"{username}:{password}".encode()
    salt_bytes = salt.encode() if isinstance(salt, str) else salt
    
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt_bytes,
        iterations=100000,
    )
    return base64.urlsafe_b64encode(kdf.derive(material))


def encriptar_clave_maestra(clave_maestra: bytes, clave_proteccion: bytes) -> str:
    """Cifra la clave maestra con la clave de protección. Devuelve string."""
    fernet = Fernet(clave_proteccion)
    return fernet.encrypt(clave_maestra).decode('utf-8')


def desencriptar_clave_maestra(clave_maestra_cifrada: str, clave_proteccion: bytes) -> bytes:
    """Descifra la clave maestra con la clave de protección. Devuelve bytes."""
    fernet = Fernet(clave_proteccion)
    return fernet.decrypt(clave_maestra_cifrada.encode('utf-8'))


# ==========================================
# 🔑 MÉTODO ANTIGUO (PARA MIGRACIÓN)
# ==========================================

def derivar_clave_usuario(username: str, password: str) -> bytes:
    """
    ⚠️ MÉTODO ANTIGUO - Mantener solo para migrar datos antiguos.
    NO usar para nuevos cifrados.
    """
    material = f"{username}:{password}".encode()
    salt = f"cartera_bursatil_{username}".encode()
    
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=100000,
    )
    return base64.urlsafe_b64encode(kdf.derive(material))


# ==========================================
# 📦 ENCRIPTACIÓN DE DATOS
# ==========================================

def encriptar_datos(datos: dict, clave: bytes) -> bytes:
    """
    Encripta los datos usando una clave Fernet (puede ser clave maestra o derivada).
    """
    try:
        import json
        fernet = Fernet(clave)
        datos_json = json.dumps(datos, indent=2, ensure_ascii=False).encode('utf-8')
        return fernet.encrypt(datos_json)
    except Exception as e:
        logger.error(f"Error encriptando datos: {e}")
        raise


def desencriptar_datos(datos_encriptados: bytes, clave: bytes) -> dict:
    """
    Desencripta los datos usando una clave Fernet (puede ser clave maestra o derivada).
    """
    try:
        import json
        fernet = Fernet(clave)
        datos_json = fernet.decrypt(datos_encriptados)
        return json.loads(datos_json.decode('utf-8'))
    except Exception as e:
        logger.error(f"Error desencriptando datos: {e}")
        raise


def archivo_esta_encriptado(ruta_archivo: str) -> bool:
    """
    Detecta si un archivo está encriptado intentando leerlo como JSON.
    Si falla, asumimos que está encriptado.
    """
    import json
    try:
        with open(ruta_archivo, 'r', encoding='utf-8') as f:
            json.load(f)
        return False
    except (json.JSONDecodeError, UnicodeDecodeError):
        return True
    except FileNotFoundError:
        return False