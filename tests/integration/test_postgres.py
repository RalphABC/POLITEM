"""Ruta PostgreSQL + pgvector (HNSW, texto completo, RLS, bitacora inmutable).

Usa un PostgreSQL embebido (extra `pgtest`: pixeltable-pgserver) o el de docker compose si se define
POLITEM_TEST_PG_ADMIN_URL y POLITEM_TEST_PG_APP_URL. Se omite si ninguno esta disponible.
"""
import os
from pathlib import Path

import pytest
from sqlalchemy import create_engine, func, select, text

from politem.application import auditar, importar_esbye
from politem.application import generar_informe as gi
from politem.config import RAIZ, get_settings
from politem.infrastructure.db import session as dbs
from politem.infrastructure.db.models import Bien, Custodio
from politem.rag.retrieval import HybridRetriever

pytestmark = [pytest.mark.integration, pytest.mark.security]


@pytest.fixture(scope="module")
def pg(tmp_path_factory):
    admin, app = os.getenv("POLITEM_TEST_PG_ADMIN_URL"), os.getenv("POLITEM_TEST_PG_APP_URL")
    srv = None
    if not admin:
        pgs = pytest.importorskip("pixeltable_pgserver")
        d = tmp_path_factory.mktemp("pgdata")
        base = f"postgresql+psycopg://postgres@/{{}}?host={d}"
        try:
            srv = pgs.get_server(d, cleanup_mode="stop")
            with create_engine(base.format("postgres"), isolation_level="AUTOCOMMIT").connect() as c:
                c.execute(text("CREATE DATABASE politem"))
        except Exception as e:  # entorno sin permisos para levantar PostgreSQL embebido
            pytest.skip(f"PostgreSQL embebido no disponible: {e}")
        admin = base.format("politem")
        app = f"postgresql+psycopg://politem_app:politem_app@/politem?host={d}"
    mp = pytest.MonkeyPatch()
    mp.setenv("POLITEM_DATABASE_URL", app)
    mp.setenv("POLITEM_ADMIN_DATABASE_URL", admin)
    mp.setenv("POLITEM_VAR_DIR", str(tmp_path_factory.mktemp("var")))
    get_settings.cache_clear()
    dbs.reset_engine()
    dbs.init_db()
    from politem.cli import _crear_usuario

    muestra = RAIZ / "data" / "sample" / "esbye_ficticio.csv"
    with dbs.sesion("admin") as s:
        _crear_usuario(s, "analista", "Analista", "analista", "Clave-De-Prueba-2026-xyz")
        importar_esbye.ejecutar(s, auditar.Actor(None, "cli", "admin", ""), muestra.name, Path(muestra).read_bytes())
    yield
    mp.undo()
    get_settings.cache_clear()
    dbs.reset_engine()
    if srv:
        srv.cleanup()


def test_rls_el_custodio_solo_ve_sus_filas_aun_con_sql_sin_filtro(pg):
    with dbs.sesion("admin") as s:
        c = s.scalars(select(Custodio).where(Custodio.rol == "custodio").order_by(Custodio.id)).first()
        propios = s.scalar(select(func.count()).select_from(Bien).where(Bien.custodio_id == c.id))
    with dbs.sesion("custodio", c.id) as s:
        assert s.scalar(select(func.count()).select_from(Bien)) == propios
    with dbs.sesion("custodio", None) as s:  # sin contexto: negar por defecto
        assert s.scalar(select(func.count()).select_from(Bien)) == 0


def test_recuperacion_hibrida_fts_y_vectores(pg):
    with dbs.sesion("admin") as s:
        c = s.scalars(select(Custodio).where(Custodio.rol == "custodio").order_by(Custodio.id)).first()
        hits = HybridRetriever().recuperar(s, c.id, "silla giratoria", k=5)
        assert hits and any(h.rango_lexico for h in hits) and any(h.rango_vectorial for h in hits)
        ajenos = {b.codigo for b in s.scalars(select(Bien).where(Bien.custodio_id != c.id))}
        assert not ({h.codigo for h in hits} & ajenos)


def test_informe_completo_y_bitacora_inmutable(pg):
    with dbs.sesion("admin") as s:
        an = s.scalar(select(Custodio).where(Custodio.identificacion == "analista"))
        c = s.scalars(select(Custodio).where(Custodio.rol == "custodio").order_by(Custodio.id)).first()
        inf = gi.generar(s, auditar.Actor(an.id, "analista", "analista", "1.1.1.1"), c.id, "estado_general")
        assert inf.validacion["ok"]
    for sql in ("UPDATE auditoria SET accion='x'", "DELETE FROM auditoria"):
        with dbs.sesion("admin") as s, pytest.raises(Exception, match="auditoria|permission"):
            s.execute(text(sql))
