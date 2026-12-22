"""Acta de constatación física: cifras, formato fijo, exportación, envío y aislamiento por custodio."""
import io
import re
from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from tests.conftest import CLAVE

from politem.application import actas, auditar
from politem.domain import acta as dom
from politem.infrastructure.db.models import Acta, Bien, Custodio
from politem.infrastructure.db.session import sesion
from politem.infrastructure.reports import acta_render as ar

DEP = "DTIC - UNIDAD DE SOPORTE Y MANTENIMIENTO"
ACTOR = auditar.Actor(1, "analista", "analista", "127.0.0.1")


def test_formato_dinero_y_fecha():
    assert dom.dinero(Decimal("19443.77")) == "$ 19.443,77"
    assert dom.dinero(0) == "$ 0,00"
    txt = dom.apertura("Riobamba", date(2026, 7, 16), "Ing. Marcelo Velasco", DEP, "Ing. Andrea Adriance", "analista de bienes y bodegas 1")
    assert txt.startswith("En la ciudad de Riobamba a los 16 días del mes de julio de 2026, en cumplimiento a la disposición de trabajo")
    assert "ING. MARCELO VELASCO en calidad de responsable de la ubicación " + DEP in txt
    assert txt.endswith("los mismos que se detallan a continuación:")


@pytest.fixture()
def firmantes(bd):
    with sesion("admin") as s:
        actas.asegurar_personal(s)
        a = actas.personal(s, "analista")[0].id
        c = actas.personal(s, "coordinador")[0].id
    return a, c


def test_cifras_del_acta_coinciden_con_la_matriz(bd, firmantes):
    with sesion("analista") as s:
        b = actas.armar(s, ubicacion=DEP, fecha=date(2026, 10, 23), analista_id=firmantes[0], coordinador_id=firmantes[1])
        bienes = list(s.scalars(select(Bien).where(Bien.ubicacion == DEP)))
        esperado_v = sum(Decimal(x.valor_adquisicion) for x in bienes)
        esperado_d = sum(Decimal(x.valor_adquisicion) - Decimal(x.valor_libros_esbye) for x in bienes)
    e = b.estructura
    assert e["items"] == len(bienes) == 43
    assert Decimal(e["valor_total"]) == esperado_v and Decimal(e["dep_acum"]) == esperado_d
    assert e["tabla"][0] == ["Ítems…", "43"] and e["tabla"][1][1] == dom.dinero(esperado_v)
    assert e["titulo"] == "ACTA DE CONSTATACIÓN FÍSICA DE BIENES" and e["firmas"]["custodio"]["cargo"] == "CUSTODIO"
    assert any("custodios" in a for a in b.advertencias)  # la dependencia tiene varios custodios


def test_acta_por_custodio_y_responsable_invalido(bd, firmantes):
    with sesion("analista") as s:
        custs = actas.custodios_de(s, DEP)
        un = custs[-1]
        b = actas.armar(s, ubicacion=DEP, fecha=date(2026, 10, 23), analista_id=firmantes[0], coordinador_id=firmantes[1],
                        custodio_id=un["id"], responsable_titulo="Ing.")
        assert b.estructura["items"] == un["bienes"] and b.estructura["firmas"]["custodio"]["nombre"] == f"Ing. {un['nombre']}"
        otro = s.scalar(select(Custodio).where(~Custodio.id.in_([c["id"] for c in custs]), Custodio.rol == "custodio"))
        with pytest.raises(actas.ErrorActa):
            actas.armar(s, ubicacion=DEP, fecha=date(2026, 10, 23), analista_id=firmantes[0], coordinador_id=firmantes[1],
                        responsable_id=otro.id)
        with pytest.raises(actas.ErrorActa):
            actas.armar(s, ubicacion="NO EXISTE", fecha=date(2026, 10, 23), analista_id=firmantes[0], coordinador_id=firmantes[1])


def test_emision_numera_y_no_duplica(bd, firmantes):
    with sesion("analista") as s:
        a1 = actas.emitir(s, ACTOR, ubicacion="SECRETARÍA GENERAL", fecha=date(2026, 10, 23), analista_id=firmantes[0], coordinador_id=firmantes[1])
        a2 = actas.emitir(s, ACTOR, ubicacion="BIBLIOTECA CENTRAL", fecha=date(2026, 10, 23), analista_id=firmantes[0], coordinador_id=firmantes[1])
        assert a2.secuencia == a1.secuencia + 1 and a1.numero.endswith("-2026")
        with pytest.raises(actas.ErrorActa):
            actas.emitir(s, ACTOR, ubicacion="BIBLIOTECA CENTRAL", fecha=date(2026, 10, 23), analista_id=firmantes[0],
                         coordinador_id=firmantes[1], secuencia=a1.secuencia)


def test_exportaciones(bd, firmantes):
    with sesion("analista") as s:
        a = actas.emitir(s, ACTOR, ubicacion=DEP, fecha=date(2026, 10, 23), analista_id=firmantes[0], coordinador_id=firmantes[1])
        est, bienes = a.estructura, actas.bienes_del_acta(s, a)
        from docx import Document
        from openpyxl import load_workbook

        d = Document(io.BytesIO(ar.a_docx(est)))
        textos = "\n".join(p.text for p in d.paragraphs)
        assert est["apertura"] in textos and est["cierre"] in textos and f"ACTA N. ° {est['numero']}" in textos
        assert [[c.text for c in r.cells] for r in d.tables[0].rows] == est["tabla"]
        assert ar.a_pdf(est).startswith(b"%PDF") and ar._pdf_fpdf(est).startswith(b"%PDF")
        wb = load_workbook(io.BytesIO(ar.anexo_xlsx(est, bienes, lambda b: actas.dep_bien(b, a.fecha))))
        ws = wb.active
        assert ws.max_row == 4 + len(bienes) + 1 and ws.cell(ws.max_row, 8).value.startswith("=SUM(")


# ---------------- HTTP: roles y aislamiento ----------------
@pytest.fixture(scope="module")
def app(bd):
    from politem.main import create_app

    return create_app()


def _csrf(c, url):
    return re.search(r'name="csrf" value="([^"]+)"', c.get(url).text).group(1)


def _login(app, ident):
    c = TestClient(app, base_url="http://testserver", follow_redirects=False)
    r = c.post("/login", data={"identificacion": ident, "clave": CLAVE, "csrf": _csrf(c, "/login")})
    assert r.status_code == 303
    return c


def test_flujo_web_emitir_enviar_y_aislamiento(app, firmantes):
    from politem.infrastructure.security import passwords

    with sesion("admin") as s:
        a_id = actas.personal(s, "analista")[0].id
        co_id = actas.personal(s, "coordinador")[0].id
        resp = actas.custodios_de(s, "AUDITORIO POLITÉCNICO")
        for r in resp[:2]:
            s.get(Custodio, r["id"]).password_hash = passwords.hashear(CLAVE)
        ids = [(r["id"], s.get(Custodio, r["id"]).identificacion) for r in resp[:2]]
    an = _login(app, "analista")
    assert an.get("/actas").status_code == 200
    r = an.post("/actas", data={"csrf": _csrf(an, "/actas"), "accion": "previsualizar", "ubicacion": "AUDITORIO POLITÉCNICO",
                                "fecha": "2026-10-23", "analista_id": a_id, "coordinador_id": co_id, "responsable_id": ids[0][0]})
    assert r.status_code == 200 and "ACTA N. ° " in r.text and "Emitir acta" in r.text
    r = an.post("/actas", data={"csrf": _csrf(an, "/actas"), "accion": "emitir", "ubicacion": "AUDITORIO POLITÉCNICO",
                                "fecha": "2026-10-23", "analista_id": a_id, "coordinador_id": co_id, "responsable_id": ids[0][0]})
    assert r.status_code == 303
    url = r.headers["location"]
    aid = int(url.rsplit("/", 1)[1])
    assert an.get(f"{url}/acta.docx").status_code == 200 and an.get(f"{url}/acta.pdf").content.startswith(b"%PDF")
    assert an.get(f"{url}/anexo.xlsx").status_code == 200
    # antes de enviar, ni el responsable la ve
    cu = _login(app, ids[0][1])
    assert cu.get(url).status_code == 404 and cu.get(f"{url}/acta.pdf").status_code == 404
    # un custodio no puede emitir ni enviar
    assert cu.post("/actas/lote", data={"csrf": _csrf(cu, "/actas"), "dependencia": "X"}).status_code in (403, 303)
    assert cu.post(f"/actas/{aid}/enviar", data={"csrf": _csrf(cu, "/actas")}).status_code == 403
    assert an.post(f"{url}/enviar", data={"csrf": _csrf(an, url)}).status_code == 303
    assert "Mis actas" in cu.get("/actas").text and cu.get(url).status_code == 200
    assert cu.get(f"{url}/anexo.xlsx").status_code == 200
    # otro custodio de la misma dependencia no la ve
    otro = _login(app, ids[1][1])
    assert otro.get(url).status_code == 404 and "Aún no se le ha enviado" in otro.get("/actas").text
    with sesion("admin") as s:
        acc = {a.accion for a in s.scalars(select(__import__("politem.infrastructure.db.models", fromlist=["Auditoria"]).Auditoria))}
        assert {"acta_emitida", "acta_enviada", "acta_exportada", "acta_consultada", "acceso_denegado"} <= acc
        assert s.get(Acta, aid).estado == "enviada"


def test_lote(app, firmantes):
    an = _login(app, "analista")
    with sesion("admin") as s:
        a_id, co_id = actas.personal(s, "analista")[0].id, actas.personal(s, "coordinador")[0].id
    antes = _n()
    r = an.post("/actas/lote", data={"csrf": _csrf(an, "/actas"), "fecha": "2026-10-24", "analista_id": a_id,
                                    "coordinador_id": co_id, "dependencia": ["DIRECCIÓN DE TALENTO HUMANO", "FACULTAD DE MECÁNICA - TALLER DE SOLDADURA"]})
    assert r.status_code == 303 and _n() == antes + 2


def _n():
    with sesion("admin") as s:
        return len(list(s.scalars(select(Acta))))
