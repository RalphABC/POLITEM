"""Actas de constatación física por dependencia: la Unidad de Bienes las genera y las envía al custodio."""
from datetime import date

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from politem.api.deps import actor_de, db, flash, redir, render, requerir, verificar_csrf
from politem.application import actas as svc
from politem.application import auditar
from politem.infrastructure.db.models import Acta, Custodio
from politem.infrastructure.reports import acta_render as ar

router = APIRouter(tags=["actas"])
ANALISTA = ("analista", "admin")
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _fecha(txt: str) -> date:
    try:
        return date.fromisoformat(txt) if txt else date.today()
    except ValueError:
        raise svc.ErrorActa("La fecha del acta no es válida.") from None


def _int(v: str) -> int | None:
    return int(v) if v and v.isdigit() else None


def _cargar(s: Session, request: Request, u: dict, aid: int) -> Acta:
    a = s.get(Acta, aid)
    ok = a is not None and (u["rol"] != "custodio" or (a.custodio_id == u["id"] and a.estado == "enviada"))
    if not ok:
        if a is not None:
            auditar.registrar(s, actor_de(request), "acceso_denegado", f"acta/{a.numero}")
            s.commit()
        raise HTTPException(404, "Acta no encontrada")
    return a


def _contexto_form(s: Session, **extra) -> dict:
    return dict(dependencias=svc.dependencias(s), analistas=svc.personal(s, "analista"),
                coordinadores=svc.personal(s, "coordinador"), hoy=date.today().isoformat(), **extra)


@router.get("/actas")
def listado(request: Request, u: dict = Depends(requerir()), s: Session = Depends(db)):
    q = select(Acta).order_by(Acta.anio.desc(), Acta.secuencia.desc())
    if u["rol"] == "custodio":
        q = q.where(Acta.custodio_id == u["id"], Acta.estado == "enviada")
        return render(request, "actas.html", actas=list(s.scalars(q.limit(100))), form=None)
    actas = list(s.scalars(q.limit(200)))
    auditar.registrar(s, actor_de(request), "actas_consultadas", "acta", {"n": len(actas)})
    return render(request, "actas.html", actas=actas, form=_contexto_form(s))


@router.get("/actas/custodios")
def custodios(request: Request, ubicacion: str = "", u: dict = Depends(requerir(*ANALISTA)), s: Session = Depends(db)):
    """Fragmento HTMX: custodios de la dependencia elegida (para acta por custodio y responsable)."""
    return render(request, "_actas_custodios.html", custs=svc.custodios_de(s, ubicacion) if ubicacion else [])


@router.post("/actas/personal", dependencies=[Depends(verificar_csrf)])
def nuevo_personal(request: Request, rol: str = Form(...), titulo: str = Form(""), nombre: str = Form(...),
                   cargo: str = Form(...), u: dict = Depends(requerir(*ANALISTA)), s: Session = Depends(db)):
    try:
        svc.agregar_personal(s, actor_de(request), rol, titulo, nombre, cargo)
        flash(request, "Firmante agregado.")
    except svc.ErrorActa as e:
        flash(request, str(e), "error")
    return redir("/actas")


def _params(ubicacion, fecha, analista_id, coordinador_id, custodio_id, responsable_id, responsable_titulo, secuencia):
    return dict(ubicacion=ubicacion, fecha=_fecha(fecha), analista_id=_int(analista_id),
                coordinador_id=_int(coordinador_id), custodio_id=_int(custodio_id),
                responsable_id=_int(responsable_id), responsable_titulo=responsable_titulo, secuencia=_int(secuencia))


@router.post("/actas", dependencies=[Depends(verificar_csrf)])
def crear(request: Request, accion: str = Form("emitir"), ubicacion: str = Form(""), fecha: str = Form(""),
          analista_id: str = Form(""), coordinador_id: str = Form(""), custodio_id: str = Form(""),
          responsable_id: str = Form(""), responsable_titulo: str = Form(""), secuencia: str = Form(""),
          u: dict = Depends(requerir(*ANALISTA)), s: Session = Depends(db)):
    try:
        p = _params(ubicacion, fecha, analista_id, coordinador_id, custodio_id, responsable_id, responsable_titulo, secuencia)
        if accion == "previsualizar":
            b = svc.armar(s, **p)
            return render(request, "acta_vista.html", acta=None, est=b.estructura, avisos=b.advertencias, previa=True,
                          cuerpo=ar.cuerpo_html(b.estructura, "/static/img/acta_encabezado.png"), p=p)
        a = svc.emitir(s, actor_de(request), **p)
    except svc.ErrorActa as e:
        flash(request, str(e), "error")
        return redir("/actas")
    flash(request, f"Acta N.° {a.numero} emitida. Revise y envíela al custodio.")
    return redir(f"/actas/{a.id}")


@router.post("/actas/lote", dependencies=[Depends(verificar_csrf)])
async def lote(request: Request, u: dict = Depends(requerir(*ANALISTA)), s: Session = Depends(db)):
    """Emite un acta por cada dependencia marcada (responsable: el custodio con más bienes en ella)."""
    f = await request.form()
    deps = [d for d in f.getlist("dependencia") if isinstance(d, str)]
    if not deps:
        flash(request, "Marque al menos una dependencia.", "error")
        return redir("/actas")
    ok, errs = [], []
    for d in deps:
        try:
            a = svc.emitir(s, actor_de(request), **_params(d, str(f.get("fecha", "")), str(f.get("analista_id", "")),
                           str(f.get("coordinador_id", "")), "", "", "", ""))
            ok.append(a.numero)
        except svc.ErrorActa as e:
            errs.append(f"{d}: {e}")
    if ok:
        flash(request, f"Actas emitidas: {', '.join(ok)}. Revíselas y envíelas.")
    for e in errs:
        flash(request, e, "error")
    return redir("/actas")


@router.get("/actas/{aid}")
def ver(request: Request, aid: int, u: dict = Depends(requerir()), s: Session = Depends(db)):
    a = _cargar(s, request, u, aid)
    auditar.registrar(s, actor_de(request), "acta_consultada", f"acta/{a.numero}")
    cust = s.get(Custodio, a.custodio_id)
    return render(request, "acta_vista.html", acta=a, est=a.estructura, avisos=a.estructura.get("advertencias", []),
                  previa=False, cuerpo=ar.cuerpo_html(a.estructura, "/static/img/acta_encabezado.png"), cust=cust, p=None)


@router.get("/actas/{aid}/acta.docx")
def docx(request: Request, aid: int, u: dict = Depends(requerir()), s: Session = Depends(db)):
    a = _cargar(s, request, u, aid)
    auditar.registrar(s, actor_de(request), "acta_exportada", f"acta/{a.numero}", {"formato": "docx"})
    return Response(ar.a_docx(a.estructura), media_type=DOCX,
                    headers={"Content-Disposition": f'attachment; filename="acta_{a.numero}.docx"'})


@router.get("/actas/{aid}/acta.pdf")
def pdf(request: Request, aid: int, u: dict = Depends(requerir()), s: Session = Depends(db)):
    a = _cargar(s, request, u, aid)
    auditar.registrar(s, actor_de(request), "acta_exportada", f"acta/{a.numero}", {"formato": "pdf"})
    return Response(ar.a_pdf(a.estructura), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="acta_{a.numero}.pdf"'})


@router.get("/actas/{aid}/anexo.xlsx")
def anexo(request: Request, aid: int, u: dict = Depends(requerir()), s: Session = Depends(db)):
    a = _cargar(s, request, u, aid)
    bienes = svc.bienes_del_acta(s, a)
    auditar.registrar(s, actor_de(request), "acta_exportada", f"acta/{a.numero}", {"formato": "xlsx", "bienes": len(bienes)})
    datos = ar.anexo_xlsx(a.estructura, bienes, lambda b: svc.dep_bien(b, a.fecha))
    return Response(datos, media_type=XLSX, headers={"Content-Disposition": f'attachment; filename="anexo_acta_{a.numero}.xlsx"'})


@router.post("/actas/{aid}/enviar", dependencies=[Depends(verificar_csrf)])
def enviar(request: Request, aid: int, u: dict = Depends(requerir(*ANALISTA)), s: Session = Depends(db)):
    try:
        a = svc.enviar(s, actor_de(request), aid)
        flash(request, f"Acta N.° {a.numero} enviada: ya la ve el custodio en «Mis actas».")
    except svc.ErrorActa as e:
        flash(request, str(e), "error")
    return redir(f"/actas/{aid}")


@router.post("/actas/{aid}/anular", dependencies=[Depends(verificar_csrf)])
def anular(request: Request, aid: int, u: dict = Depends(requerir(*ANALISTA)), s: Session = Depends(db)):
    try:
        a = svc.anular(s, actor_de(request), aid)
        flash(request, f"Acta N.° {a.numero} anulada.")
    except svc.ErrorActa as e:
        flash(request, str(e), "error")
    return redir(f"/actas/{aid}")
