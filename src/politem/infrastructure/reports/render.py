"""Mini-formato del informe (titulos, vinetas, negritas, citas [CODIGO]) a bloques, HTML, Word y PDF."""
from __future__ import annotations

import html
import io
import re
from datetime import datetime

_CITA = re.compile(r"\[([A-Za-z0-9][A-Za-z0-9_\-/.]{1,38})\]")
_NEG = re.compile(r"\*\*(.+?)\*\*")


def bloques(texto: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for ln in texto.splitlines():
        t = ln.rstrip()
        if not t.strip():
            continue
        if t.startswith("# "):
            out.append(("h1", t[2:]))
        elif t.startswith("## "):
            out.append(("h2", t[3:]))
        elif t.strip() == "---":
            out.append(("hr", ""))
        elif t.lstrip().startswith("- "):
            out.append(("li", t.lstrip()[2:]))
        else:
            out.append(("p", t.strip()))
    return out


def _inline_html(t: str, enlaces: bool) -> str:
    e = html.escape(t)
    e = _NEG.sub(r"<strong>\1</strong>", e)
    e = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"<em>\1</em>", e)
    if enlaces:
        e = _CITA.sub(lambda m: f'<a class="cita" href="#ev-{m.group(1)}" data-cod="{m.group(1)}">{m.group(1)}</a>', e)
    return e


def a_html(texto: str, enlaces: bool = True) -> str:
    h, en_lista = [], False
    for tipo, t in bloques(texto):
        if tipo != "li" and en_lista:
            h.append("</ul>")
            en_lista = False
        if tipo == "li":
            if not en_lista:
                h.append("<ul>")
                en_lista = True
            h.append(f"<li>{_inline_html(t, enlaces)}</li>")
        elif tipo == "h1":
            h.append(f"<h1>{_inline_html(t, False)}</h1>")
        elif tipo == "h2":
            h.append(f"<h2>{_inline_html(t, False)}</h2>")
        elif tipo == "hr":
            h.append("<hr>")
        else:
            h.append(f"<p>{_inline_html(t, enlaces)}</p>")
    if en_lista:
        h.append("</ul>")
    return "\n".join(h)


def a_texto_plano(t: str) -> str:
    return _NEG.sub(r"\1", t).replace("*", "")


def a_docx(texto: str, borrador: bool, pie: str = "") -> bytes:
    from docx import Document
    from docx.shared import Pt, RGBColor

    d = Document()
    d.styles["Normal"].font.name = "Calibri"
    d.styles["Normal"].font.size = Pt(11)
    if borrador:
        p = d.add_paragraph()
        r = p.add_run("BORRADOR — pendiente de revisión humana")
        r.bold = True
        r.font.color.rgb = RGBColor(0xB0, 0x30, 0x30)
    for tipo, t in bloques(texto):
        if tipo == "h1":
            d.add_heading(a_texto_plano(t), 0)
        elif tipo == "h2":
            d.add_heading(a_texto_plano(t), 2)
        elif tipo == "li":
            d.add_paragraph(a_texto_plano(t), style="List Bullet")
        elif tipo == "p":
            d.add_paragraph(a_texto_plano(t))
    if pie:
        d.add_paragraph(pie).runs[0].font.size = Pt(8)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


_CSS = """@page{size:A4;margin:2cm 1.8cm}body{font-family:sans-serif;font-size:10.5pt;color:#1b1b1b}
h1{color:#0b5c3b;font-size:18pt;border-bottom:2px solid #0b5c3b;padding-bottom:4px}h2{color:#0b5c3b;font-size:13pt}
.borrador{color:#b03030;font-weight:bold;border:1px solid #b03030;padding:4px 8px;display:inline-block}
a.cita{color:#0b5c3b;text-decoration:none;font-weight:bold}li{margin-bottom:3px}.pie{font-size:8pt;color:#666;margin-top:18px}"""


def _latin1(t: str) -> str:
    rep = {"—": "-", "–": "-", "·": "-", "≥": ">=", "≤": "<=", "“": '"', "”": '"', "‘": "'", "’": "'", "•": "-"}
    for k, v in rep.items():
        t = t.replace(k, v)
    return t.encode("latin-1", "replace").decode("latin-1")


def a_pdf(texto: str, borrador: bool, pie: str = "") -> bytes:
    """WeasyPrint si esta disponible (Tabla 7); si faltan sus librerias nativas, respaldo con fpdf2."""
    try:
        from weasyprint import HTML

        cuerpo = a_html(texto, enlaces=False)
        marca = '<p class="borrador">BORRADOR — pendiente de revisión humana</p>' if borrador else ""
        doc = f"<html><head><meta charset='utf-8'><style>{_CSS}</style></head><body>{marca}{cuerpo}" \
              f"<p class='pie'>{html.escape(pie)}</p></body></html>"
        return HTML(string=doc).write_pdf()
    except Exception:
        return _pdf_fpdf(texto, borrador, pie)


def _pdf_fpdf(texto: str, borrador: bool, pie: str) -> bytes:
    from fpdf import FPDF

    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(True, 18)
    pdf.add_page()
    if borrador:
        pdf.set_text_color(176, 48, 48)
        pdf.set_font("Helvetica", "B", 10)
        pdf.multi_cell(0, 6, _latin1("BORRADOR - pendiente de revision humana"), new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(0, 0, 0)
    for tipo, t in bloques(texto):
        t = _latin1(a_texto_plano(t))
        if tipo == "h1":
            pdf.set_font("Helvetica", "B", 16); pdf.set_text_color(11, 92, 59)
            pdf.multi_cell(0, 9, t, new_x="LMARGIN", new_y="NEXT"); pdf.set_text_color(0, 0, 0)
        elif tipo == "h2":
            pdf.ln(2); pdf.set_font("Helvetica", "B", 12); pdf.set_text_color(11, 92, 59)
            pdf.multi_cell(0, 7, t, new_x="LMARGIN", new_y="NEXT"); pdf.set_text_color(0, 0, 0)
        elif tipo == "li":
            pdf.set_font("Helvetica", "", 10)
            pdf.multi_cell(0, 5.5, "- " + t, new_x="LMARGIN", new_y="NEXT")
        elif tipo == "hr":
            pdf.ln(2)
        else:
            pdf.set_font("Helvetica", "", 10.5)
            pdf.multi_cell(0, 6, t, new_x="LMARGIN", new_y="NEXT")
    if pie:
        pdf.ln(4); pdf.set_font("Helvetica", "I", 8)
        pdf.multi_cell(0, 4, _latin1(pie), new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())


def ahora_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")
