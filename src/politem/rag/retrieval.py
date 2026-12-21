"""Recuperacion hibrida (Tabla 4): filtro SQL OBLIGATORIO por custodio + texto completo + vectores,
fusionados con Reciprocal Rank Fusion (RF-07, RF-08)."""
from __future__ import annotations

import math
from dataclasses import dataclass

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from politem.config import get_settings
from politem.infrastructure.db.models import Chunk
from politem.rag.embeddings import coseno, crear_embedder, tokens
from politem.rag.rrf import rrf


@dataclass
class Hit:
    codigo: str
    texto: str
    puntaje_rrf: float
    rango_lexico: int | None = None
    rango_vectorial: int | None = None


def _bm25(consulta: list[str], docs: dict[str, list[str]], k1: float = 1.5, b: float = 0.75) -> list[str]:
    n = len(docs) or 1
    prom = sum(len(d) for d in docs.values()) / n or 1.0
    df: dict[str, int] = {}
    for d in docs.values():
        for t in set(d):
            df[t] = df.get(t, 0) + 1
    puntajes: dict[str, float] = {}
    for cod, d in docs.items():
        sc = 0.0
        for t in set(consulta):
            f = d.count(t)
            if not f:
                continue
            idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
            sc += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * len(d) / prom))
        if sc > 0:
            puntajes[cod] = sc
    return sorted(puntajes, key=lambda c: (-puntajes[c], c))


class HybridRetriever:
    def __init__(self, embedder=None):
        self.embedder = embedder or crear_embedder()

    def _vec_consulta(self, q: str) -> list[float]:
        try:
            return self.embedder.embed([q], consulta=True)[0]  # type: ignore[call-arg]
        except TypeError:
            return self.embedder.embed([q])[0]

    def recuperar(self, s: Session, custodio_id: int, consulta: str, k: int = 8, pool: int = 30) -> list[Hit]:
        """`custodio_id` es obligatorio: no existe ruta de recuperacion sin filtro por custodio."""
        if not isinstance(custodio_id, int) or isinstance(custodio_id, bool):
            raise ValueError("el filtro por custodio es obligatorio")
        qv = self._vec_consulta(consulta)
        if get_settings().es_postgres:
            lex, vec, textos = self._pg(s, custodio_id, consulta, qv, pool)
        else:
            lex, vec, textos = self._portable(s, custodio_id, consulta, qv, pool)
        fusion = rrf([lex, vec])[:k]
        return [
            Hit(c, textos[c], 0.0,
                lex.index(c) + 1 if c in lex else None, vec.index(c) + 1 if c in vec else None)
            for c in fusion
        ]

    # --- implementacion portable (SQLite): el filtro por custodio es la consulta SQL base
    def _portable(self, s, custodio_id, consulta, qv, pool):
        filas = s.execute(
            select(Chunk.bien_codigo, Chunk.texto, Chunk.embedding).where(Chunk.custodio_id == custodio_id)
        ).all()
        textos = {c: t for c, t, _ in filas}
        lex = _bm25(tokens(consulta, True), {c: tokens(t, True) for c, t, _ in filas})[:pool]
        sims = {c: coseno(qv, e) for c, _, e in filas if e}
        vec = sorted(sims, key=lambda c: (-sims[c], c))[:pool]
        return lex, vec, textos

    # --- implementacion PostgreSQL: FTS (ts_rank_cd) + pgvector (<=>, indice HNSW)
    def _pg(self, s, custodio_id, consulta, qv, pool):  # pragma: no cover - requiere PostgreSQL
        lex_rows = s.execute(text(
            "SELECT bien_codigo, texto FROM chunk WHERE custodio_id = :c "
            "AND tsv @@ plainto_tsquery('spanish', :q) "
            "ORDER BY ts_rank_cd(tsv, plainto_tsquery('spanish', :q)) DESC LIMIT :n"),
            {"c": custodio_id, "q": consulta, "n": pool}).all()
        vlit = "[" + ",".join(f"{x:.6f}" for x in qv) + "]"
        vec_rows = s.execute(text(
            "SELECT bien_codigo, texto FROM chunk WHERE custodio_id = :c "
            "ORDER BY embedding <=> CAST(:v AS vector) LIMIT :n"),
            {"c": custodio_id, "v": vlit, "n": pool}).all()
        textos = {c: t for c, t in [*lex_rows, *vec_rows]}
        return [c for c, _ in lex_rows], [c for c, _ in vec_rows], textos
