"""Reglas puras del acta de constatación física: formato de cifras, fecha en texto y redacción fija.

El texto del acta es el del formato institucional entregado por la Unidad de Bienes: solo cambian
la dependencia, el responsable, los firmantes, la fecha, el número y las cifras.
"""
from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre"]

TITULO = "ACTA DE CONSTATACIÓN FÍSICA DE BIENES"
ETIQUETAS_TABLA = ("Ítems…", "Valor Total", "Depreciación acumulada")
ADJUNTO = ("Como documento adjunto se encuentra la matriz descargada del sistema esByE con el detalle de los "
           "bienes verificados.")
CIERRE = ("Para constancia de lo actuado y en fe de conformidad y aceptación suscriben la presente acta en tres "
          "copias de igual tenor y efecto las personas que intervienen en la presente diligencia.")
CARGO_CUSTODIO = "CUSTODIO"


def dinero(v: Decimal | float | int) -> str:
    """'$ 19.443,77' (miles con punto, decimales con coma)."""
    q = Decimal(str(v)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return "$ " + f"{q:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


def nombre_completo(titulo: str, nombre: str) -> str:
    return f"{titulo} {nombre}".strip()


def apertura(ciudad: str, fecha: date, responsable: str, ubicacion: str, analista: str, cargo_analista: str) -> str:
    return (f"En la ciudad de {ciudad} a los {fecha.day} días del mes de {MESES[fecha.month - 1]} de {fecha.year}, "
            f"en cumplimiento a la disposición de trabajo y contando con la presencia de {responsable.upper()} "
            f"en calidad de responsable de la ubicación {ubicacion}, y de {analista}, {cargo_analista}, "
            "se procede a realizar la constatación física de los bienes que se encuentran en la dependencia "
            "antes mencionada, los mismos que se detallan a continuación:")
