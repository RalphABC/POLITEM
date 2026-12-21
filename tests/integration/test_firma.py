"""Firma: Modo A (pyHanko) y Modo B (manuscrita por token + OTP)."""
import io
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from politem.application import auditar, firmar
from politem.application import generar_informe as gi
from politem.infrastructure.db.models import Custodio, Firma, ahora
from politem.infrastructure.db.session import sesion

pytestmark = pytest.mark.security


def _cert(cn_serial: str):
    from asn1crypto import keys as ak
    from asn1crypto import x509 as ax
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    nombre = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "CUSTODIO PRUEBA"),
                        x509.NameAttribute(NameOID.SERIAL_NUMBER, cn_serial)])
    c = (x509.CertificateBuilder().subject_name(nombre).issuer_name(nombre).public_key(key.public_key())
         .serial_number(x509.random_serial_number()).not_valid_before(datetime.now(timezone.utc) - timedelta(days=1))
         .not_valid_after(datetime.now(timezone.utc) + timedelta(days=30))
         .add_extension(x509.KeyUsage(True, True, False, False, False, False, False, False, False), critical=True)
         .sign(key, hashes.SHA256()))
    der = c.public_bytes(serialization.Encoding.DER)
    kder = key.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8,
                             serialization.NoEncryption())
    return ax.Certificate.load(der), ak.PrivateKeyInfo.load(kder), der


def _firmar_pdf(pdf: bytes, serial: str) -> bytes:
    from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
    from pyhanko.sign import signers
    from pyhanko_certvalidator.registry import SimpleCertificateStore

    cert, key, _ = _cert(serial)
    reg = SimpleCertificateStore()
    reg.register(cert)
    signer = signers.SimpleSigner(signing_cert=cert, signing_key=key, cert_registry=reg)
    w = IncrementalPdfFileWriter(io.BytesIO(pdf))
    out = signers.sign_pdf(w, signers.PdfSignatureMetadata(field_name="Firma1"), signer=signer)
    return out.getvalue()


def _contexto(s):
    an = s.scalar(select(Custodio).where(Custodio.identificacion == "analista"))
    c = s.scalar(select(Custodio).where(Custodio.rol == "custodio").order_by(Custodio.id))
    a = auditar.Actor(an.id, "analista", "analista", "10.0.0.1")
    inf = gi.generar(s, a, c.id, "criticos")
    return a, c, inf


def test_modo_a_firma_valida_pero_cadena_no_confiable_va_a_revision(bd):
    with sesion("admin") as s:
        a, c, inf = _contexto(s)
        emitido = firmar.obtener_pdf(s, a, inf.id)
        firmado = _firmar_pdf(emitido, c.identificacion)
        f = firmar.validar_modo_a(s, a, inf.id, firmado)
        d = f.datos
        assert d["integridad"] and d["firma_valida"] and d["hash_coincide"] and d["identidad_coincide"]
        assert not d["cadena_confiable"] and f.estado == "en_revision"


def test_modo_a_rechaza_pdf_distinto_al_emitido(bd):
    with sesion("admin") as s:
        a, c, inf = _contexto(s)
        otro = firmar.render.a_pdf("# Otro documento\n- distinto", False)
        f = firmar.validar_modo_a(s, a, inf.id, _firmar_pdf(otro, c.identificacion))
        assert not f.datos["hash_coincide"] and f.estado == "rechazada"


def test_modo_a_rechaza_pdf_sin_firma(bd):
    with sesion("admin") as s:
        a, c, inf = _contexto(s)
        f = firmar.validar_modo_a(s, a, inf.id, firmar.obtener_pdf(s, a, inf.id))
        assert f.estado == "rechazada" and f.datos["firmas"] == 0


def _png():
    from PIL import Image, ImageDraw

    im = Image.new("RGB", (400, 150), "white")
    ImageDraw.Draw(im).line([(20, 100), (120, 30), (220, 110), (360, 40)], fill="black", width=4)
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def test_modo_b_flujo_completo_y_un_solo_uso(bd):
    with sesion("admin") as s:
        a, c, inf = _contexto(s)
        f, token, otp = firmar.iniciar_modo_b(s, a, inf.id)
        with pytest.raises(firmar.FirmaError):  # OTP incorrecto
            firmar.registrar_trazo(s, token, _png(), "9.9.9.9", "UA", otp="000000")
        g = firmar.registrar_trazo(s, token, _png(), "9.9.9.9", "Mozilla/5.0", otp=otp)
        assert g.estado == "en_revision" and g.datos["sha256_pdf"] == inf.pdf_sha256 and g.datos["ip"] == "9.9.9.9"
        with pytest.raises(firmar.FirmaError):  # un solo uso
            firmar.registrar_trazo(s, token, _png(), "9.9.9.9", "UA", otp=otp)
        r = firmar.revisar(s, a, g.id, True, "Coincide con la firma de la cédula")
        assert r.estado == "aprobada"


def test_modo_b_token_vencido_y_firma_vacia(bd):
    from PIL import Image

    with sesion("admin") as s:
        a, c, inf = _contexto(s)
        f, token, otp = firmar.iniciar_modo_b(s, a, inf.id)
        vacia = io.BytesIO()
        Image.new("RGB", (400, 150), "white").save(vacia, "PNG")
        with pytest.raises(firmar.FirmaError):
            firmar.registrar_trazo(s, token, vacia.getvalue(), "1.1.1.1", "UA", otp=otp)
        f.token_expira = ahora() - timedelta(minutes=1)
        s.flush()
        with pytest.raises(firmar.FirmaError):
            firmar.registrar_trazo(s, token, _png(), "1.1.1.1", "UA", otp=otp)


def test_custodio_ajeno_no_puede_firmar(bd):
    with sesion("admin") as s:
        a, c, inf = _contexto(s)
        otro = list(s.scalars(select(Custodio).where(Custodio.rol == "custodio").order_by(Custodio.id)))[1]
        x = auditar.Actor(otro.id, otro.identificacion, "custodio", "5.5.5.5")
        with pytest.raises(gi.AccesoDenegado):
            firmar.iniciar_modo_b(s, x, inf.id)
        assert s.scalar(select(Firma).where(Firma.firmante_id == otro.id)) is None
