from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from politem.infrastructure.db.models import Bien, Custodio


class BienRepository:
    def __init__(self, s: Session):
        self.s = s

    def por_custodio(self, custodio_id: int) -> list[Bien]:
        return list(self.s.scalars(select(Bien).where(Bien.custodio_id == custodio_id).order_by(Bien.codigo)))

    def obtener(self, codigo: str, custodio_id: int | None = None) -> Bien | None:
        q = select(Bien).where(Bien.codigo == codigo)
        if custodio_id is not None:
            q = q.where(Bien.custodio_id == custodio_id)
        return self.s.scalar(q)

    def listar(self, *, custodio_id: int | None, texto: str = "", estado: str = "",
               situacion: str = "", pagina: int = 1, por_pagina: int = 15):
        """RF-15: filtros por texto, estado y custodio, con paginacion."""
        q = select(Bien)
        if custodio_id is not None:
            q = q.where(Bien.custodio_id == custodio_id)
        if texto:
            like = f"%{texto.lower()}%"
            q = q.where(or_(func.lower(Bien.codigo).like(like), func.lower(Bien.descripcion).like(like),
                            func.lower(Bien.observaciones).like(like), func.lower(Bien.marca).like(like),
                            func.lower(Bien.serie).like(like)))
        if estado:
            q = q.where(Bien.estado == estado)
        if situacion:
            q = q.where(Bien.situacion == situacion)
        total = self.s.scalar(select(func.count()).select_from(q.subquery())) or 0
        filas = list(self.s.scalars(q.order_by(Bien.codigo).limit(por_pagina).offset((pagina - 1) * por_pagina)))
        return filas, total


class CustodioRepository:
    def __init__(self, s: Session):
        self.s = s

    def por_identificacion(self, ident: str) -> Custodio | None:
        return self.s.scalar(select(Custodio).where(Custodio.identificacion == ident))

    def por_id(self, id_: int) -> Custodio | None:
        return self.s.get(Custodio, id_)

    def buscar(self, texto: str, limite: int = 20):
        """RF-02: busqueda por nombre, cedula o unidad, con numero de bienes."""
        like = f"%{texto.lower()}%"
        q = (
            select(Custodio, func.count(Bien.codigo))
            .outerjoin(Bien, Bien.custodio_id == Custodio.id)
            .where(Custodio.rol == "custodio")
            .group_by(Custodio.id)
            .order_by(Custodio.nombre)
            .limit(limite)
        )
        if texto:
            q = q.where(or_(func.lower(Custodio.nombre).like(like), Custodio.identificacion.like(f"%{texto}%"),
                            func.lower(Custodio.unidad).like(like)))
        return list(self.s.execute(q).all())
