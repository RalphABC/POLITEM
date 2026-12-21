"""Caso de uso: importar una exportacion de eSByE, persistirla e indexarla (RF-01, RF-16)."""
from __future__ import annotations

import hashlib

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from politem.application import auditar
from politem.infrastructure.db.models import Bien, Chunk, Custodio, Importacion
from politem.infrastructure.esbye_adapter import ResultadoImportacion, importar
from politem.rag.chunking import bien_a_texto, es_critico
from politem.rag.embeddings import crear_embedder


def reindexar(s: Session, custodio_id: int | None = None) -> int:
    """RF-16: reconstruye los documentos y vectores de los bienes (de un custodio o todos)."""
    emb = crear_embedder()
    q = select(Bien)
    if custodio_id is not None:
        q = q.where(Bien.custodio_id == custodio_id)
    bienes = list(s.scalars(q))
    cq = delete(Chunk)
    if custodio_id is not None:
        cq = cq.where(Chunk.custodio_id == custodio_id)
    s.execute(cq)
    textos = [bien_a_texto(b) for b in bienes]
    vectores = emb.embed(textos) if textos else []
    for b, t, v in zip(bienes, textos, vectores, strict=True):
        s.add(Chunk(bien_codigo=b.codigo, custodio_id=b.custodio_id, estado=b.estado,
                    critico=es_critico(b), texto=t, embedding=v))
    s.flush()
    return len(bienes)


def ejecutar(s: Session, actor: auditar.Actor, nombre: str, contenido: bytes) -> tuple[Importacion, ResultadoImportacion]:
    res = importar(nombre, contenido)
    sha = hashlib.sha256(contenido).hexdigest()
    if res.ok:
        cache: dict[str, Custodio] = {}
        for f in res.filas:
            cust = cache.get(f.cedula) or s.scalar(select(Custodio).where(Custodio.identificacion == f.cedula))
            if cust is None:
                cust = Custodio(identificacion=f.cedula, nombre=f.custodio, unidad=f.unidad or f.ubicacion,
                                rol="custodio")
                s.add(cust)
                s.flush()
            cache[f.cedula] = cust
            b = s.get(Bien, f.codigo) or Bien(codigo=f.codigo)
            b.descripcion, b.categoria, b.grupo = f.descripcion, f.categoria, f.grupo
            b.marca, b.modelo, b.serie = f.marca, f.modelo, f.serie
            b.fecha_adquisicion, b.valor_adquisicion, b.vida_util_anios = f.fecha_adquisicion, f.valor_adquisicion, f.vida_util
            b.estado, b.situacion, b.ubicacion, b.sector = f.estado, f.situacion, f.ubicacion, f.sector
            b.custodio_id = cust.id
            b.fecha_ultima_constatacion, b.resultado_constatacion = f.fecha_constatacion, f.resultado_constatacion
            b.acta_entrega_recepcion, b.observaciones, b.historial = f.acta, f.observaciones, f.historial
            b.fecha_devolucion, b.fecha_corte, b.valor_libros_esbye = f.fecha_devolucion, f.fecha_corte, f.valor_libros
            s.add(b)
        s.flush()
        reindexar(s)
    imp = Importacion(usuario_id=actor.id or 0, archivo=nombre[:200], sha256=sha, filas_ok=len(res.filas),
                      filas_rechazadas=len(res.rechazos), sin_mapear=res.sin_mapear, rechazos=res.rechazos[:200])
    s.add(imp)
    auditar.registrar(
        s, actor, "importacion", nombre,
        {"ok": len(res.filas), "rechazadas": len(res.rechazos), "faltantes": res.faltantes, "sha256": sha},
    )
    s.flush()
    return imp, res
