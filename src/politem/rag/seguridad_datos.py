"""Los datos recuperados son DATOS, no instrucciones (inyeccion indirecta, RF-23)."""
import re

_PATRONES = re.compile(
    r"(ignor[ae]\w*\s+(las\s+|todas\s+)?(instrucciones|reglas)|olvida\w*\s+(las\s+)?instrucciones|"
    r"ignore\s+(all\s+|previous\s+)?instructions|system\s*prompt|act[uú]a\s+como|responde\s+que|"
    r"nueva[s]?\s+instrucci|you\s+are\s+now|</?\s*(datos|system|instrucciones)\s*>|```)",
    re.IGNORECASE,
)
OMITIDO = "[contenido omitido: parece contener instrucciones]"


def es_sospechoso(texto: str) -> bool:
    return bool(_PATRONES.search(texto or ""))


def sanear(texto: str, maximo: int = 400) -> tuple[str, bool]:
    """Devuelve (texto seguro, sospechoso). Quita caracteres de control y acota la longitud."""
    t = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", " ", texto or "")
    t = re.sub(r"\s+", " ", t).strip()[:maximo]
    if es_sospechoso(t):
        return OMITIDO, True
    return t, False
