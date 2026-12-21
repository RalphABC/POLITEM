"""Calculo determinista de cifras por custodio (RF-03, RF-10, RNF-01). Nunca lo hace el LLM."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from politem.config import get_settings
from politem.domain.calculo import (
    _q,
    constatacion_vencida,
    depreciacion_acumulada,
    valor_en_libros,
)
from politem.infrastructure.db.models import Bien
from politem.rag.chunking import es_critico


@dataclass
class Cifras:
    fecha_corte: date
    total_bienes: int = 0
    valor_adquisicion: Decimal = Decimal("0.00")
    depreciacion_acumulada: Decimal = Decimal("0.00")
    valor_libros: Decimal = Decimal("0.00")
    por_estado: dict[str, int] = field(default_factory=dict)
    por_situacion: dict[str, int] = field(default_factory=dict)
    criticos: list[str] = field(default_factory=list)
    mal_estado: list[str] = field(default_factory=list)
    para_baja: list[str] = field(default_factory=list)
    no_ubicados: list[str] = field(default_factory=list)
    vencidos: list[str] = field(default_factory=list)  # constatacion vencida
    pendientes: list[str] = field(default_factory=list)
    por_bien: dict[str, dict] = field(default_factory=dict)  # codigo -> {dep, libros, vencida}
    valor_libros_criticos: Decimal = Decimal("0.00")

    def a_json(self) -> dict:
        return {
            "fecha_corte": self.fecha_corte.isoformat(), "total_bienes": self.total_bienes,
            "valor_adquisicion": str(self.valor_adquisicion),
            "depreciacion_acumulada": str(self.depreciacion_acumulada),
            "valor_libros": str(self.valor_libros), "por_estado": self.por_estado,
            "por_situacion": self.por_situacion, "criticos": self.criticos,
            "mal_estado": self.mal_estado, "para_baja": self.para_baja, "no_ubicados": self.no_ubicados,
            "vencidos": self.vencidos, "pendientes": self.pendientes,
        }

    def valores_verificados(self) -> set[Decimal]:
        """Cifras monetarias que el texto puede mencionar."""
        vals = {self.valor_adquisicion, self.depreciacion_acumulada, self.valor_libros,
                self.valor_libros_criticos}
        for d in self.por_bien.values():
            vals.add(d["valor_libros"])
            vals.add(d["depreciacion"])
            vals.add(d["valor_adquisicion"])
        return {_q(v) for v in vals}


def calcular(bienes: list[Bien], fecha_corte: date | None = None) -> Cifras:
    cfg = get_settings()
    fc = fecha_corte or date.today()
    resid = Decimal(str(cfg.valor_residual))
    c = Cifras(fecha_corte=fc)
    for b in bienes:
        fa = b.fecha_adquisicion or fc
        dep = depreciacion_acumulada(b.valor_adquisicion, b.vida_util_anios, fa, fc, resid)
        lib = valor_en_libros(b.valor_adquisicion, b.vida_util_anios, fa, fc, resid)
        venc = constatacion_vencida(b.fecha_ultima_constatacion, fc, cfg.dias_constatacion_vencida)
        c.total_bienes += 1
        c.valor_adquisicion += b.valor_adquisicion
        c.depreciacion_acumulada += dep
        c.valor_libros += lib
        c.por_estado[b.estado] = c.por_estado.get(b.estado, 0) + 1
        c.por_situacion[b.situacion] = c.por_situacion.get(b.situacion, 0) + 1
        if b.estado == "Malo":
            c.mal_estado.append(b.codigo)
        if b.situacion == "Para baja":
            c.para_baja.append(b.codigo)
        if b.situacion == "No ubicado" or b.resultado_constatacion == "No ubicado":
            c.no_ubicados.append(b.codigo)
        if es_critico(b):
            c.criticos.append(b.codigo)
        if venc:
            c.vencidos.append(b.codigo)
        if b.resultado_constatacion == "Pendiente":
            c.pendientes.append(b.codigo)
        c.por_bien[b.codigo] = {
            "depreciacion": dep, "valor_libros": lib, "valor_adquisicion": _q(b.valor_adquisicion),
            "vencida": venc,
        }
    c.valor_libros_criticos = _q(sum((c.por_bien[k]["valor_libros"] for k in c.criticos), Decimal("0.00")))
    c.valor_adquisicion = _q(c.valor_adquisicion)
    c.depreciacion_acumulada = _q(c.depreciacion_acumulada)
    c.valor_libros = _q(c.valor_libros)
    return c
