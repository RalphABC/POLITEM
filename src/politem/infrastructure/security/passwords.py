"""Contrasenas con Argon2id (RFC 9106) y politica de longitud (NIST SP 800-63B-4)."""
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from politem.config import get_settings

_ph = PasswordHasher()  # argon2id, perfil por defecto de argon2-cffi (RFC 9106 reducido)
_COMUNES = {
    "passwordpassword", "123456789012345", "contrasenacontrasena", "qwertyuiopasdfgh",
    "politem2026politem", "espoch2026espoch",
}


def validar_politica(clave: str) -> list[str]:
    """Devuelve la lista de problemas (vacia si cumple). Sin reglas de composicion (NIST)."""
    cfg = get_settings()
    errores = []
    if len(clave) < cfg.password_min_len:
        errores.append(f"Debe tener al menos {cfg.password_min_len} caracteres (puede ser una frase).")
    if len(clave) > 128:
        errores.append("Debe tener como maximo 128 caracteres.")
    if clave.lower().replace(" ", "") in _COMUNES:
        errores.append("Es una contrasena demasiado comun.")
    return errores


def hashear(clave: str) -> str:
    return _ph.hash(clave)


def verificar(hash_: str | None, clave: str) -> bool:
    if not hash_:
        # Gasta tiempo comparable para no revelar si la cuenta existe.
        try:
            _ph.verify(_DUMMY, clave)
        except Exception:
            pass
        return False
    try:
        return _ph.verify(hash_, clave)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def necesita_rehash(hash_: str) -> bool:
    return _ph.check_needs_rehash(hash_)


_DUMMY = _ph.hash("politem-dummy-no-usar")
