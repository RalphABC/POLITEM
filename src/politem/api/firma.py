"""Firma: Modo A (FirmaEC asistida) y Modo B (manuscrita en el celular con enlace de un solo uso)."""
import base64

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from politem.api.deps import (
    actor_de,
    db,
    flash,
    ip_cliente,
    redir,
    render,
    requerir,
    usuario,
    verificar_csrf,
)
from politem.application import auditar, firmar
from politem.application.generar_informe import AccesoDenegado
from politem.config import get_settings
from politem.infrastructure.db.models import Firma, Informe
from politem.infrastructure.security import limitador, totp

router = APIRouter(tags=["firma"])


@router.post("/informes/{iid}/firma/a", dependencies=[Depends(verificar_csrf)])
async def modo_a(request: Request, iid: int, pdf: UploadFile = File(...), u: dict = Depends(requerir()),
                 s: Session = Depends(db)):
    datos = await pdf.read(15 * 1024 * 1024 + 1)
    try:
        f = firmar.validar_modo_a(s, actor_de(request), iid, datos)
    except AccesoDenegado:
        s.commit()
        raise HTTPException(403, "Acceso denegado") from None
    except firmar.FirmaError as e:
        flash(request, str(e), "error")
        return redir(f"/informes/{iid}")
    msg = {"validada": "Firma válida y verificada.", "en_revision": "Firma íntegra; requiere revisión de la cadena "
           "de confianza o la identidad.", "rechazada": "Firma rechazada: revise las observaciones."}[f.estado]
    flash(request, msg, "ok" if f.estado != "rechazada" else "error")
    return redir(f"/informes/{iid}")


@router.post("/informes/{iid}/firma/b", dependencies=[Depends(verificar_csrf)])
def modo_b(request: Request, iid: int, u: dict = Depends(requerir()), s: Session = Depends(db)):
    try:
        f, token, otp = firmar.iniciar_modo_b(s, actor_de(request), iid)
    except AccesoDenegado:
        s.commit()
        raise HTTPException(403, "Acceso denegado") from None
    base = str(request.base_url).rstrip("/")
    url = f"{base}/f/{token}"
    request.session["firma_b"] = {"url": url, "otp": otp, "qr": totp.qr_svg_data_uri(url), "id": f.id,
                                  "minutos": get_settings().token_firma_min}
    return redir(f"/informes/{iid}")


@router.post("/firmas/{fid}/revisar", dependencies=[Depends(verificar_csrf)])
def revisar(request: Request, fid: int, decision: str = Form(...), nota: str = Form(""),
            u: dict = Depends(requerir("analista", "admin")), s: Session = Depends(db)):
    f = firmar.revisar(s, actor_de(request), fid, decision == "aprobar", nota)
    flash(request, "Firma aprobada." if f.estado == "aprobada" else "Firma rechazada.")
    return redir(f"/informes/{f.informe_id}")


@router.get("/firmas/{fid}/trazo.png")
def trazo(request: Request, fid: int, u: dict = Depends(requerir()), s: Session = Depends(db)):
    f = s.get(Firma, fid)
    inf = s.get(Informe, f.informe_id) if f else None
    if not f or not f.imagen or not inf or (u["rol"] == "custodio" and inf.custodio_id != u["id"]):
        raise HTTPException(404)
    auditar.registrar(s, actor_de(request), "trazo_consultado", f"firma/{fid}")
    return Response(f.imagen, media_type="image/png", headers={"Cache-Control": "no-store"})


@router.get("/firmas/{fid}/firmado.pdf")
def firmado(request: Request, fid: int, u: dict = Depends(requerir()), s: Session = Depends(db)):
    from pathlib import Path

    f = s.get(Firma, fid)
    inf = s.get(Informe, f.informe_id) if f else None
    if not f or not f.pdf_firmado_ruta or not inf or (u["rol"] == "custodio" and inf.custodio_id != u["id"]):
        raise HTTPException(404)
    return Response(Path(f.pdf_firmado_ruta).read_bytes(), media_type="application/pdf")


# ---- Pantalla del celular (enlace de un solo uso) ----
@router.get("/f/{token}")
def pantalla_movil(request: Request, token: str, s: Session = Depends(db)):
    f = firmar.estado_token(s, token)
    if f is None:
        return render(request, "firma_movil.html", 410, valido=False)
    u = usuario(request)
    inf = s.get(Informe, f.informe_id)
    con_sesion = bool(u and (u["id"] == inf.custodio_id or u["rol"] in ("analista", "admin")))
    return render(request, "firma_movil.html", valido=True, token=token, con_sesion=con_sesion, minutos_hasta=f.token_expira)


@router.post("/f/{token}", dependencies=[Depends(verificar_csrf)])
async def registrar(request: Request, token: str, otp: str = Form(""), trazo_b64: str = Form(...),
                    s: Session = Depends(db)):
    u = usuario(request)
    actor = auditar.Actor(u["id"], u["ident"], u["rol"], ip_cliente(request)) if u else None
    llave = f"otp|{token[:12]}|{ip_cliente(request)}"
    if limitador.bloqueado(llave):
        raise HTTPException(429, "Demasiados intentos")
    try:
        png = base64.b64decode(trazo_b64.split(",", 1)[-1], validate=True)
        firmar.registrar_trazo(s, token, png, ip_cliente(request), request.headers.get("user-agent", ""), otp, actor)
    except (firmar.FirmaError, ValueError) as e:
        limitador.registrar_fallo(llave)
        s.commit()
        flash(request, str(e) if isinstance(e, firmar.FirmaError) else "Imagen no válida.", "error")
        return redir(f"/f/{token}")
    return render(request, "firma_movil.html", valido=True, listo=True)
