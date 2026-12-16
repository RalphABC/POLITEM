"""Interfaces (puertos) que el nucleo usa; la infraestructura las implementa (RNF-07, RNF-09)."""
from typing import Protocol


class LLMProvider(Protocol):
    def generar(self, prompt: str) -> str: ...


class Embedder(Protocol):
    def embed(self, textos: list[str]) -> list[list[float]]: ...


class FuenteBienes(Protocol):
    """Adaptador de la fuente de datos (hoy exportacion CSV/XLSX de eSByE)."""

    def leer(self, ruta: str): ...
