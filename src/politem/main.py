"""Punto de entrada: fabrica de la aplicacion FastAPI (capa de presentacion)."""
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from politem import __version__
from politem.api import actas, admin, auth, deps, firma, informes, panel
from politem.config import get_settings
from politem.infrastructure.db.session import init_db

CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
       "frame-ancestors 'none'; base-uri 'self'; form-action 'self'")


@asynccontextmanager
async def ciclo(app: FastAPI):
    init_db()
    yield


def create_app() -> FastAPI:
    cfg = get_settings()
    if cfg.es_prod and cfg.secret_key.startswith("dev-"):
        raise RuntimeError("Defina POLITEM_SECRET_KEY con un valor aleatorio en produccion")
    app = FastAPI(title="POLITEM", version=__version__, lifespan=ciclo, docs_url=None if cfg.es_prod else "/docs",
                  redoc_url=None, openapi_url=None if cfg.es_prod else "/openapi.json")
    app.add_middleware(SessionMiddleware, secret_key=cfg.secret_key, session_cookie="politem_sesion",
                       max_age=cfg.sesion_horas * 3600, same_site="lax", https_only=cfg.es_prod)

    @app.middleware("http")
    async def cabeceras(request: Request, call_next):
        resp = await call_next(request)
        resp.headers.setdefault("Content-Security-Policy", CSP)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        resp.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        return resp

    app.mount("/static", StaticFiles(directory=str(deps.WEB / "static")), name="static")
    for r in (auth.router, panel.router, informes.router, actas.router, firma.router, admin.router):
        app.include_router(r)

    @app.get("/sw.js", include_in_schema=False)
    def sw():
        return FileResponse(deps.WEB / "static" / "sw.js", media_type="text/javascript",
                            headers={"Service-Worker-Allowed": "/", "Cache-Control": "no-cache"})

    @app.get("/manifest.webmanifest", include_in_schema=False)
    def manifest():
        return FileResponse(deps.WEB / "static" / "manifest.webmanifest", media_type="application/manifest+json")

    @app.get("/health")
    def health() -> dict:
        return {"estado": "ok", "version": __version__}

    @app.exception_handler(deps.Redirigir)
    async def _redir(request: Request, exc: deps.Redirigir):
        return deps.redir(exc.url)

    @app.exception_handler(HTTPException)
    async def _http(request: Request, exc: HTTPException):
        if request.headers.get("hx-request") or "application/json" in request.headers.get("accept", ""):
            return JSONResponse({"detalle": exc.detail}, status_code=exc.status_code)
        try:
            return deps.render(request, "error.html", exc.status_code, codigo=exc.status_code, detalle=exc.detail)
        except Exception:
            return HTMLResponse(str(exc.detail), status_code=exc.status_code)

    return app


app = create_app()
