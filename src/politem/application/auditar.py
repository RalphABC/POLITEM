"""Bitacora de auditoria: solo insercion, con cadena de hashes (RF-13, RF-20, RNF-11, RNF-13)."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from politem.infrastructure.db.models import Auditoria, ahora


@dataclass
class Actor:
    id: int | None
    identificacion: str
    rol: str
    ip: str = ""


def _hash(prev: str, ts, actor_ident, accion, recurso, detalle) -> str:
    payload = json.dumps(
        [prev, ts.isoformat(), actor_ident, accion, recurso, detalle],
        sort_keys=True, ensure_ascii=False, default=str,
    )
    return hashlib.sha256(payload.encode()).hexdigest()


def registrar(
    s: Session, actor: Actor | None, accion: str, recurso: str = "", detalle: dict | None = None
) -> Auditoria:
    actor = actor or Actor(None, "anonimo", "", "")
    detalle = detalle or {}
    ultimo = s.scalar(select(Auditoria.hash).order_by(Auditoria.id.desc()).limit(1)) or ""
    ts = ahora()
    reg = Auditoria(
        ts=ts, usuario_id=actor.id, usuario=actor.identificacion, rol=actor.rol, ip=actor.ip,
        accion=accion, recurso=recurso, detalle=detalle, hash_prev=ultimo,
        hash=_hash(ultimo, ts, actor.identificacion, accion, recurso, detalle),
    )
    s.add(reg)
    s.flush()
    return reg


def verificar_cadena(s: Session) -> dict:
    """Recalcula la cadena; devuelve {ok, total, primer_error_id}."""
    prev, total = "", 0
    for r in s.scalars(select(Auditoria).order_by(Auditoria.id)):
        total += 1
        esperado = _hash(prev, r.ts, r.usuario, r.accion, r.recurso, r.detalle)
        if r.hash_prev != prev or r.hash != esperado:
            return {"ok": False, "total": total, "primer_error_id": r.id}
        prev = r.hash
    return {"ok": True, "total": total, "primer_error_id": None}
