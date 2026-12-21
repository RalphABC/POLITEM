"""Administracion: estado del sistema, reindexacion y bitacora de auditoria (solo administrador)."""
import httpx
from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from politem.api.deps import actor_de, db, flash, redir, render, requerir, verificar_csrf
from politem.application import auditar, importar_esbye
from politem.config import get_settings
from politem.infrastructure.db.models import Auditoria, Bien, Chunk, Custodio, Firma, Informe

router = APIRouter(prefix="/admin", tags=["admin"])


def _ollama() -> dict:
    cfg = get_settings()
    if cfg.llm_provider != "ollama":
        return {"estado": "no usado", "detalle": "Proveedor de generación: plantilla determinista"}
    try:
        r = httpx.get(f"{cfg.ollama_url}/api/tags", timeout=2)
        modelos = [m["name"] for m in r.json().get("models", [])]
        return {"estado": "activo" if cfg.ollama_model in modelos else "modelo ausente",
                "detalle": f"{cfg.ollama_model} en {cfg.ollama_url}"}
    except Exception:
        return {"estado": "no disponible", "detalle": "Se usará la plantilla de respaldo"}


@router.get("")
def estado(request: Request, u: dict = Depends(requerir("admin")), s: Session = Depends(db)):
    cfg = get_settings()
    n = lambda m: s.scalar(select(func.count()).select_from(m)) or 0  # noqa: E731
    return render(request, "admin.html", cfg=cfg, ollama=_ollama(), cadena=auditar.verificar_cadena(s),
                  conteos={"Bienes": n(Bien), "Custodios": s.scalar(select(func.count()).select_from(Custodio).where(
                      Custodio.rol == "custodio")), "Documentos indexados": n(Chunk), "Informes": n(Informe),
                      "Firmas": n(Firma), "Registros de auditoría": n(Auditoria)})


@router.post("/reindexar", dependencies=[Depends(verificar_csrf)])
def reindexar(request: Request, u: dict = Depends(requerir("admin")), s: Session = Depends(db)):
    k = importar_esbye.reindexar(s)
    auditar.registrar(s, actor_de(request), "reindexacion", "chunk", {"documentos": k})
    flash(request, f"Reindexados {k} documentos.")
    return redir("/admin")


@router.get("/auditoria")
def auditoria(request: Request, u: dict = Depends(requerir("admin")), s: Session = Depends(db)):
    q = request.query_params
    try:
        pagina = max(1, int(q.get("pagina", 1)))
    except ValueError:
        pagina = 1
    consulta = select(Auditoria)
    if q.get("accion"):
        consulta = consulta.where(Auditoria.accion == q["accion"])
    if q.get("usuario"):
        consulta = consulta.where(Auditoria.usuario == q["usuario"][:64])
    total = s.scalar(select(func.count()).select_from(consulta.subquery())) or 0
    filas = list(s.scalars(consulta.order_by(Auditoria.id.desc()).limit(25).offset((pagina - 1) * 25)))
    acciones = list(s.scalars(select(Auditoria.accion).distinct().order_by(Auditoria.accion)))
    auditar.registrar(s, actor_de(request), "auditoria_consultada", "auditoria", {"pagina": pagina})
    return render(request, "auditoria.html", filas=filas, total=total, pagina=pagina, paginas=max(1, -(-total // 25)),
                  acciones=acciones, accion=q.get("accion", ""), usuario_f=q.get("usuario", ""))
