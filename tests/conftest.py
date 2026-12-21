from pathlib import Path

import pytest

from politem.application import auditar
from politem.config import RAIZ, get_settings
from politem.infrastructure.db import session as dbsession
from politem.infrastructure.security import limitador

MUESTRA = RAIZ / "data" / "sample" / "esbye_ficticio.csv"
CLAVE = "Clave-De-Prueba-2026-xyz"


@pytest.fixture(scope="module")
def bd(tmp_path_factory, monkeypatch_module):
    """Base SQLite temporal con la muestra ficticia importada y usuarios de prueba."""
    d = tmp_path_factory.mktemp("politem")
    monkeypatch_module.setenv("POLITEM_DATABASE_URL", f"sqlite:///{(d / 'test.db').as_posix()}")
    monkeypatch_module.setenv("POLITEM_VAR_DIR", str(d / "var"))
    monkeypatch_module.setenv("POLITEM_SECRET_KEY", "clave-de-pruebas")
    get_settings.cache_clear()
    dbsession.reset_engine()
    limitador.reiniciar_todo()
    from politem.application import importar_esbye
    from politem.cli import _crear_usuario
    from politem.infrastructure.db.session import init_db, sesion

    init_db()
    with sesion("admin") as s:
        _crear_usuario(s, "analista", "Analista Prueba", "analista", CLAVE)
        _crear_usuario(s, "admin", "Admin Prueba", "admin", CLAVE)
        importar_esbye.ejecutar(s, auditar.Actor(None, "cli", "admin", ""), MUESTRA.name, Path(MUESTRA).read_bytes())
    yield d
    dbsession.reset_engine()
    get_settings.cache_clear()


@pytest.fixture(scope="module")
def monkeypatch_module():
    mp = pytest.MonkeyPatch()
    yield mp
    mp.undo()
