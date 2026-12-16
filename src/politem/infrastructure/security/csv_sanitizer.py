"""Neutraliza inyeccion de formulas en CSV/XLSX (OWASP): RF-23."""

_PELIGROSOS = ("=", "+", "-", "@", "\t", "\r")


def neutralizar_celda(valor: str) -> str:
    if valor and valor.lstrip().startswith(_PELIGROSOS):
        return "'" + valor
    return valor
