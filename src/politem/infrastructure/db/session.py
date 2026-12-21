"""Motor, sesiones y esquema. Soporta SQLite (desarrollo) y PostgreSQL+pgvector (piloto)."""
from __future__ import annotations

from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from politem.config import get_settings
from politem.infrastructure.db import postgres
from politem.infrastructure.db.models import Base

_SQLITE_TRIGGERS = [
    "CREATE TRIGGER IF NOT EXISTS auditoria_no_update BEFORE UPDATE ON auditoria "
    "BEGIN SELECT RAISE(ABORT, 'auditoria es de solo insercion'); END",
    "CREATE TRIGGER IF NOT EXISTS auditoria_no_delete BEFORE DELETE ON auditoria "
    "BEGIN SELECT RAISE(ABORT, 'auditoria es de solo insercion'); END",
]


def _crear_engine(url: str):
    if url.startswith("sqlite"):
        ruta = url.replace("sqlite:///", "", 1)
        if ruta and ruta != ":memory:":
            Path(ruta).parent.mkdir(parents=True, exist_ok=True)
        eng = create_engine(url, connect_args={"check_same_thread": False})

        @event.listens_for(eng, "connect")
        def _pragmas(dbapi, _):
            dbapi.execute("PRAGMA foreign_keys=ON")

        return eng
    return create_engine(url, pool_pre_ping=True)


@lru_cache
def get_engine():
    return _crear_engine(get_settings().database_url)


def get_sessionmaker() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def reset_engine() -> None:
    """Para pruebas: descarta el motor cacheado."""
    get_engine.cache_clear()


def init_db() -> None:
    """Crea tablas y objetos especificos del motor (idempotente)."""
    cfg = get_settings()
    if cfg.es_postgres:
        admin = _crear_engine(cfg.admin_database_url or cfg.database_url)
        with admin.begin() as c:
            c.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        Base.metadata.create_all(admin)
        with admin.begin() as c:
            for stmt in postgres.DDL:
                c.execute(text(stmt))
        return
    eng = get_engine()
    Base.metadata.create_all(eng)
    with eng.begin() as c:
        for stmt in _SQLITE_TRIGGERS:
            c.execute(text(stmt))


@contextmanager
def sesion(rol: str = "", custodio_id: int | None = None):
    """Sesion transaccional. En PostgreSQL fija el contexto que usan las politicas RLS."""
    s = get_sessionmaker()()
    try:
        if get_settings().es_postgres:
            s.execute(text("SELECT set_config('app.rol', :r, true)"), {"r": rol})
            s.execute(
                text("SELECT set_config('app.custodio_id', :c, true)"),
                {"c": "" if custodio_id is None else str(custodio_id)},
            )
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()
