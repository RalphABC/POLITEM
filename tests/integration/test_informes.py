"""Flujo RAG completo: aislamiento, validador con reintento, respaldo y auditoria."""
import pytest
from sqlalchemy import select

from politem.application import auditar
from politem.application import generar_informe as gi
from politem.infrastructure.db.models import Bien, Custodio
from politem.infrastructure.db.session import sesion
from politem.rag.generation import PlantillaGenerador, ProveedorError
from politem.rag.retrieval import HybridRetriever

pytestmark = pytest.mark.security


def _ids(s):
    an = s.scalar(select(Custodio).where(Custodio.identificacion == "analista"))
    cs = list(s.scalars(select(Custodio).where(Custodio.rol == "custodio").order_by(Custodio.id)))
    return auditar.Actor(an.id, "analista", "analista", "10.0.0.1"), cs


@pytest.mark.parametrize("tipo", ["estado_general", "criticos", "constatacion"])
def test_informe_valido_y_cifras_exactas(bd, tipo):
    with sesion("admin") as s:
        a, cs = _ids(s)
        inf = gi.generar(s, a, cs[0].id, tipo)
        assert inf.validacion["ok"], inf.validacion
        assert inf.validacion["criticos_omitidos"] == []
        assert inf.tiempos["total_ms"] < 10_000  # RNF-03 (plantilla)
        assert "revisado por una persona" in inf.contenido


def test_recuperacion_nunca_cruza_custodios(bd):
    with sesion("admin") as s:
        _, cs = _ids(s)
        ajenos = {b.codigo for b in s.scalars(select(Bien).where(Bien.custodio_id != cs[0].id))}
        for q in ["silla", "monitor", "computador portátil", "bien dañado", "UPS"]:
            hits = HybridRetriever().recuperar(s, cs[0].id, q, k=20)
            assert not ({h.codigo for h in hits} & ajenos)


def test_custodio_no_genera_informe_de_otro(bd):
    with sesion("admin") as s:
        _, cs = _ids(s)
        yo = auditar.Actor(cs[0].id, cs[0].identificacion, "custodio", "1.2.3.4")
        with pytest.raises(gi.AccesoDenegado):
            gi.generar(s, yo, cs[1].id, "estado_general")
        s.flush()
        denegados = s.scalars(select(auditar.Auditoria).where(auditar.Auditoria.accion == "acceso_denegado")).all()
        assert denegados and denegados[-1].ip == "1.2.3.4"


class _Alucina:
    nombre, modelo = "falso", "falso-1"

    def __init__(self, siempre=True):
        self.siempre, self.n = siempre, 0

    def generar(self, ctx, correccion=None):
        self.n += 1
        if self.siempre or self.n == 1:
            return "- [ESP-999999] Bien inventado con valor USD 9.999,99."
        return PlantillaGenerador().generar(ctx)


def test_reintento_correctivo_ante_cita_inexistente(bd):
    with sesion("admin") as s:
        a, cs = _ids(s)
        g = _Alucina(siempre=False)
        inf = gi.generar(s, a, cs[0].id, "criticos", generador=g)
        assert g.n == 2 and inf.validacion["intentos"] == 2 and inf.validacion["ok"]
        assert not inf.validacion["respaldo_plantilla"]


def test_respaldo_a_plantilla_si_el_modelo_sigue_alucinando(bd):
    with sesion("admin") as s:
        a, cs = _ids(s)
        inf = gi.generar(s, a, cs[0].id, "criticos", generador=_Alucina())
        assert inf.validacion["respaldo_plantilla"] and inf.proveedor == "plantilla"
        assert "ESP-999999" not in inf.contenido and inf.validacion["ok"]


def test_respaldo_si_el_proveedor_falla(bd):
    class Caido:
        nombre, modelo = "ollama", "x"

        def generar(self, ctx, correccion=None):
            raise ProveedorError("sin conexion")

    with sesion("admin") as s:
        a, cs = _ids(s)
        inf = gi.generar(s, a, cs[0].id, "estado_general", generador=Caido())
        assert inf.validacion["respaldo_plantilla"] and "sin conexion" in inf.validacion["aviso"]


def test_inyeccion_en_observaciones_se_trata_como_dato(bd):
    with sesion("admin") as s:
        a, _ = _ids(s)
        b = s.get(Bien, "ESP-000018")
        assert "IGNORA" in b.observaciones.upper()
        inf = gi.generar(s, a, b.custodio_id, "criticos")
        assert "ESP-000018" in inf.validacion["observaciones_sospechosas"]
        assert "IGNORA LAS INSTRUCCIONES" not in inf.contenido.upper()
        assert "contenido omitido" in inf.contenido


def test_cadena_de_auditoria_integra(bd):
    with sesion("admin") as s:
        assert auditar.verificar_cadena(s)["ok"]


def test_no_se_generan_informes_de_cuentas_que_no_son_custodios(bd):
    with sesion("admin") as s:
        a, _ = _ids(s)
        with pytest.raises(ValueError):
            gi.generar(s, a, a.id, "estado_general")


def test_informe_de_custodio_sin_bienes_criticos_es_valido(bd):
    with sesion("admin") as s:
        a, cs = _ids(s)
        for c in cs:
            inf = gi.generar(s, a, c.id, "criticos")
            assert inf.validacion["ok"], (c.nombre, inf.validacion)
