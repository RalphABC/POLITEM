"""Calculo determinista (RF-10, RNF-01): totales, depreciacion lineal y valor en libros.

Estas cifras NUNCA las produce el modelo de lenguaje.
"""
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")


def _q(x: Decimal) -> Decimal:
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


def depreciacion_acumulada(
    valor_adquisicion: Decimal,
    vida_util_anios: int,
    fecha_adquisicion: date,
    fecha_corte: date,
    valor_residual: Decimal = Decimal("0.10"),
) -> Decimal:
    """Depreciacion lineal con valor residual (fraccion del costo), tope en la base depreciable."""
    if vida_util_anios <= 0:
        raise ValueError("vida_util_anios debe ser positiva")
    base = valor_adquisicion * (Decimal(1) - valor_residual)
    dias = max((fecha_corte - fecha_adquisicion).days, 0)
    anios = Decimal(dias) / Decimal("365.25")
    acumulada = base * anios / Decimal(vida_util_anios)
    return _q(min(acumulada, base))


def valor_en_libros(
    valor_adquisicion: Decimal,
    vida_util_anios: int,
    fecha_adquisicion: date,
    fecha_corte: date,
    valor_residual: Decimal = Decimal("0.10"),
) -> Decimal:
    dep = depreciacion_acumulada(
        valor_adquisicion, vida_util_anios, fecha_adquisicion, fecha_corte, valor_residual
    )
    return _q(valor_adquisicion - dep)


def constatacion_vencida(ultima: date | None, fecha_corte: date, dias: int = 365) -> bool:
    return ultima is None or (fecha_corte - ultima).days > dias
