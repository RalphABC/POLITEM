"""Facade: una sola operacion «generar informe» que orquesta todo el flujo RAG (RF-04..RF-09)."""
from __future__ import annotations

import hashlib
import time
from datetime import date

from sqlalchemy.orm import Session

from politem.application import auditar, estadisticas
from politem.config import get_settings
from politem.infrastructure.db.models import Bien, Custodio, Informe, ahora
from politem.infrastructure.repositories.bienes import BienRepository
from politem.rag import seguridad_datos
from politem.rag.generation import (
    TIPOS,
    ContextoInforme,
    PlantillaGenerador,
    ProveedorError,
    crear_generador,
    usd,
)
from politem.rag.retrieval import HybridRetriever
from politem.rag.validator import validar


class AccesoDenegado(PermissionError):
    pass


def _dato_bien(b: Bien, c: estadisticas.Cifras) -> dict:
    obs, sosp = seguridad_datos.sanear(b.observaciones, 300)
    return {
        "codigo": b.codigo, "descripcion": seguridad_datos.sanear(b.descripcion, 200)[0], "estado": b.estado,
        "situacion": b.situacion, "ubicacion": b.ubicacion, "marca": b.marca, "serie": b.serie,
        "resultado_constatacion": b.resultado_constatacion,
        "fecha_ultima_constatacion": b.fecha_ultima_constatacion.isoformat() if b.fecha_ultima_constatacion else "",
        "valor_libros": c.por_bien[b.codigo]["valor_libros"], "observaciones": obs, "sospechoso": sosp,
        "acta": b.acta_entrega_recepcion,
    }


def _obligatorios(tipo: str, c: estadisticas.Cifras) -> list[str]:
    if tipo in ("estado_general", "criticos"):
        return list(c.criticos)
    if tipo == "constatacion":
        return list(dict.fromkeys(c.no_ubicados + c.vencidos + c.pendientes))
    return []


def _encabezado(cust: Custodio, tipo: str, fc: date, autor: str) -> str:
    return (f"# {TIPOS[tipo]}\n**Custodio:** {cust.nombre} (C.I. {cust.identificacion})  \n"
            f"**Unidad:** {cust.unidad or '—'}  \n**Fecha de corte:** {fc.isoformat()}  \n"
            f"**Elaborado por:** {autor}\n")


def generar(s: Session, actor: auditar.Actor, custodio_id: int, tipo: str, pregunta: str = "",
            fecha_corte: date | None = None, generador=None) -> Informe:
    t0 = time.perf_counter()
    if tipo not in TIPOS:
        raise ValueError("tipo de informe no valido")
    if actor.rol == "custodio" and actor.id != custodio_id:
        auditar.registrar(s, actor, "acceso_denegado", f"informe:custodio/{custodio_id}", {"tipo": tipo})
        raise AccesoDenegado("Un custodio solo puede generar informes de sus propios bienes")
    cust = s.get(Custodio, custodio_id)
    if cust is None or cust.rol != "custodio":
        raise ValueError("custodio no encontrado")
    if tipo == "consulta" and not pregunta.strip():
        raise ValueError("la consulta requiere una pregunta")
    cfg = get_settings()
    bienes = BienRepository(s).por_custodio(custodio_id)  # filtro obligatorio por custodio
    c = estadisticas.calcular(bienes, fecha_corte)
    datos = {b.codigo: _dato_bien(b, c) for b in bienes}
    oblig = _obligatorios(tipo, c)

    t1 = time.perf_counter()
    hits = HybridRetriever().recuperar(
        s, custodio_id, pregunta if tipo == "consulta" else TIPOS[tipo], k=8 if tipo == "consulta" else 5)
    t_rec = time.perf_counter() - t1
    ctx = ContextoInforme(tipo, c, datos, oblig, hits, pregunta, cfg.dias_constatacion_vencida)

    montos = c.valores_verificados()
    conteos = {0, 1, c.total_bienes, len(c.criticos), len(c.vencidos), len(c.pendientes), len(c.no_ubicados),
               len(c.mal_estado), len(c.para_baja), len(hits), *c.por_estado.values(), *c.por_situacion.values()}
    validos = set(datos)
    exigir = bool(hits) if tipo == "consulta" else bool(oblig)
    gen = generador or crear_generador()
    t2 = time.perf_counter()
    intentos, respaldo, aviso, cuerpo, val = 0, False, "", "", None
    problemas = None
    try:
        for intentos in (1, 2):  # noqa: B007 - un unico reintento correctivo
            cuerpo = gen.generar(ctx, problemas)
            val = validar(cuerpo, validos, montos, conteos, oblig, exigir_citas=exigir)
            if val.ok:
                break
            problemas = val.problemas()
        else:
            raise ProveedorError("el texto generado no supero la validacion")
    except ProveedorError as e:
        respaldo, aviso = True, str(e)
    if respaldo:
        gen = PlantillaGenerador()
        cuerpo = gen.generar(ctx)
        val = validar(cuerpo, validos, montos, conteos, oblig, exigir_citas=exigir)
    t_gen = time.perf_counter() - t2

    citadas = list(val.citas)
    evid_cod = list(dict.fromkeys(citadas + [h.codigo for h in hits]))
    evidencias = [
        {**{k: v for k, v in datos[k].items() if k != "valor_libros"}, "valor_libros": str(datos[k]["valor_libros"]),
         "citado": k in citadas}
        for k in evid_cod if k in datos
    ]
    sospechosos = [k for k, d in datos.items() if d["sospechoso"]]
    validacion = {**val.a_json(), "intentos": intentos, "respaldo_plantilla": respaldo, "aviso": aviso,
                  "observaciones_sospechosas": sospechosos}
    autor = actor.identificacion
    pie = ("\n\n---\n*Informe generado automáticamente a partir de la exportación de eSByE. "
           "Debe ser revisado por una persona antes de su uso oficial.*")
    contenido = _encabezado(cust, tipo, c.fecha_corte, autor) + "\n" + cuerpo + pie
    total = time.perf_counter() - t0
    inf = Informe(
        custodio_id=custodio_id, tipo=tipo, pregunta=pregunta, contenido=contenido, evidencias=evidencias,
        cifras=c.a_json(), validacion=validacion, proveedor=gen.nombre, modelo=gen.modelo,
        tiempos={"recuperacion_ms": round(t_rec * 1000), "generacion_ms": round(t_gen * 1000),
                 "total_ms": round(total * 1000)},
        creado_por_id=actor.id or 0, creado_en=ahora(),
    )
    s.add(inf)
    s.flush()
    auditar.registrar(s, actor, "informe_generado", f"informe/{inf.id}",
                      {"custodio_id": custodio_id, "tipo": tipo, "valido": val.ok, "respaldo": respaldo,
                       "proveedor": gen.nombre, "ms": round(total * 1000),
                       "bienes_consultados": len(datos)})
    return inf


def marcar_revisado(s: Session, actor: auditar.Actor, informe_id: int) -> Informe:
    inf = s.get(Informe, informe_id)
    if inf is None:
        raise ValueError("informe no encontrado")
    if actor.rol not in ("analista", "admin"):
        auditar.registrar(s, actor, "acceso_denegado", f"informe/{informe_id}/revisar")
        raise AccesoDenegado("Solo el personal de la Unidad de Bienes puede revisar informes")
    inf.estado, inf.revisado_por_id, inf.revisado_en = "revisado", actor.id, ahora()
    auditar.registrar(s, actor, "informe_revisado", f"informe/{informe_id}")
    return inf


def hash_texto(t: str) -> str:
    return hashlib.sha256(t.encode()).hexdigest()


__all__ = ["generar", "marcar_revisado", "AccesoDenegado", "usd"]
