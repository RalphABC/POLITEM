"""Adapter de la exportacion de eSByE (CSV/XLSX) al modelo de dominio (RF-01, RF-23).

Reconoce columnas por alias, valida filas, informa filas rechazadas y columnas sin mapear y
neutraliza celdas que inician con caracteres de formula.
"""
from __future__ import annotations

import io
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

import pandas as pd

from politem.infrastructure.security.csv_sanitizer import neutralizar_celda

ESTADOS = {"bueno": "Bueno", "regular": "Regular", "malo": "Malo"}
SITUACIONES = {
    "en uso": "En uso", "en bodega": "En bodega", "en reparacion": "En reparación",
    "para baja": "Para baja", "no ubicado": "No ubicado",
}
RESULTADOS = {"constatado": "Constatado", "pendiente": "Pendiente", "no ubicado": "No ubicado"}

# campo interno -> alias aceptados (normalizados)
ALIAS: dict[str, list[str]] = {
    "codigo": ["codigo bien", "codigo", "cod bien", "codigo del bien"],
    "descripcion": ["descripcion", "detalle", "nombre del bien"],
    "categoria": ["tipo bien", "categoria", "tipo"],
    "grupo": ["grupo", "grupo contable"],
    "marca": ["marca"],
    "modelo": ["modelo"],
    "serie": ["serie", "numero de serie"],
    "estado": ["estado", "estado de conservacion"],
    "situacion": ["condicion del bien", "situacion", "condicion"],
    "ubicacion": ["nombre bodega", "ubicacion", "bodega"],
    "sector": ["sector"],
    "cedula": ["cedula custodio", "cedula", "identificacion custodio"],
    "custodio": ["custodio actual", "custodio", "nombre custodio", "funcionario"],
    "unidad": ["unidad", "departamento", "unidad custodio"],
    "fecha_adquisicion": ["fecha ingreso", "fecha adquisicion", "fecha de ingreso"],
    "fecha_corte": ["fecha ultima depreciacion"],
    "valor_adquisicion": ["valor contable", "valor adquisicion", "costo", "valor de adquisicion"],
    "valor_libros": ["valor libros", "valor en libros"],
    "vida_util": ["vida util", "vida util anios", "vida util (anios)"],
    "fecha_constatacion": ["fecha ultima constatacion", "ultima constatacion"],
    "resultado_constatacion": ["resultado constatacion", "resultado de constatacion"],
    "acta": ["acta entrega recepcion", "acta", "acta de entrega recepcion"],
    "observaciones": ["observaciones", "observacion"],
    "historial": ["historial", "movimientos"],
    "fecha_devolucion": ["fecha devolucion", "fecha prevista devolucion"],
}
OBLIGATORIAS = ["codigo", "descripcion", "estado", "cedula", "custodio", "valor_adquisicion"]
_INVERSO = {a: campo for campo, als in ALIAS.items() for a in als}


def normalizar(nombre: str) -> str:
    s = unicodedata.normalize("NFKD", str(nombre)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9()]+", " ", s.lower()).strip()


@dataclass
class FilaBien:
    codigo: str
    descripcion: str
    categoria: str
    grupo: str
    marca: str
    modelo: str
    serie: str
    estado: str
    situacion: str
    ubicacion: str
    sector: str
    cedula: str
    custodio: str
    unidad: str
    fecha_adquisicion: date | None
    fecha_corte: date | None
    valor_adquisicion: Decimal
    valor_libros: Decimal | None
    vida_util: int
    fecha_constatacion: date | None
    resultado_constatacion: str
    acta: str
    observaciones: str
    historial: str
    fecha_devolucion: date | None


@dataclass
class ResultadoImportacion:
    filas: list[FilaBien] = field(default_factory=list)
    rechazos: list[dict] = field(default_factory=list)  # {fila, codigo, motivo}
    sin_mapear: list[str] = field(default_factory=list)
    faltantes: list[str] = field(default_factory=list)  # columnas obligatorias ausentes
    total_leidas: int = 0

    @property
    def ok(self) -> bool:
        return not self.faltantes


def leer_tabla(nombre: str, contenido: bytes) -> pd.DataFrame:
    if nombre.lower().endswith((".xlsx", ".xlsm")):
        return pd.read_excel(io.BytesIO(contenido), dtype=str, keep_default_na=False)
    for enc in ("utf-8-sig", "latin-1"):
        try:
            return pd.read_csv(io.BytesIO(contenido), dtype=str, keep_default_na=False, encoding=enc,
                               sep=None, engine="python")
        except UnicodeDecodeError:
            continue
    raise ValueError("No se pudo decodificar el archivo")


def _fecha(v: str) -> date | None:
    v = (v or "").strip()
    if not v:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(v[:10], fmt).date()
        except ValueError:
            pass
    raise ValueError(f"fecha invalida: {v!r}")


def _dec(v: str) -> Decimal:
    v = (v or "").strip().replace("$", "").replace(" ", "")
    if "," in v and "." in v:
        v = v.replace(",", "")
    elif "," in v:
        v = v.replace(",", ".")
    try:
        return Decimal(v)
    except InvalidOperation:
        raise ValueError(f"valor numerico invalido: {v!r}") from None


def importar(nombre: str, contenido: bytes) -> ResultadoImportacion:
    df = leer_tabla(nombre, contenido)
    res = ResultadoImportacion(total_leidas=len(df))
    mapa: dict[str, str] = {}
    for col in df.columns:
        campo = _INVERSO.get(normalizar(col))
        if campo and campo not in mapa:
            mapa[campo] = col
        else:
            res.sin_mapear.append(str(col))
    res.faltantes = [c for c in OBLIGATORIAS if c not in mapa]
    if res.faltantes:
        return res

    def g(row, campo, defecto=""):
        col = mapa.get(campo)
        return neutralizar_celda(str(row[col]).strip()) if col else defecto

    vistos: set[str] = set()
    for i, row in df.iterrows():
        n = int(i) + 2  # numero de fila en la hoja (encabezado = 1)
        codigo = g(row, "codigo")
        try:
            if not codigo:
                raise ValueError("codigo vacio")
            if codigo in vistos:
                raise ValueError("codigo duplicado en el archivo")
            cedula = re.sub(r"\D", "", g(row, "cedula"))
            if not cedula:
                raise ValueError("cedula del custodio vacia")
            if not g(row, "descripcion"):
                raise ValueError("descripcion vacia")
            estado = ESTADOS.get(normalizar(g(row, "estado")))
            if not estado:
                raise ValueError(f"estado no reconocido: {g(row, 'estado')!r}")
            sit_raw = g(row, "situacion") or "En uso"
            situacion = SITUACIONES.get(normalizar(sit_raw))
            if not situacion:
                raise ValueError(f"situacion no reconocida: {sit_raw!r}")
            valor = _dec(g(row, "valor_adquisicion"))
            if valor < 0:
                raise ValueError("valor negativo")
            vida_txt = g(row, "vida_util") or "10"
            vida = int(float(vida_txt))
            if vida <= 0:
                raise ValueError("vida util debe ser positiva")
            res_raw = g(row, "resultado_constatacion") or "Pendiente"
            resultado = RESULTADOS.get(normalizar(res_raw))
            if not resultado:
                raise ValueError(f"resultado de constatacion no reconocido: {res_raw!r}")
            vl = g(row, "valor_libros")
            fila = FilaBien(
                codigo=codigo, descripcion=g(row, "descripcion"), categoria=g(row, "categoria"),
                grupo=g(row, "grupo"), marca=g(row, "marca"), modelo=g(row, "modelo"),
                serie=g(row, "serie"), estado=estado, situacion=situacion,
                ubicacion=g(row, "ubicacion"), sector=g(row, "sector"), cedula=cedula,
                custodio=g(row, "custodio"), unidad=g(row, "unidad"),
                fecha_adquisicion=_fecha(g(row, "fecha_adquisicion")),
                fecha_corte=_fecha(g(row, "fecha_corte")), valor_adquisicion=valor,
                valor_libros=_dec(vl) if vl else None, vida_util=vida,
                fecha_constatacion=_fecha(g(row, "fecha_constatacion")),
                resultado_constatacion=resultado, acta=g(row, "acta"),
                observaciones=g(row, "observaciones"), historial=g(row, "historial"),
                fecha_devolucion=_fecha(g(row, "fecha_devolucion")),
            )
            vistos.add(codigo)
            res.filas.append(fila)
        except ValueError as e:
            res.rechazos.append({"fila": n, "codigo": codigo, "motivo": str(e)})
    return res
