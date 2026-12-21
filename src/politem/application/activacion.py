"""Activacion de cuentas de custodios: solo quienes constan en la exportacion y con codigo de un solo uso."""
from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from politem.application import auditar
from politem.infrastructure.db.models import Custodio, ahora
from politem.infrastructure.security import passwords


def _h(codigo: str) -> str:
    return hashlib.sha256(codigo.strip().upper().encode()).hexdigest()


def generar_codigo(s: Session, actor: auditar.Actor, custodio: Custodio, horas: int = 72) -> str:
    codigo = "-".join(secrets.token_hex(2).upper() for _ in range(3))
    custodio.activacion_hash = _h(codigo)
    custodio.activacion_expira = ahora() + timedelta(hours=horas)
    auditar.registrar(s, actor, "codigo_activacion_generado", f"custodio/{custodio.id}")
    return codigo


class ActivacionError(ValueError):
    pass


def activar(s: Session, ident: str, codigo: str, clave: str, ip: str = "") -> Custodio:
    actor = auditar.Actor(None, ident or "anonimo", "", ip)
    c = s.scalar(select(Custodio).where(Custodio.identificacion == ident.strip()))
    ok = bool(c and c.rol == "custodio" and c.activo and c.activacion_hash and c.activacion_expira
              and c.activacion_expira > ahora() and c.activacion_hash == _h(codigo))
    if not ok:
        auditar.registrar(s, actor, "activacion_fallida", f"custodio/{ident}")
        raise ActivacionError("Datos de activación inválidos o vencidos. Solicite un código a la Unidad de Bienes.")
    errs = passwords.validar_politica(clave)
    if errs:
        raise ActivacionError(" ".join(errs))
    c.password_hash = passwords.hashear(clave)
    c.activacion_hash = c.activacion_expira = None
    auditar.registrar(s, auditar.Actor(c.id, c.identificacion, c.rol, ip), "cuenta_activada", f"custodio/{c.id}")
    return c
