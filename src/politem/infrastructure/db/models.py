"""Modelo de datos (Fig. 3 del anexo): Custodio, Bien, Chunk, Informe, Auditoria, Firma..."""
from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

try:  # pgvector es opcional en desarrollo con SQLite
    from pgvector.sqlalchemy import Vector

    from politem.config import get_settings

    Embedding = JSON().with_variant(Vector(get_settings().embedding_dim), "postgresql")
except Exception:  # pragma: no cover
    Embedding = JSON()


def ahora() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class Custodio(Base):
    __tablename__ = "custodio"
    id: Mapped[int] = mapped_column(primary_key=True)
    identificacion: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    nombre: Mapped[str] = mapped_column(String(160))
    unidad: Mapped[str] = mapped_column(String(200), default="")
    rol: Mapped[str] = mapped_column(String(16), default="custodio")  # custodio|analista|admin
    password_hash: Mapped[str | None] = mapped_column(String(255))
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    totp_secret: Mapped[str | None] = mapped_column(String(64))
    totp_confirmado: Mapped[bool] = mapped_column(Boolean, default=False)
    activacion_hash: Mapped[str | None] = mapped_column(String(64))
    activacion_expira: Mapped[datetime | None] = mapped_column(DateTime)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=ahora)
    bienes: Mapped[list[Bien]] = relationship(back_populates="custodio")


class Bien(Base):
    __tablename__ = "bien"
    codigo: Mapped[str] = mapped_column(String(40), primary_key=True)
    descripcion: Mapped[str] = mapped_column(String(300))
    categoria: Mapped[str] = mapped_column(String(80), default="")
    grupo: Mapped[str] = mapped_column(String(80), default="")
    marca: Mapped[str] = mapped_column(String(80), default="")
    modelo: Mapped[str] = mapped_column(String(120), default="")
    serie: Mapped[str] = mapped_column(String(80), default="")
    fecha_adquisicion: Mapped[date | None] = mapped_column(Date)
    valor_adquisicion: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    vida_util_anios: Mapped[int] = mapped_column(Integer, default=10)
    estado: Mapped[str] = mapped_column(String(16), default="Bueno")  # Bueno|Regular|Malo
    situacion: Mapped[str] = mapped_column(String(24), default="En uso")
    ubicacion: Mapped[str] = mapped_column(String(200), default="")
    sector: Mapped[str] = mapped_column(String(120), default="")
    custodio_id: Mapped[int] = mapped_column(ForeignKey("custodio.id"), index=True)
    fecha_ultima_constatacion: Mapped[date | None] = mapped_column(Date)
    resultado_constatacion: Mapped[str] = mapped_column(String(16), default="Pendiente")
    acta_entrega_recepcion: Mapped[str] = mapped_column(String(60), default="")
    observaciones: Mapped[str] = mapped_column(Text, default="")
    historial: Mapped[str] = mapped_column(Text, default="")
    fecha_devolucion: Mapped[date | None] = mapped_column(Date)
    fecha_corte: Mapped[date | None] = mapped_column(Date)
    valor_libros_esbye: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    custodio: Mapped[Custodio] = relationship(back_populates="bienes")


class Chunk(Base):
    """Un documento por bien, con metadatos para el filtrado (Tabla 4)."""

    __tablename__ = "chunk"
    id: Mapped[int] = mapped_column(primary_key=True)
    bien_codigo: Mapped[str] = mapped_column(ForeignKey("bien.codigo"), unique=True)
    custodio_id: Mapped[int] = mapped_column(Integer, index=True)
    estado: Mapped[str] = mapped_column(String(16), default="")
    critico: Mapped[bool] = mapped_column(Boolean, default=False)
    texto: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float] | None] = mapped_column(Embedding)


class Informe(Base):
    __tablename__ = "informe"
    id: Mapped[int] = mapped_column(primary_key=True)
    custodio_id: Mapped[int] = mapped_column(ForeignKey("custodio.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(24))
    pregunta: Mapped[str] = mapped_column(Text, default="")
    contenido: Mapped[str] = mapped_column(Text)
    evidencias: Mapped[list] = mapped_column(JSON, default=list)
    cifras: Mapped[dict] = mapped_column(JSON, default=dict)
    validacion: Mapped[dict] = mapped_column(JSON, default=dict)
    proveedor: Mapped[str] = mapped_column(String(60), default="plantilla")
    modelo: Mapped[str] = mapped_column(String(80), default="")
    tiempos: Mapped[dict] = mapped_column(JSON, default=dict)
    estado: Mapped[str] = mapped_column(String(16), default="borrador")  # borrador|revisado
    creado_por_id: Mapped[int] = mapped_column(ForeignKey("custodio.id"))
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=ahora)
    revisado_por_id: Mapped[int | None] = mapped_column(ForeignKey("custodio.id"))
    revisado_en: Mapped[datetime | None] = mapped_column(DateTime)
    pdf_sha256: Mapped[str | None] = mapped_column(String(64))
    pdf_ruta: Mapped[str | None] = mapped_column(String(300))
    custodio: Mapped[Custodio] = relationship(foreign_keys=[custodio_id])


class Auditoria(Base):
    """Bitacora de solo insercion (triggers en BD) con cadena de hashes."""

    __tablename__ = "auditoria"
    id: Mapped[int] = mapped_column(primary_key=True)
    ts: Mapped[datetime] = mapped_column(DateTime, default=ahora, index=True)
    usuario_id: Mapped[int | None] = mapped_column(Integer)
    usuario: Mapped[str] = mapped_column(String(64), default="")
    rol: Mapped[str] = mapped_column(String(16), default="")
    ip: Mapped[str] = mapped_column(String(64), default="")
    accion: Mapped[str] = mapped_column(String(48), index=True)
    recurso: Mapped[str] = mapped_column(String(200), default="")
    detalle: Mapped[dict] = mapped_column(JSON, default=dict)
    hash_prev: Mapped[str] = mapped_column(String(64), default="")
    hash: Mapped[str] = mapped_column(String(64), default="")


class Firma(Base):
    __tablename__ = "firma"
    id: Mapped[int] = mapped_column(primary_key=True)
    informe_id: Mapped[int] = mapped_column(ForeignKey("informe.id"), index=True)
    modo: Mapped[str] = mapped_column(String(1))  # A | B
    estado: Mapped[str] = mapped_column(String(20), default="pendiente")
    pdf_sha256: Mapped[str] = mapped_column(String(64))
    firmante_id: Mapped[int | None] = mapped_column(ForeignKey("custodio.id"))
    datos: Mapped[dict] = mapped_column(JSON, default=dict)
    imagen: Mapped[bytes | None] = mapped_column(LargeBinary)
    pdf_firmado_ruta: Mapped[str | None] = mapped_column(String(300))
    token_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    otp_hash: Mapped[str | None] = mapped_column(String(64))
    token_expira: Mapped[datetime | None] = mapped_column(DateTime)
    usado: Mapped[bool] = mapped_column(Boolean, default=False)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=ahora)
    revisado_por_id: Mapped[int | None] = mapped_column(ForeignKey("custodio.id"))
    revisado_en: Mapped[datetime | None] = mapped_column(DateTime)


class BienSinUso(Base):
    __tablename__ = "bien_sin_uso"
    id: Mapped[int] = mapped_column(primary_key=True)
    bien_codigo: Mapped[str] = mapped_column(ForeignKey("bien.codigo"))
    custodio_id: Mapped[int] = mapped_column(ForeignKey("custodio.id"), index=True)
    motivo: Mapped[str] = mapped_column(Text, default="")
    estado: Mapped[str] = mapped_column(String(16), default="reportado")  # reportado|atendido
    fecha: Mapped[datetime] = mapped_column(DateTime, default=ahora)
    atendido_por_id: Mapped[int | None] = mapped_column(Integer)


class Personal(Base):
    """Personas que firman las actas junto al custodio: analista y coordinación de bienes y bodegas."""

    __tablename__ = "personal"
    id: Mapped[int] = mapped_column(primary_key=True)
    rol: Mapped[str] = mapped_column(String(16))  # analista | coordinador
    titulo: Mapped[str] = mapped_column(String(20), default="")
    nombre: Mapped[str] = mapped_column(String(160))
    cargo: Mapped[str] = mapped_column(String(120))
    activo: Mapped[bool] = mapped_column(Boolean, default=True)


class Acta(Base):
    """Acta de constatación física de bienes de una dependencia (formato fijo; solo varían los datos)."""

    __tablename__ = "acta"
    id: Mapped[int] = mapped_column(primary_key=True)
    numero: Mapped[str] = mapped_column(String(20), unique=True)  # p. ej. 524-2026
    anio: Mapped[int] = mapped_column(Integer)
    secuencia: Mapped[int] = mapped_column(Integer)
    fecha: Mapped[date] = mapped_column(Date)
    ubicacion: Mapped[str] = mapped_column(String(200), index=True)
    custodio_id: Mapped[int] = mapped_column(ForeignKey("custodio.id"), index=True)  # responsable que recibe el acta
    items: Mapped[int] = mapped_column(Integer)
    valor_total: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    dep_acum: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    codigos: Mapped[list] = mapped_column(JSON, default=list)
    estructura: Mapped[dict] = mapped_column(JSON, default=dict)
    estado: Mapped[str] = mapped_column(String(12), default="emitida")  # emitida | enviada | anulada
    creado_por_id: Mapped[int] = mapped_column(Integer)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=ahora)
    enviada_en: Mapped[datetime | None] = mapped_column(DateTime)
    enviada_por_id: Mapped[int | None] = mapped_column(Integer)
    custodio: Mapped[Custodio] = relationship(foreign_keys=[custodio_id])


class Importacion(Base):
    __tablename__ = "importacion"
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(Integer)
    archivo: Mapped[str] = mapped_column(String(200))
    sha256: Mapped[str] = mapped_column(String(64))
    filas_ok: Mapped[int] = mapped_column(Integer, default=0)
    filas_rechazadas: Mapped[int] = mapped_column(Integer, default=0)
    sin_mapear: Mapped[list] = mapped_column(JSON, default=list)
    rechazos: Mapped[list] = mapped_column(JSON, default=list)
    fecha: Mapped[datetime] = mapped_column(DateTime, default=ahora)


Index("ix_bien_custodio_estado", Bien.custodio_id, Bien.estado)
