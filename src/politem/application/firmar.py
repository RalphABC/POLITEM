"""Modulo de firma: emision del PDF, Modo A (FirmaEC asistida) y Modo B (manuscrita en el celular)."""
from __future__ import annotations

import hashlib
import io
import secrets
from datetime import timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from politem.application import auditar
from politem.application.generar_informe import AccesoDenegado
from politem.config import get_settings
from politem.infrastructure.db.models import Custodio, Firma, Informe, ahora
from politem.infrastructure.reports import render
from politem.infrastructure.signing import pyhanko_validator

PIE_PDF = "Informe generado por POLITEM a partir de la exportación de eSByE."


class FirmaError(ValueError):
    pass


def _h(x: str) -> str:
    return hashlib.sha256(x.encode()).hexdigest()


def _dir(sub: str) -> Path:
    d = Path(get_settings().var_dir) / sub
    d.mkdir(parents=True, exist_ok=True)
    return d


def _autorizar(s: Session, actor: auditar.Actor, inf: Informe, accion: str) -> None:
    if actor.rol not in ("analista", "admin") and actor.id != inf.custodio_id:
        auditar.registrar(s, actor, "acceso_denegado", f"informe/{inf.id}/{accion}")
        raise AccesoDenegado("No tiene acceso a este informe")


def obtener_pdf(s: Session, actor: auditar.Actor, informe_id: int, regenerar: bool = False) -> bytes:
    """Emite (una sola vez) el PDF del informe y fija su SHA-256: es el documento que se firma."""
    inf = s.get(Informe, informe_id)
    if inf is None:
        raise FirmaError("Informe no encontrado")
    _autorizar(s, actor, inf, "pdf")
    if inf.pdf_ruta and Path(inf.pdf_ruta).exists() and not regenerar:
        return Path(inf.pdf_ruta).read_bytes()
    pdf = render.a_pdf(inf.contenido, borrador=inf.estado != "revisado", pie=PIE_PDF)
    ruta = _dir("informes") / f"informe_{inf.id}.pdf"
    ruta.write_bytes(pdf)
    inf.pdf_ruta, inf.pdf_sha256 = str(ruta), hashlib.sha256(pdf).hexdigest()
    auditar.registrar(s, actor, "pdf_emitido", f"informe/{inf.id}", {"sha256": inf.pdf_sha256})
    return pdf


# ---------------- Modo A: FirmaEC asistida ----------------
def validar_modo_a(s: Session, actor: auditar.Actor, informe_id: int, pdf_firmado: bytes) -> Firma:
    inf = s.get(Informe, informe_id)
    if inf is None:
        raise FirmaError("Informe no encontrado")
    _autorizar(s, actor, inf, "firma_a")
    if not pdf_firmado.startswith(b"%PDF") or len(pdf_firmado) > 15 * 1024 * 1024:
        raise FirmaError("El archivo debe ser un PDF de hasta 15 MB")
    emitido = obtener_pdf(s, actor, informe_id)
    firmante = s.get(Custodio, inf.custodio_id)
    res = pyhanko_validator.validar(pdf_firmado, emitido, firmante.identificacion if firmante else "")
    ruta = _dir("firmados") / f"informe_{inf.id}_firmado_{secrets.token_hex(4)}.pdf"
    ruta.write_bytes(pdf_firmado)
    f = Firma(informe_id=inf.id, modo="A", estado=res["veredicto"], pdf_sha256=inf.pdf_sha256 or "",
              firmante_id=inf.custodio_id, datos={**res, "subido_por": actor.identificacion, "ip": actor.ip},
              pdf_firmado_ruta=str(ruta), usado=True)
    s.add(f)
    s.flush()
    auditar.registrar(s, actor, "firma_modo_a", f"informe/{inf.id}", {"veredicto": res["veredicto"],
                                                                      "firma_id": f.id})
    return f


# ---------------- Modo B: manuscrita en el celular ----------------
def iniciar_modo_b(s: Session, actor: auditar.Actor, informe_id: int) -> tuple[Firma, str, str]:
    """Genera token de vida corta (un solo uso) y un codigo OTP de reautenticacion."""
    inf = s.get(Informe, informe_id)
    if inf is None:
        raise FirmaError("Informe no encontrado")
    _autorizar(s, actor, inf, "firma_b")
    obtener_pdf(s, actor, informe_id)
    token, otp = secrets.token_urlsafe(24), f"{secrets.randbelow(10**6):06d}"
    f = Firma(informe_id=inf.id, modo="B", estado="pendiente", pdf_sha256=inf.pdf_sha256 or "",
              firmante_id=inf.custodio_id, token_hash=_h(token), otp_hash=_h(otp),
              token_expira=ahora() + timedelta(minutes=get_settings().token_firma_min))
    s.add(f)
    s.flush()
    auditar.registrar(s, actor, "firma_b_solicitada", f"informe/{inf.id}", {"firma_id": f.id})
    return f, token, otp


def _por_token(s: Session, token: str) -> Firma | None:
    return s.scalar(select(Firma).where(Firma.token_hash == _h(token), Firma.modo == "B"))


def estado_token(s: Session, token: str) -> Firma | None:
    f = _por_token(s, token)
    if f and (f.usado or not f.token_expira or f.token_expira < ahora()):
        return None
    return f


def _png_valido(datos: bytes) -> None:
    from PIL import Image

    if not datos.startswith(b"\x89PNG\r\n\x1a\n") or len(datos) > 300_000:
        raise FirmaError("Imagen de firma no válida")
    img = Image.open(io.BytesIO(datos)).convert("L")
    if img.width < 150 or img.height < 60 or img.width > 2000 or img.height > 1200:
        raise FirmaError("Dimensiones de firma no válidas")
    oscuros = sum(img.histogram()[:200])
    if oscuros < 0.002 * img.width * img.height:
        raise FirmaError("La firma está vacía o es demasiado pequeña")


def registrar_trazo(s: Session, token: str, png: bytes, ip: str, user_agent: str,
                    otp: str = "", sesion: auditar.Actor | None = None) -> Firma:
    f = estado_token(s, token)
    actor = sesion or auditar.Actor(None, "firma-movil", "", ip)
    if f is None:
        auditar.registrar(s, actor, "firma_b_token_invalido", "firma", {"ip": ip})
        raise FirmaError("El enlace no es válido, ya fue usado o venció.")
    inf = s.get(Informe, f.informe_id)
    con_sesion = bool(sesion and (sesion.id == inf.custodio_id or sesion.rol in ("analista", "admin")))
    if not con_sesion and (not otp or _h(otp.strip()) != f.otp_hash):
        auditar.registrar(s, actor, "firma_b_otp_fallido", f"firma/{f.id}", {"ip": ip})
        raise FirmaError("Código de verificación incorrecto.")
    _png_valido(png)
    f.imagen, f.usado, f.estado = png, True, "en_revision"
    f.datos = {"ip": ip, "user_agent": user_agent[:300], "momento": ahora().isoformat(),
               "sha256_pdf": f.pdf_sha256, "sha256_trazo": hashlib.sha256(png).hexdigest(),
               "autenticacion": "sesion" if con_sesion else "otp"}
    auditar.registrar(s, actor, "firma_b_registrada", f"firma/{f.id}",
                      {"informe_id": f.informe_id, "sha256_trazo": f.datos["sha256_trazo"], "ip": ip})
    return f


def revisar(s: Session, actor: auditar.Actor, firma_id: int, aprobar: bool, nota: str = "") -> Firma:
    """Comparacion visual por un revisor humano (Tabla 6)."""
    if actor.rol not in ("analista", "admin"):
        auditar.registrar(s, actor, "acceso_denegado", f"firma/{firma_id}/revisar")
        raise AccesoDenegado("Solo el personal de la Unidad de Bienes revisa firmas")
    f = s.get(Firma, firma_id)
    if f is None or f.estado not in ("en_revision",):
        raise FirmaError("La firma no está pendiente de revisión")
    inf = s.get(Informe, f.informe_id)
    if f.modo == "B" and inf.pdf_ruta and Path(inf.pdf_ruta).exists():
        if hashlib.sha256(Path(inf.pdf_ruta).read_bytes()).hexdigest() != f.pdf_sha256:
            raise FirmaError("El PDF cambió después de la firma: no se puede aprobar.")
    f.estado = "aprobada" if aprobar else "rechazada"
    f.revisado_por_id, f.revisado_en = actor.id, ahora()
    f.datos = {**f.datos, "nota_revisor": nota[:500]}
    auditar.registrar(s, actor, "firma_revisada", f"firma/{f.id}", {"aprobada": aprobar})
    return f
