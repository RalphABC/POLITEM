"""Limitador de intentos de inicio de sesion (en memoria, por proceso)."""
import time
from collections import defaultdict

from politem.config import get_settings

_intentos: dict[str, list[float]] = defaultdict(list)


def _limpiar(clave: str, ventana: float) -> list[float]:
    ahora = time.time()
    _intentos[clave] = [t for t in _intentos[clave] if ahora - t < ventana]
    return _intentos[clave]


def bloqueado(clave: str) -> bool:
    cfg = get_settings()
    return len(_limpiar(clave, cfg.login_bloqueo_min * 60)) >= cfg.login_max_intentos


def registrar_fallo(clave: str) -> None:
    _intentos[clave].append(time.time())


def limpiar(clave: str) -> None:
    _intentos.pop(clave, None)


def reiniciar_todo() -> None:
    _intentos.clear()
