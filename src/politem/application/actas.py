"""Actas de constatación física por dependencia: armado, emisión, envío al custodio y anulación.

Solo varían la dependencia, el responsable, los firmantes, la fecha, el número y las cifras; el texto es fijo
(domain/acta.py). Las cifras salen de la matriz de eSByE importada: Valor Contable y Depreciación acumulada
reportada por eSByE (valor contable − valor en libros); si la fila no trae valor en libros se calcula.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from politem.application import auditar
from politem.config import get_settings
from politem.domain import acta as dom
from politem.domain.calculo import _q, depreciacion_acumulada
from politem.infrastructure.db.models import Acta, Bien, Custodio, Personal, ahora

SEMILLA_PERSONAL = [
    ("analista", "Ing.", "Andrea Adriance", "analista de bienes y bodegas 1"),
    ("analista", "Ing.", "Edith Velázquez", "analista de bienes y bodegas 1"),
    ("analista", "Ing.", "María Augusta Guevara", "analista de bienes y bodegas 1"),
    ("coordinador", "Lcda.", "Mónica Fernández", "coordinadora de bienes y bodegas"),
]


class ErrorActa(ValueError):
    pass


@dataclass
class Borrador:
    """Acta armada (aún sin guardar): estructura completa + advertencias para el analista."""
    estructura: dict
    advertencias: list[str] = field(default_factory=list)


def asegurar_personal(s: Session) -> int:
    if s.scalar(select(func.count()).select_from(Personal)):
        return 0
    for rol, tit, nom, cargo in SEMILLA_PERSONAL:
        s.add(Personal(rol=rol, titulo=tit, nombre=nom, cargo=cargo))
    s.flush()
    return len(SEMILLA_PERSONAL)


def personal(s: Session, rol: str) -> list[Personal]:
    return list(s.scalars(select(Personal).where(Personal.rol == rol, Personal.activo.is_(True)).order_by(Personal.nombre)))


def agregar_personal(s: Session, actor: auditar.Actor, rol: str, titulo: str, nombre: str, cargo: str) -> Personal:
    if rol not in ("analista", "coordinador"):
        raise ErrorActa("Rol de firmante no válido.")
    nombre, cargo = nombre.strip()[:160], cargo.strip()[:120]
    if not nombre or not cargo:
        raise ErrorActa("Indique nombre y cargo.")
    p = Personal(rol=rol, titulo=titulo.strip()[:20], nombre=nombre, cargo=cargo)
    s.add(p)
    s.flush()
    auditar.registrar(s, actor, "personal_acta_agregado", f"personal/{p.id}", {"rol": rol})
    return p


def dependencias(s: Session) -> list[dict]:
    """Dependencias (Nombre Bodega) de la matriz con ítems y cifras, para elegir cuál constatar."""
    filas = s.execute(select(Bien.ubicacion, func.count(), func.count(func.distinct(Bien.custodio_id)))
                      .where(Bien.ubicacion != "").group_by(Bien.ubicacion).order_by(Bien.ubicacion)).all()
    return [{"ubicacion": u, "items": n, "custodios": c} for u, n, c in filas]


def custodios_de(s: Session, ubicacion: str) -> list[dict]:
    filas = s.execute(select(Custodio.id, Custodio.nombre, Custodio.identificacion, func.count())
                      .join(Bien, Bien.custodio_id == Custodio.id).where(Bien.ubicacion == ubicacion)
                      .group_by(Custodio.id, Custodio.nombre, Custodio.identificacion)
                      .order_by(func.count().desc(), Custodio.nombre)).all()
    return [{"id": i, "nombre": n, "identificacion": ident, "bienes": c} for i, n, ident, c in filas]


def dep_bien(b: Bien, fecha: date) -> Decimal:
    """Depreciación acumulada tal como la reporta eSByE; si falta el valor en libros, se calcula."""
    if b.valor_libros_esbye is not None:
        return _q(Decimal(b.valor_adquisicion) - Decimal(b.valor_libros_esbye))
    if b.fecha_adquisicion:
        return depreciacion_acumulada(Decimal(b.valor_adquisicion), b.vida_util_anios, b.fecha_adquisicion, fecha)
    return Decimal("0.00")


def totales(bienes: list[Bien], fecha: date) -> tuple[int, Decimal, Decimal]:
    v = sum((Decimal(b.valor_adquisicion) for b in bienes), Decimal("0.00"))
    d = sum((dep_bien(b, fecha) for b in bienes), Decimal("0.00"))
    return len(bienes), _q(v), _q(d)


def siguiente_secuencia(s: Session, anio: int) -> int:
    m = s.scalar(select(func.max(Acta.secuencia)).where(Acta.anio == anio))
    return (m + 1) if m else get_settings().acta_secuencia_inicial


def _persona(s: Session, rol: str, pid: int | None) -> Personal:
    if not pid:
        raise ErrorActa(f"Seleccione {'al analista' if rol == 'analista' else 'a la coordinación'}.")
    p = s.get(Personal, pid)
    if p is None or p.rol != rol or not p.activo:
        raise ErrorActa("La persona seleccionada no existe o está inactiva.")
    return p


def armar(s: Session, *, ubicacion: str, fecha: date, analista_id: int | None, coordinador_id: int | None,
          custodio_id: int | None = None, responsable_id: int | None = None, responsable_titulo: str = "",
          secuencia: int | None = None) -> Borrador:
    """Estructura completa del acta. `custodio_id` limita el acta a los bienes de ese custodio;
    `responsable_id` es quien firma como responsable (por defecto, el del filtro o quien más bienes tiene)."""
    cfg = get_settings()
    ubicacion = (ubicacion or "").strip()
    if not ubicacion:
        raise ErrorActa("Seleccione la dependencia (ubicación) donde se realiza la constatación.")
    anal, coord = _persona(s, "analista", analista_id), _persona(s, "coordinador", coordinador_id)
    q = select(Bien).where(Bien.ubicacion == ubicacion)
    if custodio_id:
        q = q.where(Bien.custodio_id == custodio_id)
    bienes = list(s.scalars(q.order_by(Bien.codigo)))
    if not bienes:
        raise ErrorActa("La matriz no tiene bienes para esa dependencia (y custodio).")
    custs = custodios_de(s, ubicacion)
    resp_id = responsable_id or custodio_id or custs[0]["id"]
    resp = next((c for c in custs if c["id"] == resp_id), None)
    if resp is None:
        raise ErrorActa("El responsable debe figurar como custodio de bienes en esa dependencia según la matriz.")
    adv: list[str] = []
    if not custodio_id and len(custs) > 1:
        adv.append(f"La dependencia tiene {len(custs)} custodios; el acta incluye los bienes de todos. "
                   "Si el acta es por custodio, seleccione uno.")
    malos = [b for b in bienes if b.estado == "Malo"]
    if malos:
        adv.append(f"La matriz registra {len(malos)} bien(es) en estado Malo en esta dependencia; "
                   "confirme si corresponde registrar novedades.")
    fechas = [b.fecha_corte for b in bienes if b.fecha_corte]
    if fechas and (fecha - max(fechas)).days > 35:
        adv.append(f"La matriz usada tiene fecha de corte {max(fechas)} ({(fecha - max(fechas)).days} días antes del acta); "
                   "se recomienda cargar el corte del mes.")
    items, valor, dep = totales(bienes, fecha)
    resp_full = dom.nombre_completo(responsable_titulo.strip()[:20], resp["nombre"])
    anal_full = dom.nombre_completo(anal.titulo, anal.nombre)
    seq = secuencia or siguiente_secuencia(s, fecha.year)
    est = {
        "numero": f"{seq}-{fecha.year}", "secuencia": seq, "anio": fecha.year, "fecha": fecha.isoformat(),
        "ubicacion": ubicacion, "titulo": dom.TITULO, "ciudad": cfg.ciudad,
        "apertura": dom.apertura(cfg.ciudad, fecha, resp_full, ubicacion, anal_full, anal.cargo),
        "tabla": [[dom.ETIQUETAS_TABLA[0], str(items)], [dom.ETIQUETAS_TABLA[1], dom.dinero(valor)],
                  [dom.ETIQUETAS_TABLA[2], dom.dinero(dep)]],
        "items": items, "valor_total": str(valor), "dep_acum": str(dep), "adjunto": dom.ADJUNTO, "cierre": dom.CIERRE,
        "firmas": {"custodio": {"nombre": resp_full, "cargo": dom.CARGO_CUSTODIO},
                   "analista": {"nombre": anal_full, "cargo": anal.cargo.upper()},
                   "coordinador": {"nombre": dom.nombre_completo(coord.titulo, coord.nombre), "cargo": coord.cargo.upper()}},
        "responsable_id": resp["id"], "filtro_custodio_id": custodio_id,
        "fecha_corte_matriz": max(fechas).isoformat() if fechas else "",
        "por_estado": dict(Counter(b.estado for b in bienes)), "codigos": [b.codigo for b in bienes],
    }
    return Borrador(est, adv)


def emitir(s: Session, actor: auditar.Actor, **params) -> Acta:
    b = armar(s, **params)
    e = b.estructura
    if s.scalar(select(Acta).where(Acta.numero == e["numero"])):
        raise ErrorActa(f"Ya existe el acta N.° {e['numero']}. Cambie la secuencia o deje que el sistema asigne la siguiente.")
    est = dict(e, advertencias=b.advertencias)
    a = Acta(numero=e["numero"], anio=e["anio"], secuencia=e["secuencia"], fecha=date.fromisoformat(e["fecha"]),
             ubicacion=e["ubicacion"], custodio_id=e["responsable_id"], items=e["items"],
             valor_total=Decimal(e["valor_total"]), dep_acum=Decimal(e["dep_acum"]), codigos=e["codigos"],
             estructura=est, creado_por_id=actor.id or 0)
    s.add(a)
    s.flush()
    auditar.registrar(s, actor, "acta_emitida", f"acta/{a.numero}", {"ubicacion": a.ubicacion, "items": a.items})
    return a


def enviar(s: Session, actor: auditar.Actor, acta_id: int) -> Acta:
    a = s.get(Acta, acta_id)
    if a is None:
        raise ErrorActa("El acta no existe.")
    if a.estado == "anulada":
        raise ErrorActa("El acta está anulada.")
    a.estado, a.enviada_en, a.enviada_por_id = "enviada", ahora(), actor.id
    auditar.registrar(s, actor, "acta_enviada", f"acta/{a.numero}", {"custodio_id": a.custodio_id})
    return a


def anular(s: Session, actor: auditar.Actor, acta_id: int) -> Acta:
    a = s.get(Acta, acta_id)
    if a is None:
        raise ErrorActa("El acta no existe.")
    a.estado = "anulada"
    auditar.registrar(s, actor, "acta_anulada", f"acta/{a.numero}")
    return a


def bienes_del_acta(s: Session, a: Acta) -> list[Bien]:
    if not a.codigos:
        return []
    return list(s.scalars(select(Bien).where(Bien.codigo.in_(a.codigos)).order_by(Bien.codigo)))
