"""Embeddings (patron Strategy + Factory): hash (offline, determinista) o multilingual-e5."""
from __future__ import annotations

import hashlib
import math
import re
import unicodedata

from politem.config import Settings, get_settings
from politem.domain.ports import Embedder

_VACIAS = {"de", "la", "el", "en", "los", "las", "un", "una", "y", "o", "con", "por", "para", "que", "del", "al",
           "se", "es", "mi", "mis", "su", "sus", "bien", "bienes", "estado", "situacion", "tengo", "hay", "cuales",
           "cual", "mal", "como", "a", "lo"}


def tokens(texto: str, sin_vacias: bool = False) -> list[str]:
    s = unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()
    t = re.findall(r"[a-z0-9]+", s)
    return [w for w in t if w not in _VACIAS] if sin_vacias else t


class HashEmbedder:
    """Bolsa de palabras + n-gramas de caracteres hasheados a un espacio fijo (sin descargas)."""

    nombre = "hash-ngram"

    def __init__(self, dim: int = 256):
        self.dim = dim

    def _idx(self, tok: str) -> tuple[int, float]:
        h = int.from_bytes(hashlib.blake2b(tok.encode(), digest_size=8).digest(), "big")
        return h % self.dim, 1.0 if (h >> 63) & 1 else -1.0

    def embed(self, textos: list[str]) -> list[list[float]]:
        out = []
        for t in textos:
            v = [0.0] * self.dim
            for w in tokens(t):
                feats = [(w, 1.0)] + [(f"#{w[i:i+3]}", 0.5) for i in range(max(len(w) - 2, 0))]
                for f, peso in feats:
                    i, sg = self._idx(f)
                    v[i] += sg * peso
            n = math.sqrt(sum(x * x for x in v)) or 1.0
            out.append([x / n for x in v])
        return out


class E5Embedder:
    """multilingual-e5 via sentence-transformers (opcional: pip install politem[rag])."""

    def __init__(self, modelo: str):
        from sentence_transformers import SentenceTransformer

        self.nombre = modelo
        self._m = SentenceTransformer(modelo)

    def embed(self, textos: list[str], consulta: bool = False) -> list[list[float]]:
        pref = "query: " if consulta else "passage: "
        return self._m.encode([pref + t for t in textos], normalize_embeddings=True).tolist()


def crear_embedder(cfg: Settings | None = None) -> Embedder:
    cfg = cfg or get_settings()
    if cfg.embedding_provider == "e5":
        return E5Embedder(cfg.embedding_model)
    return HashEmbedder(cfg.embedding_dim)


def coseno(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=False))
