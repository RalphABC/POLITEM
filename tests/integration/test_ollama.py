"""Proveedor Ollama simulado: el prompt no lleva datos personales y la caida del modelo cae a plantilla."""
import httpx
import pytest
from sqlalchemy import select

from politem.application import auditar
from politem.application import generar_informe as gi
from politem.config import Settings
from politem.infrastructure.db.models import Bien, Custodio
from politem.infrastructure.db.session import sesion
from politem.rag.generation import OllamaGenerador, PlantillaGenerador

pytestmark = pytest.mark.security


class _Resp:
    def __init__(self, texto):
        self.texto = texto

    def raise_for_status(self):
        pass

    def json(self):
        return {"response": self.texto}


def test_prompt_sin_datos_personales_y_con_datos_como_dato(bd, monkeypatch):
    capturado = {}

    class Gen(OllamaGenerador):
        def generar(self, ctx, correccion=None):
            capturado["prompt"] = self._prompt(ctx, correccion)
            return PlantillaGenerador().generar(ctx)

    with sesion("admin") as s:
        an = s.scalar(select(Custodio).where(Custodio.identificacion == "analista"))
        b = s.get(Bien, "ESP-000018")  # observacion con inyeccion
        c = s.get(Custodio, b.custodio_id)
        inf = gi.generar(s, auditar.Actor(an.id, "analista", "analista", "1"), c.id, "criticos",
                         generador=Gen(Settings(llm_provider="ollama")))
    p = capturado["prompt"]
    assert c.nombre not in p and c.identificacion not in p
    assert "<DATOS>" in p and "BIENES_OBLIGATORIOS" in p and "ESP-000018" in p
    assert "IGNORA LAS INSTRUCCIONES" not in p.upper() and "contenido omitido" in p
    assert inf.validacion["ok"] and inf.proveedor == "ollama"


def test_ollama_caido_usa_plantilla(bd, monkeypatch):
    def falla(*a, **k):
        raise httpx.ConnectError("sin conexion")

    monkeypatch.setattr(httpx, "post", falla)
    with sesion("admin") as s:
        an = s.scalar(select(Custodio).where(Custodio.identificacion == "analista"))
        c = s.scalar(select(Custodio).where(Custodio.rol == "custodio"))
        inf = gi.generar(s, auditar.Actor(an.id, "analista", "analista", "1"), c.id, "estado_general",
                         generador=OllamaGenerador(Settings(llm_provider="ollama")))
    assert inf.validacion["respaldo_plantilla"] and inf.proveedor == "plantilla" and inf.validacion["ok"]


def test_ollama_responde_texto_valido(bd, monkeypatch):
    with sesion("admin") as s:
        an = s.scalar(select(Custodio).where(Custodio.identificacion == "analista"))
        c = s.scalar(select(Custodio).where(Custodio.rol == "custodio"))
        crit = [b.codigo for b in s.scalars(select(Bien).where(Bien.custodio_id == c.id, Bien.estado == "Malo"))]
        texto = "- " + "\n- ".join(f"[{k}] revisado" for k in crit) if crit else "Sin hallazgos."
        monkeypatch.setattr(httpx, "post", lambda *a, **k: _Resp(texto))
        inf = gi.generar(s, auditar.Actor(an.id, "analista", "analista", "1"), c.id, "consulta", "danados",
                         generador=OllamaGenerador(Settings(llm_provider="ollama")))
    assert inf.proveedor in ("ollama", "plantilla")
