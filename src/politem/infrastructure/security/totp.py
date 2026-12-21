"""TOTP (RFC 6238) para administradores."""
import base64
import io

import pyotp
import qrcode
import qrcode.image.svg


def nuevo_secreto() -> str:
    return pyotp.random_base32()


def uri(secreto: str, usuario: str) -> str:
    return pyotp.TOTP(secreto).provisioning_uri(name=usuario, issuer_name="POLITEM-ESPOCH")


def verificar(secreto: str, codigo: str) -> bool:
    codigo = (codigo or "").replace(" ", "")
    return codigo.isdigit() and len(codigo) == 6 and pyotp.TOTP(secreto).verify(codigo, valid_window=1)


def qr_svg_data_uri(contenido: str) -> str:
    img = qrcode.make(contenido, image_factory=qrcode.image.svg.SvgPathImage, box_size=8)
    buf = io.BytesIO()
    img.save(buf)
    return "data:image/svg+xml;base64," + base64.b64encode(buf.getvalue()).decode()
