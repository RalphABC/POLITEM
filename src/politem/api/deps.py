"""Dependencias comunes: sesion de BD con contexto RLS, usuario autenticado, CSRF y plantillas."""
from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from fastapi import HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from markupsafe import Markup
from sqlalchemy.orm import Session

from politem import __version__
from politem.application.auditar import Actor
from politem.infrastructure.db.session import sesion
from politem.infrastructure.security import csrf
from politem.rag.generation import TIPOS, usd

WEB = Path(__file__).resolve().parent.parent / "web"
templates = Jinja2Templates(directory=str(WEB / "templates"))
templates.env.filters["usd"] = lambda v: usd(v) if v not in (None, "") else "—"
templates.env.filters["fecha"] = lambda v: v.strftime("%d/%m/%Y %H:%M") if hasattr(v, "hour") else (
    v.strftime("%d/%m/%Y") if v else "—")


def _ico(nombre: str, clase: str = "") -> Markup:
    """Icono de Bootstrap Icons (sprite local, licencia MIT)."""
    return Markup(f'<svg class="ico {clase}" width="16" height="16" aria-hidden="true" focusable="false"><use href="/static/img/bi.svg#bi-{nombre}"/></svg>')


templates.env.globals.update(version=__version__, TIPOS=TIPOS, ico=_ico)

ROLES = {"custodio": "Custodio", "analista": "Unidad de Bienes", "admin": "Administrador"}


class Redirigir(Exception):
    def __init__(self, url: str):
        self.url = url


def ip_cliente(request: Request) -> str:
    return request.client.host if request.client else ""


def usuario(request: Request) -> dict | None:
    u = request.session.get("u")
    return u if u and u.get("mfa", True) else None


def actor_de(request: Request) -> Actor:
    u = usuario(request)
    if not u:
        return Actor(None, "anonimo", "", ip_cliente(request))
    return Actor(u["id"], u["ident"], u["rol"], ip_cliente(request))


def requerir(*roles: str):
    """Dependencia: exige sesion (y rol, si se indica). Redirige al login si no hay sesion."""

    def dep(request: Request) -> dict:
        u = usuario(request)
        if not u:
            raise Redirigir("/login")
        if roles and u["rol"] not in roles:
            raise HTTPException(403, "No tiene permiso para esta sección")
        return u

    return dep


def db(request: Request) -> Iterator[Session]:
    """Sesion con el contexto de seguridad por filas (rol y custodio) de la peticion."""
    u = usuario(request)
    with sesion(u["rol"] if u else "", u["id"] if u else None) as s:
        yield s


async def verificar_csrf(request: Request) -> None:
    recibido = request.headers.get("x-csrf-token")
    if not recibido:
        form = await request.form()
        recibido = form.get("csrf")  # type: ignore[assignment]
    if not csrf.valido(request.session, recibido if isinstance(recibido, str) else None):
        raise HTTPException(403, "Token CSRF inválido. Recargue la página e intente de nuevo.")


def flash(request: Request, msg: str, tipo: str = "ok") -> None:
    request.session.setdefault("flash", []).append([tipo, msg])


def render(request: Request, nombre: str, status: int = 200, **ctx):
    mensajes = request.session.pop("flash", [])
    ctx.update(user=usuario(request), csrf=csrf.token(request.session), flashes=mensajes, ROLES=ROLES)
    resp = templates.TemplateResponse(request, nombre, ctx, status_code=status)
    resp.headers["Cache-Control"] = "no-store"
    return resp


def redir(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=303)
