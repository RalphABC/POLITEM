"""Vistas del custodio (portal propio) y de la Unidad de Bienes (busqueda, resumen, importacion)."""
from datetime import date, timedelta

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from politem.api.deps import actor_de, db, flash, redir, render, requerir, verificar_csrf
from politem.application import activacion, auditar, estadisticas, importar_esbye
from politem.config import get_settings
from politem.infrastructure.db.models import Bien, BienSinUso, Custodio, Importacion, Informe
from politem.infrastructure.repositories.bienes import BienRepository, CustodioRepository

router = APIRouter(tags=["panel"])
ESTADOS = ["Bueno", "Regular", "Malo"]
SITUACIONES = ["En uso", "En bodega", "En reparación", "Para baja", "No ubicado"]
MAX_ARCHIVO = 15 * 1024 * 1024


@router.get("/")
def inicio(request: Request, u: dict = Depends(requerir())):
    return redir("/mis-bienes" if u["rol"] == "custodio" else "/custodios")


def _avisos(bienes: list[Bien], hoy: date) -> list[dict]:
    lim = hoy + timedelta(days=get_settings().dias_aviso_devolucion)
    out = []
    for b in bienes:
        if b.fecha_devolucion and b.fecha_devolucion <= lim:
            dias = (b.fecha_devolucion - hoy).days
            out.append({"bien": b, "dias": dias, "vencido": dias < 0})
    return sorted(out, key=lambda x: x["dias"])


def _tabla(request: Request, s: Session, custodio_id: int, base: str, plantilla: str = "_tabla_bienes.html"):
    q = request.query_params
    try:
        pagina = max(1, int(q.get("pagina", 1)))
    except ValueError:
        pagina = 1
    estado = q.get("estado", "") if q.get("estado", "") in ESTADOS else ""
    sit = q.get("situacion", "") if q.get("situacion", "") in SITUACIONES else ""
    filas, total = BienRepository(s).listar(custodio_id=custodio_id, texto=q.get("texto", "")[:80], estado=estado,
                                            situacion=sit, pagina=pagina)
    return render(request, plantilla, bienes=filas, total=total, pagina=pagina, paginas=max(1, -(-total // 15)),
                  base=base, texto=q.get("texto", ""), estado=estado, situacion=sit, estados=ESTADOS,
                  situaciones=SITUACIONES, hoy=date.today())


# ------------------------- portal del custodio -------------------------
@router.get("/mis-bienes")
def mis_bienes(request: Request, u: dict = Depends(requerir("custodio")), s: Session = Depends(db)):
    bienes = BienRepository(s).por_custodio(u["id"])
    c = estadisticas.calcular(bienes)
    auditar.registrar(s, actor_de(request), "consulta_bienes_propios", f"custodio/{u['id']}", {"n": len(bienes)})
    sin_uso = {r.bien_codigo for r in s.scalars(select(BienSinUso).where(BienSinUso.custodio_id == u["id"]))}
    informes = list(s.scalars(select(Informe).where(Informe.custodio_id == u["id"]).order_by(Informe.id.desc()).limit(8)))
    return render(request, "mis_bienes.html", cifras=c, avisos=_avisos(bienes, date.today()), sin_uso=sin_uso,
                  informes=informes, base="/mis-bienes/tabla", bienes=[], estados=ESTADOS, situaciones=SITUACIONES,
                  texto="", estado="", situacion="")


@router.get("/mis-bienes/tabla")
def mis_bienes_tabla(request: Request, u: dict = Depends(requerir("custodio")), s: Session = Depends(db)):
    return _tabla(request, s, u["id"], "/mis-bienes/tabla")


@router.post("/mis-bienes/{codigo}/sin-uso", dependencies=[Depends(verificar_csrf)])
def reportar_sin_uso(request: Request, codigo: str, motivo: str = Form(""), u: dict = Depends(requerir("custodio")),
                     s: Session = Depends(db)):
    b = BienRepository(s).obtener(codigo, u["id"])  # solo bienes propios
    if b is None:
        auditar.registrar(s, actor_de(request), "acceso_denegado", f"bien/{codigo}", {"accion": "sin_uso"})
        s.commit()
        raise HTTPException(404, "Bien no encontrado entre sus bienes")
    s.add(BienSinUso(bien_codigo=codigo, custodio_id=u["id"], motivo=motivo[:500]))
    auditar.registrar(s, actor_de(request), "bien_sin_uso_reportado", f"bien/{codigo}")
    flash(request, f"Se reportó el bien {codigo} como sin uso. La Unidad de Bienes fue notificada.")
    return redir("/mis-bienes")


# ------------------------- Unidad de Bienes -------------------------
@router.get("/custodios")
def custodios(request: Request, u: dict = Depends(requerir("analista", "admin")), s: Session = Depends(db)):
    total_bienes = s.scalar(select(func.count()).select_from(Bien)) or 0
    pend = s.scalar(select(func.count()).select_from(BienSinUso).where(BienSinUso.estado == "reportado")) or 0
    return render(request, "custodios.html", lista=CustodioRepository(s).buscar(""), total_bienes=total_bienes,
                  pendientes_sin_uso=pend, q="")


@router.get("/custodios/lista")
def custodios_lista(request: Request, q: str = "", u: dict = Depends(requerir("analista", "admin")),
                    s: Session = Depends(db)):
    return render(request, "_lista_custodios.html", lista=CustodioRepository(s).buscar(q[:80]), q=q)


@router.get("/custodios/{cid}")
def custodio_detalle(request: Request, cid: int, u: dict = Depends(requerir("analista", "admin")),
                     s: Session = Depends(db)):
    c = s.get(Custodio, cid)
    if not c or c.rol != "custodio":
        raise HTTPException(404, "Custodio no encontrado")
    bienes = BienRepository(s).por_custodio(cid)
    auditar.registrar(s, actor_de(request), "consulta_custodio", f"custodio/{cid}", {"n": len(bienes)})
    informes = list(s.scalars(select(Informe).where(Informe.custodio_id == cid).order_by(Informe.id.desc()).limit(10)))
    return render(request, "custodio_detalle.html", c=c, cifras=estadisticas.calcular(bienes),
                  avisos=_avisos(bienes, date.today()), informes=informes, base=f"/custodios/{cid}/tabla",
                  bienes=[], estados=ESTADOS, situaciones=SITUACIONES, texto="", estado="", situacion="",
                  codigo_nuevo=request.session.pop("codigo_activacion", None))


@router.get("/custodios/{cid}/tabla")
def custodio_tabla(request: Request, cid: int, u: dict = Depends(requerir("analista", "admin")),
                   s: Session = Depends(db)):
    return _tabla(request, s, cid, f"/custodios/{cid}/tabla")


@router.post("/custodios/{cid}/activacion", dependencies=[Depends(verificar_csrf)])
def codigo_activacion(request: Request, cid: int, u: dict = Depends(requerir("analista", "admin")),
                      s: Session = Depends(db)):
    c = s.get(Custodio, cid)
    if not c or c.rol != "custodio":
        raise HTTPException(404)
    request.session["codigo_activacion"] = activacion.generar_codigo(s, actor_de(request), c)
    return redir(f"/custodios/{cid}")


@router.get("/sin-uso")
def sin_uso(request: Request, u: dict = Depends(requerir("analista", "admin")), s: Session = Depends(db)):
    filas = s.execute(select(BienSinUso, Bien, Custodio).join(Bien, Bien.codigo == BienSinUso.bien_codigo)
                      .join(Custodio, Custodio.id == BienSinUso.custodio_id).order_by(BienSinUso.id.desc())).all()
    return render(request, "sin_uso.html", filas=filas)


@router.post("/sin-uso/{rid}/atender", dependencies=[Depends(verificar_csrf)])
def atender_sin_uso(request: Request, rid: int, u: dict = Depends(requerir("analista", "admin")),
                    s: Session = Depends(db)):
    r = s.get(BienSinUso, rid)
    if r:
        r.estado, r.atendido_por_id = "atendido", u["id"]
        auditar.registrar(s, actor_de(request), "sin_uso_atendido", f"bien/{r.bien_codigo}")
    return redir("/sin-uso")


@router.get("/importar")
def importar_form(request: Request, u: dict = Depends(requerir("analista", "admin")), s: Session = Depends(db)):
    hist = list(s.scalars(select(Importacion).order_by(Importacion.id.desc()).limit(8)))
    return render(request, "importar.html", historial=hist, resultado=None)


@router.post("/importar", dependencies=[Depends(verificar_csrf)])
async def importar(request: Request, archivo: UploadFile = File(...), u: dict = Depends(requerir("analista", "admin")),
                   s: Session = Depends(db)):
    datos = await archivo.read(MAX_ARCHIVO + 1)
    nombre = (archivo.filename or "").lower()
    if len(datos) > MAX_ARCHIVO or not nombre.endswith((".csv", ".xlsx")):
        flash(request, "Suba un archivo .csv o .xlsx de hasta 15 MB.", "error")
        return redir("/importar")
    try:
        imp, res = importar_esbye.ejecutar(s, actor_de(request), archivo.filename or "exportacion", datos)
    except Exception as e:  # archivo ilegible
        flash(request, f"No se pudo leer el archivo: {e}", "error")
        return redir("/importar")
    hist = list(s.scalars(select(Importacion).order_by(Importacion.id.desc()).limit(8)))
    return render(request, "importar.html", historial=hist, resultado=res, imp=imp)
