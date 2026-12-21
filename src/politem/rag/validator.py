"""Validador posterior a la generacion (RF-09): citas, cifras y bienes criticos."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

_CITA = re.compile(r"\[([A-Za-z0-9][A-Za-z0-9_\-/.]{1,38})\]")
_DINERO = re.compile(r"(?:USD|\$)\s*([0-9][0-9.,]*[0-9]|[0-9])")
_CONTEO = re.compile(r"(?<![\d.,])(\d+)\s+bienes?\b", re.IGNORECASE)


def normalizar_monto(txt: str) -> Decimal | None:
    t = txt.strip()
    if "," in t and "." in t:
        dec = "," if t.rfind(",") > t.rfind(".") else "."
        t = t.replace("." if dec == "," else ",", "").replace(dec, ".")
    elif "," in t:
        t = t.replace(",", ".") if len(t.split(",")[-1]) <= 2 else t.replace(",", "")
    elif t.count(".") > 1 or (t.count(".") == 1 and len(t.split(".")[-1]) == 3):
        t = t.replace(".", "")
    try:
        return Decimal(t).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except InvalidOperation:
        return None


@dataclass
class Validacion:
    ok: bool = True
    citas: list[str] = field(default_factory=list)
    citas_inexistentes: list[str] = field(default_factory=list)
    cifras_no_verificadas: list[str] = field(default_factory=list)
    conteos_no_verificados: list[str] = field(default_factory=list)
    criticos_omitidos: list[str] = field(default_factory=list)
    sin_citas: bool = False

    def problemas(self) -> str:
        p = []
        if self.citas_inexistentes:
            p.append("citas inexistentes " + ", ".join(self.citas_inexistentes))
        if self.cifras_no_verificadas:
            p.append("cifras no verificadas " + ", ".join(self.cifras_no_verificadas))
        if self.conteos_no_verificados:
            p.append("cantidades no verificadas " + ", ".join(self.conteos_no_verificados))
        if self.criticos_omitidos:
            p.append("bienes obligatorios omitidos " + ", ".join(self.criticos_omitidos))
        if self.sin_citas:
            p.append("no hay ninguna cita de bien")
        return "; ".join(p)

    def a_json(self) -> dict:
        return asdict(self)


def validar(texto: str, codigos_validos: set[str], montos_verificados: set[Decimal],
            conteos_verificados: set[int], obligatorios: list[str], exigir_citas: bool = True) -> Validacion:
    v = Validacion()
    sin_citas_texto = texto
    citas = list(dict.fromkeys(_CITA.findall(texto)))
    v.citas = citas
    v.citas_inexistentes = [c for c in citas if c not in codigos_validos]
    sin_citas_texto = _CITA.sub(" ", texto)
    sin_citas_texto = re.sub(r"\d{4}-\d{2}-\d{2}", " ", sin_citas_texto)
    for m in _DINERO.findall(sin_citas_texto):
        val = normalizar_monto(m)
        if val is None or val not in montos_verificados:
            v.cifras_no_verificadas.append(m)
    for n in _CONTEO.findall(sin_citas_texto):
        if int(n) not in conteos_verificados:
            v.conteos_no_verificados.append(n)
    cs = set(citas)
    v.criticos_omitidos = [c for c in obligatorios if c not in cs]
    v.sin_citas = exigir_citas and not citas
    v.ok = not (v.citas_inexistentes or v.cifras_no_verificadas or v.conteos_no_verificados
                or v.criticos_omitidos or v.sin_citas)
    return v
