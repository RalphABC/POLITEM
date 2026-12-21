"""Fragmentacion: un documento de texto por bien, con metadatos (Tabla 4)."""
from __future__ import annotations

from politem.infrastructure.db.models import Bien

CRITICOS_SITUACION = {"Para baja", "No ubicado"}


def es_critico(b: Bien) -> bool:
    return b.estado == "Malo" or b.situacion in CRITICOS_SITUACION or b.resultado_constatacion == "No ubicado"


def bien_a_texto(b: Bien) -> str:
    partes = [
        f"Bien {b.codigo}: {b.descripcion}.",
        f"Categoria {b.categoria}." if b.categoria else "",
        f"Marca {b.marca} modelo {b.modelo} serie {b.serie}." if b.marca or b.modelo else "",
        f"Estado de conservacion {b.estado}. Situacion {b.situacion}.",
        f"Ubicacion {b.ubicacion}." if b.ubicacion else "",
        f"Constatacion {b.resultado_constatacion}"
        + (f" el {b.fecha_ultima_constatacion.isoformat()}." if b.fecha_ultima_constatacion else "."),
        f"Acta {b.acta_entrega_recepcion}." if b.acta_entrega_recepcion else "",
        f"Observaciones: {b.observaciones}" if b.observaciones else "",
    ]
    return " ".join(p for p in partes if p)
