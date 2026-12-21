"""Token CSRF por sesion (se envia en formularios o en la cabecera X-CSRF-Token)."""
import hmac
import secrets

CLAVE = "csrf"


def token(sesion: dict) -> str:
    if CLAVE not in sesion:
        sesion[CLAVE] = secrets.token_urlsafe(32)
    return sesion[CLAVE]


def valido(sesion: dict, recibido: str | None) -> bool:
    esperado = sesion.get(CLAVE)
    return bool(esperado and recibido and hmac.compare_digest(esperado, recibido))
