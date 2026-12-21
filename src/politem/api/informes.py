"""Generacion, revision, evidencias y exportacion de informes (RF-04..RF-11)."""
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from politem.api.deps import actor_de, db, flash, redir, render, requerir, verificar_csrf
from politem.application import auditar, firmar
from politem.application import generar_informe as gi
from politem.infrastructure.db.models import Custodio, Firma, Informe
from politem.infrastructure.reports import render as rep

router = APIRouter(tags=["informes"])


def _cargar(s: Session, request: Request, u: dict, iid: int) -> Informe:
    inf = s.get(Informe, iid)
    if inf is None or (u["rol"] == "custodio" and inf.custodio_id != u["id"]):
        if inf is not None:
            auditar.registrar(s, actor_de(request), "acceso_denegado", f"informe/{iid}")
            s.commit()
        raise HTTPException(404, "Informe no encontrado")
    return inf


@router.get("/informes")
def listado(request: Request, u: dict = Depends(requerir()), s: Session = Depends(db)):
    q = select(Informe, Custodio).join(Custodio, Custodio.id == Informe.custodio_id).order_by(Informe.id.desc()).limit(50)
    if u["rol"] == "custodio":
        q = q.where(Informe.custodio_id == u["id"])
    return render(request, "informes.html", filas=s.execute(q).all())


@router.post("/informes", dependencies=[Depends(verificar_csrf)])
def crear(request: Request, custodio_id: int = Form(...), tipo: str = Form(...), pregunta: str = Form(""),
          u: dict = Depends(requerir()), s: Session = Depends(db)):
    if u["rol"] == "custodio":
        custodio_id = u["id"]  # un custodio solo consulta lo suyo, sin importar lo que envie el formulario
    try:
        inf = gi.generar(s, actor_de(request), custodio_id, tipo, pregunta[:500])
    except gi.AccesoDenegado:
        s.commit()
        raise HTTPException(403, "Acceso denegado") from None
    except ValueError as e:
        flash(request, str(e), "error")
        return redir("/custodios" if u["rol"] != "custodio" else "/mis-bienes")
    return redir(f"/informes/{inf.id}")


@router.get("/informes/{iid}")
def ver(request: Request, iid: int, u: dict = Depends(requerir()), s: Session = Depends(db)):
    inf = _cargar(s, request, u, iid)
    auditar.registrar(s, actor_de(request), "informe_consultado", f"informe/{iid}",
                      {"bienes_citados": len(inf.validacion.get("citas", []))})
    firmas = list(s.scalars(select(Firma).where(Firma.informe_id == iid).order_by(Firma.id.desc())))
    cust = s.get(Custodio, inf.custodio_id)
    return render(request, "informe.html", inf=inf, cust=cust, cuerpo=rep.a_html(inf.contenido), firmas=firmas,
                  nuevo_b=request.session.pop("firma_b", None))


@router.get("/informes/{iid}/evidencia/{codigo}")
def evidencia(request: Request, iid: int, codigo: str, u: dict = Depends(requerir()), s: Session = Depends(db)):
    inf = _cargar(s, request, u, iid)
    ev = next((e for e in inf.evidencias if e["codigo"] == codigo), None)
    if ev is None:
        raise HTTPException(404, "El bien no forma parte de la evidencia de este informe")
    auditar.registrar(s, actor_de(request), "evidencia_consultada", f"bien/{codigo}", {"informe": iid})
    return render(request, "_evidencia.html", ev=ev)


@router.post("/informes/{iid}/revisar", dependencies=[Depends(verificar_csrf)])
def revisar(request: Request, iid: int, u: dict = Depends(requerir("analista", "admin")), s: Session = Depends(db)):
    gi.marcar_revisado(s, actor_de(request), iid)
    flash(request, "Informe marcado como revisado por una persona.")
    return redir(f"/informes/{iid}")


@router.get("/informes/{iid}/descargar.docx")
def docx(request: Request, iid: int, u: dict = Depends(requerir()), s: Session = Depends(db)):
    inf = _cargar(s, request, u, iid)
    auditar.registrar(s, actor_de(request), "informe_exportado", f"informe/{iid}", {"formato": "docx"})
    datos = rep.a_docx(inf.contenido, borrador=inf.estado != "revisado", pie=firmar.PIE_PDF)
    return Response(datos, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": f'attachment; filename="informe_{iid}.docx"'})


@router.get("/informes/{iid}/descargar.pdf")
def pdf(request: Request, iid: int, u: dict = Depends(requerir()), s: Session = Depends(db)):
    _cargar(s, request, u, iid)
    datos = firmar.obtener_pdf(s, actor_de(request), iid)
    auditar.registrar(s, actor_de(request), "informe_exportado", f"informe/{iid}", {"formato": "pdf"})
    return Response(datos, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="informe_{iid}.pdf"'})
