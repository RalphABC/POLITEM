"""Pruebas de extremo a extremo por HTTP: sesion, CSRF, roles, aislamiento, auditoria y firma movil."""
import re

import pyotp
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from tests.conftest import CLAVE

from politem.infrastructure.db.models import Auditoria, Bien, Custodio
from politem.infrastructure.db.session import sesion
from politem.infrastructure.security import limitador


@pytest.fixture(scope="module")
def app(bd):
    from politem.main import create_app

    return create_app()


def _csrf(c: TestClient, url="/login") -> str:
    html = c.get(url).text
    return re.search(r'name="csrf" value="([^"]+)"', html).group(1)


def _login(app, ident, clave=CLAVE) -> TestClient:
    c = TestClient(app, base_url="http://testserver", follow_redirects=False)
    r = c.post("/login", data={"identificacion": ident, "clave": clave, "csrf": _csrf(c)})
    assert r.status_code == 303, r.text[:200]
    return c


def _custodios():
    with sesion("admin") as s:
        return [(c.id, c.identificacion, c.nombre) for c in
                s.scalars(select(Custodio).where(Custodio.rol == "custodio").order_by(Custodio.id))]


def _activar_custodio(i=0):
    from politem.infrastructure.security import passwords

    with sesion("admin") as s:
        c = s.get(Custodio, _custodios()[i][0])
        c.password_hash = passwords.hashear(CLAVE)
        return c.identificacion


def test_salud_y_cabeceras_de_seguridad(app):
    c = TestClient(app)
    r = c.get("/health")
    assert r.json()["estado"] == "ok" and "default-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["x-frame-options"] == "DENY"


def test_sin_sesion_redirige_a_login(app):
    c = TestClient(app, follow_redirects=False)
    assert c.get("/mis-bienes").headers["location"] == "/login"
    assert c.get("/admin/auditoria").headers["location"] == "/login"


def test_login_rechaza_sin_csrf_y_con_clave_mala(app):
    limitador.reiniciar_todo()
    c = TestClient(app, follow_redirects=False)
    assert c.post("/login", data={"identificacion": "analista", "clave": CLAVE}).status_code == 403
    r = c.post("/login", data={"identificacion": "analista", "clave": "x" * 20, "csrf": _csrf(c)})
    assert r.status_code == 401 and "Credenciales inválidas" in r.text


def test_bloqueo_por_intentos(app):
    limitador.reiniciar_todo()
    c = TestClient(app, follow_redirects=False)
    for _ in range(5):
        c.post("/login", data={"identificacion": "analista", "clave": "mala-mala-mala-1", "csrf": _csrf(c)})
    r = c.post("/login", data={"identificacion": "analista", "clave": CLAVE, "csrf": _csrf(c)})
    assert r.status_code == 429
    limitador.reiniciar_todo()


def test_cuenta_inexistente_no_revela_nada(app):
    limitador.reiniciar_todo()
    c = TestClient(app, follow_redirects=False)
    r = c.post("/login", data={"identificacion": "0000000000", "clave": CLAVE, "csrf": _csrf(c)})
    assert r.status_code == 401 and "Credenciales inválidas" in r.text


def test_custodio_ve_solo_lo_suyo_y_no_accede_a_otros(app):
    limitador.reiniciar_todo()
    ident = _activar_custodio(0)
    c = _login(app, ident)
    t = c.get("/mis-bienes/tabla?texto=").text
    with sesion("admin") as s:
        ajenos = [b.codigo for b in s.scalars(select(Bien).where(Bien.custodio_id != _custodios()[0][0]).limit(50))]
        propios = [b.codigo for b in s.scalars(select(Bien).where(Bien.custodio_id == _custodios()[0][0]).limit(3))]
    assert all(p in t for p in propios) and not any(a in t for a in ajenos)
    # intenta ver el detalle de otro custodio, el listado global y la auditoria
    assert c.get(f"/custodios/{_custodios()[1][0]}").status_code == 403
    assert c.get("/admin/auditoria").status_code == 403
    assert c.get("/importar").status_code == 403
    # intenta forzar el informe de otro custodio desde el formulario
    r = c.post("/informes", data={"custodio_id": _custodios()[1][0], "tipo": "estado_general", "csrf": _csrf(c, "/mis-bienes")})
    inf_url = r.headers["location"]
    html = c.get(inf_url).text
    assert _custodios()[0][2] in html and _custodios()[1][2] not in html


def test_custodio_no_ve_informes_ajenos(app):
    limitador.reiniciar_todo()
    an = _login(app, "analista")
    r = an.post("/informes", data={"custodio_id": _custodios()[1][0], "tipo": "criticos", "csrf": _csrf(an, "/custodios")})
    url = r.headers["location"]
    cu = _login(app, _activar_custodio(0))
    assert cu.get(url).status_code == 404
    assert cu.get(url + "/descargar.pdf").status_code == 404


def test_analista_flujo_informe_exportacion_y_revision(app):
    limitador.reiniciar_todo()
    an = _login(app, "analista")
    cid = _custodios()[2][0]
    assert an.get(f"/custodios/{cid}").status_code == 200
    r = an.post("/informes", data={"custodio_id": cid, "tipo": "estado_general", "csrf": _csrf(an, "/custodios")})
    url = r.headers["location"]
    pag = an.get(url).text
    assert "Fundamentado" in pag and 'class="cita"' in pag
    cod = re.search(r'data-cod="([^"]+)"', pag).group(1)
    assert cod in an.get(f"{url}/evidencia/{cod}").text
    assert an.get(f"{url}/descargar.docx").content[:2] == b"PK"
    assert an.get(f"{url}/descargar.pdf").content[:4] == b"%PDF"
    an.post(f"{url}/revisar", data={"csrf": _csrf(an, "/custodios")})
    assert "Revisado por una persona" in an.get(url).text


def test_admin_totp_y_auditoria_solo_para_admin(app):
    limitador.reiniciar_todo()
    c = TestClient(app, base_url="http://testserver", follow_redirects=False)
    r = c.post("/login", data={"identificacion": "admin", "clave": CLAVE, "csrf": _csrf(c)})
    assert r.headers["location"] == "/mfa/configurar"
    assert c.get("/admin/auditoria").headers["location"] == "/login"  # aun sin segundo factor
    page = c.get("/mfa/configurar").text
    secreto = re.search(r"<code>([A-Z2-7]{16,})</code>", page).group(1)
    r = c.post("/mfa/configurar", data={"codigo": pyotp.TOTP(secreto).now(), "csrf": _csrf(c, "/mfa/configurar")})
    assert r.headers["location"] == "/"
    html = c.get("/admin/auditoria").text
    assert "Bitácora de auditoría" in html and "login_ok" in html
    assert "íntegra" in c.get("/admin").text
    with sesion("admin") as s:  # inmutabilidad en la base de datos
        from sqlalchemy import text
        with pytest.raises(Exception, match="solo insercion"):
            s.execute(text("UPDATE auditoria SET accion='x' WHERE id=1"))
    with sesion("admin") as s:
        with pytest.raises(Exception, match="solo insercion"):
            s.execute(text("DELETE FROM auditoria"))


def test_activacion_solo_con_codigo_valido(app):
    limitador.reiniciar_todo()
    an = _login(app, "analista")
    cid, ident, _ = _custodios()[5]
    c = TestClient(app, follow_redirects=False)
    datos = {"identificacion": ident, "codigo": "AAAA-BBBB-CCCC", "clave": CLAVE, "clave2": CLAVE}
    assert c.post("/activar", data={**datos, "csrf": _csrf(c, "/activar")}).status_code == 400
    an.post(f"/custodios/{cid}/activacion", data={"csrf": _csrf(an, "/custodios")})
    codigo = re.search(r'class="codigo">([0-9A-F\-]+)<', an.get(f"/custodios/{cid}").text).group(1)
    r = c.post("/activar", data={**datos, "codigo": codigo, "csrf": _csrf(c, "/activar")})
    assert r.status_code == 303
    assert c.post("/activar", data={**datos, "codigo": codigo, "csrf": _csrf(c, "/activar")}).status_code == 400
    corta = {**datos, "codigo": codigo, "clave": "corta", "clave2": "corta"}
    assert c.post("/activar", data={**corta, "csrf": _csrf(c, "/activar")}).status_code == 400


def test_importacion_web_con_filas_rechazadas(app):
    limitador.reiniciar_todo()
    an = _login(app, "analista")
    csv = ("Código Bien,Descripción,Estado,Cédula Custodio,Custodio Actual,Valor Contable\n"
           "TST-1,Mesa,Bueno,9990000001,Nuevo Custodio,100\nTST-2,Silla,Pésimo,9990000001,Nuevo Custodio,50\n")
    r = an.post("/importar", data={"csrf": _csrf(an, "/importar")},
                files={"archivo": ("x.csv", csv.encode(), "text/csv")})
    assert r.status_code == 200 and "1 filas importadas" in r.text and "estado no reconocido" in r.text


def test_firma_movil_otp_y_un_solo_uso(app):
    import base64
    import io

    from PIL import Image, ImageDraw

    limitador.reiniciar_todo()
    an = _login(app, "analista")
    cid = _custodios()[3][0]
    url = an.post("/informes", data={"custodio_id": cid, "tipo": "criticos", "csrf": _csrf(an, "/custodios")}).headers["location"]
    an.post(f"{url}/firma/b", data={"csrf": _csrf(an, "/custodios")})
    page = an.get(url).text
    enlace = re.search(r'class="url">([^<]+)<', page).group(1)
    otp = re.search(r'class="codigo">(\d{6})<', page).group(1)
    token = enlace.rsplit("/", 1)[1]
    movil = TestClient(app, base_url="http://testserver", follow_redirects=False)  # sin sesion
    assert "Firme aquí" in movil.get(f"/f/{token}").text
    im = Image.new("RGB", (600, 240), "white")
    ImageDraw.Draw(im).line([(30, 200), (200, 40), (350, 180), (560, 60)], fill="black", width=5)
    b = io.BytesIO()
    im.save(b, "PNG")
    png = "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()
    tk = _csrf(movil, f"/f/{token}")
    assert movil.post(f"/f/{token}", data={"csrf": tk, "otp": "000000", "trazo_b64": png}).status_code == 303
    r = movil.post(f"/f/{token}", data={"csrf": tk, "otp": otp, "trazo_b64": png})
    assert r.status_code == 200 and "Firma registrada" in r.text
    assert movil.get(f"/f/{token}").status_code == 410  # un solo uso
    assert "en revision" in an.get(url).text
    with sesion("admin") as s:
        acc = {a for a in s.scalars(select(Auditoria.accion))}
        assert {"firma_b_registrada", "firma_b_otp_fallido"} <= acc
