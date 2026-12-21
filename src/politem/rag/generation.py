"""Generacion (patron Strategy + Factory): plantilla determinista u Ollama (modelo local cuantizado)."""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

import httpx

from politem.config import Settings, get_settings
from politem.rag.prompts import ConstructorPrompt
from politem.rag.retrieval import Hit
from politem.rag.seguridad_datos import sanear

TIPOS = {
    "estado_general": "Estado general de los bienes asignados",
    "criticos": "Bienes críticos y candidatos a baja",
    "constatacion": "Situación de la constatación física",
    "consulta": "Consulta en lenguaje natural",
}


class ProveedorError(RuntimeError):
    pass


def usd(v: Decimal) -> str:
    s = f"{Decimal(v):,.2f}"  # 1,234.56
    return "USD " + s.replace(",", "_").replace(".", ",").replace("_", ".")


@dataclass
class ContextoInforme:
    tipo: str
    cifras: object  # application.estadisticas.Cifras
    bienes: dict[str, dict]  # codigo -> datos del bien (ya calculados y saneados)
    obligatorios: list[str]
    hits: list[Hit] = field(default_factory=list)
    pregunta: str = ""
    dias_vencida: int = 365


def _linea_bien(d: dict) -> str:
    extra = f" Obs.: {d['observaciones']}" if d.get("observaciones") else ""
    return (f"- [{d['codigo']}] {d['descripcion']}: estado {d['estado']}, situación {d['situacion']}, "
            f"constatación {d['resultado_constatacion']}"
            + (f" ({d['fecha_ultima_constatacion']})" if d.get("fecha_ultima_constatacion") else "")
            + f", valor en libros {usd(d['valor_libros'])}.{extra}")


class PlantillaGenerador:
    """Respaldo determinista: siempre disponible, cumple el validador por construccion."""

    nombre = "plantilla"
    modelo = "plantilla-determinista"

    def generar(self, ctx: ContextoInforme, correccion: str | None = None) -> str:
        c = ctx.cifras
        b = ctx.bienes
        L: list[str] = []
        if ctx.tipo == "consulta":
            L.append("## Resultados de la consulta")
            L.append(f"Consulta: {sanear(ctx.pregunta, 300)[0]}")
            if not ctx.hits:
                L.append("- No se encontraron bienes relacionados en los registros del custodio.")
            for h in ctx.hits:
                if h.codigo in b:
                    L.append(_linea_bien(b[h.codigo]))
            return "\n".join(L)
        if ctx.tipo == "estado_general":
            L += ["## Resumen verificado",
                  f"- Total de bienes asignados: {c.total_bienes} bienes.",
                  f"- Valor de adquisición: {usd(c.valor_adquisicion)}.",
                  f"- Depreciación acumulada (lineal, residual 10 %): {usd(c.depreciacion_acumulada)}.",
                  f"- Valor en libros: {usd(c.valor_libros)}.",
                  "- Por estado de conservación: "
                  + ", ".join(f"{k}: {v}" for k, v in sorted(c.por_estado.items())) + ".",
                  "- Por situación: " + ", ".join(f"{k}: {v}" for k, v in sorted(c.por_situacion.items())) + "."]
            L.append(f"\n## Bienes que requieren atención ({len(c.criticos)} bienes)")
            L += [_linea_bien(b[k]) for k in c.criticos] or ["- No hay bienes críticos."]
            L.append("\n## Constatación física")
            L.append(f"- Con constatación vencida (más de {ctx.dias_vencida} días o sin registro): "
                     f"{len(c.vencidos)} bienes.")
            L.append(f"- Con constatación pendiente: {len(c.pendientes)} bienes.")
        elif ctx.tipo == "criticos":
            L.append(f"## Bienes críticos ({len(c.criticos)} bienes)")
            L += [_linea_bien(b[k]) for k in c.criticos] or ["- No hay bienes críticos."]
            L.append("\n## Resumen")
            L.append(f"- En mal estado: {len(c.mal_estado)} bienes.")
            L.append(f"- Para baja: {len(c.para_baja)} bienes.")
            L.append(f"- No ubicados: {len(c.no_ubicados)} bienes.")
            L.append(f"- Valor en libros de los bienes críticos: {usd(c.valor_libros_criticos)}.")
        elif ctx.tipo == "constatacion":
            for titulo, ids in (("No ubicados", c.no_ubicados), ("Con constatación vencida", c.vencidos),
                                ("Con constatación pendiente", c.pendientes)):
                L.append(f"## {titulo} ({len(ids)} bienes)")
                L += [_linea_bien(b[k]) for k in ids] or ["- Ninguno."]
                L.append("")
        return "\n".join(L).rstrip()


class OllamaGenerador:
    nombre = "ollama"

    def __init__(self, cfg: Settings):
        self.cfg = cfg
        self.modelo = cfg.ollama_model

    def _prompt(self, ctx: ContextoInforme, correccion: str | None) -> str:
        c = ctx.cifras
        cif = [f"total_bienes={c.total_bienes}", f"valor_adquisicion={usd(c.valor_adquisicion)}",
               f"depreciacion_acumulada={usd(c.depreciacion_acumulada)}", f"valor_en_libros={usd(c.valor_libros)}",
               f"criticos={len(c.criticos)} bienes", f"constatacion_vencida={len(c.vencidos)} bienes",
               f"pendientes={len(c.pendientes)} bienes", f"no_ubicados={len(c.no_ubicados)} bienes"]
        docs = {k: _linea_bien(ctx.bienes[k]) for k in dict.fromkeys(ctx.obligatorios + [h.codigo for h in ctx.hits])
                if k in ctx.bienes}
        p = ConstructorPrompt().tipo(TIPOS[ctx.tipo]).cifras(cif).obligatorios(ctx.obligatorios).contexto(docs)
        if ctx.pregunta:
            p.pregunta(ctx.pregunta)
        if correccion:
            p.correccion(correccion)
        return p.construir()

    def generar(self, ctx: ContextoInforme, correccion: str | None = None) -> str:
        try:
            r = httpx.post(
                f"{self.cfg.ollama_url}/api/generate", timeout=self.cfg.ollama_timeout,
                json={"model": self.cfg.ollama_model, "prompt": self._prompt(ctx, correccion), "stream": False,
                      "options": {"temperature": 0.1}},
            )
            r.raise_for_status()
            return str(r.json()["response"]).strip()
        except (httpx.HTTPError, KeyError, ValueError) as e:
            raise ProveedorError(f"Ollama no disponible: {e}") from e


def crear_generador(cfg: Settings | None = None):
    cfg = cfg or get_settings()
    return OllamaGenerador(cfg) if cfg.llm_provider == "ollama" else PlantillaGenerador()
