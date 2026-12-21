"""Modo A: validacion con pyHanko del PDF firmado con FirmaEC (integridad, cadena, identidad, hash)."""
from __future__ import annotations

import hashlib
import io
from pathlib import Path

from politem.config import get_settings


def _cargar_raices(directorio: str | None = None):
    """Certificados raiz/intermedios de confianza (PEM/CRT/DER) que aporta la institucion."""
    from asn1crypto import pem, x509

    d = Path(directorio or Path(get_settings().var_dir) / "confianza")
    raices = []
    if d.is_dir():
        for f in sorted(d.iterdir()):
            if f.suffix.lower() in (".pem", ".crt", ".cer", ".der"):
                data = f.read_bytes()
                if pem.detect(data):
                    _, _, data = pem.unarmor(data)
                try:
                    raices.append(x509.Certificate.load(data))
                except Exception:
                    continue
    return raices


def validar(pdf_firmado: bytes, pdf_emitido: bytes, identificacion_esperada: str = "",
            dir_confianza: str | None = None) -> dict:
    """Devuelve un diccionario con cada control y un veredicto: validada | en_revision | rechazada."""
    from pyhanko.pdf_utils.reader import PdfFileReader
    from pyhanko.sign.validation import validate_pdf_signature
    from pyhanko_certvalidator import ValidationContext

    r = {
        "firmas": 0, "integridad": False, "firma_valida": False, "cadena_confiable": False,
        "cobertura_total": False, "hash_coincide": False, "identidad_coincide": False,
        "firmante": "", "sha256_firmado": hashlib.sha256(pdf_firmado).hexdigest(),
        "sha256_emitido": hashlib.sha256(pdf_emitido).hexdigest(), "notas": [], "veredicto": "rechazada",
    }
    # Una firma incremental conserva byte a byte el PDF emitido como prefijo del firmado.
    r["hash_coincide"] = pdf_firmado.startswith(pdf_emitido)
    if not r["hash_coincide"]:
        r["notas"].append("El contenido firmado no corresponde al PDF emitido por el sistema.")
    try:
        reader = PdfFileReader(io.BytesIO(pdf_firmado))
        firmas = reader.embedded_signatures
    except Exception as e:
        r["notas"].append(f"PDF no legible: {e}")
        return r
    r["firmas"] = len(firmas)
    if not firmas:
        r["notas"].append("El PDF no contiene firmas electrónicas.")
        return r
    raices = _cargar_raices(dir_confianza)
    vc = ValidationContext(trust_roots=raices, allow_fetching=False) if raices else ValidationContext(
        allow_fetching=False, trust_roots=[])
    sig = firmas[-1]
    try:
        st = validate_pdf_signature(sig, signer_validation_context=vc)
        r["integridad"] = bool(st.intact)
        r["firma_valida"] = bool(st.valid)
        r["cadena_confiable"] = bool(st.trusted) and bool(raices)
        r["cobertura_total"] = "ENTIRE_FILE" in str(st.coverage)
        cert = sig.signer_cert
        r["firmante"] = cert.subject.human_friendly
        if identificacion_esperada:
            r["identidad_coincide"] = identificacion_esperada in " ".join(
                str(v) for v in cert.subject.native.values()) or identificacion_esperada in r["firmante"]
    except Exception as e:
        r["notas"].append(f"Error de validación: {e}")
        return r
    if not raices:
        r["notas"].append("No hay certificados de confianza configurados: la cadena no pudo verificarse.")
    elif not r["cadena_confiable"]:
        r["notas"].append("La cadena del certificado no es confiable según los certificados configurados.")
    if identificacion_esperada and not r["identidad_coincide"]:
        r["notas"].append("La identidad del certificado no coincide con la del custodio.")
    base = r["integridad"] and r["firma_valida"] and r["hash_coincide"]
    if base and r["cadena_confiable"] and r["identidad_coincide"]:
        r["veredicto"] = "validada"
    elif base:
        r["veredicto"] = "en_revision"
    return r
