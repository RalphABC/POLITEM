"""Punto de entrada: fabrica de la aplicacion FastAPI."""
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from politem import __version__

WEB = Path(__file__).parent / "web"
templates = Jinja2Templates(directory=str(WEB / "templates"))


def create_app() -> FastAPI:
    app = FastAPI(title="POLITEM", version=__version__)
    app.mount("/static", StaticFiles(directory=str(WEB / "static")), name="static")

    @app.get("/health")
    def health() -> dict:
        return {"estado": "ok", "version": __version__}

    @app.get("/", response_class=HTMLResponse)
    def inicio(request: Request):
        return templates.TemplateResponse(request, "index.html", {"version": __version__})

    return app


app = create_app()
