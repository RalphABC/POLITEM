"""Salida del acta de constatación (formato institucional fijo): HTML, Word, PDF y anexo con la matriz (Excel).

El diseño replica el formato entregado por la Unidad de Bienes: encabezado institucional, título subrayado,
dependencia, N.º de acta, texto justificado, tabla de tres filas, constancia y bloque de firmas.
"""
from __future__ import annotations

import base64
import html
import io
from decimal import Decimal
from pathlib import Path

from politem.infrastructure.reports.render import _latin1 as _lat
from politem.infrastructure.security.csv_sanitizer import neutralizar_celda as _n

ENCABEZADO = Path(__file__).parent / "assets" / "encabezado_acta.png"

_CSS = (Path(__file__).resolve().parents[2] / "web" / "static" / "css" / "acta.css").read_text(encoding="utf-8")
_PAGE = "@page{size:A4;margin:8mm 22mm 14mm 22mm;@bottom-right{content:'P á g i n a ' counter(page) ' | ' counter(pages);font-family:Calibri,sans-serif;font-size:8pt;color:#777}}"


def _e(t: str) -> str:
    return html.escape(t or "")


def cuerpo_html(est: dict, banner_src: str) -> str:
    f = est["firmas"]
    filas = "".join(f"<tr><td>{_e(k)}</td><td>{_e(v)}</td></tr>" for k, v in est["tabla"])
    return f"""<div class="acta"><img class="banner" src="{banner_src}" alt="ESPOCH - Unidad de Administración de Bienes y Bodegas">
<p class="titulo"><u>{_e(est['titulo'])}</u></p><p class="dep">{_e(est['ubicacion'])}</p>
<p class="num">ACTA N. ° {_e(est['numero'])}</p>
<p>{_e(est['apertura'])}</p><table class="t">{filas}</table>
<p>{_e(est['adjunto'])}</p><p>{_e(est['cierre'])}</p>
<div class="firma-c"><p class="n">{_e(f['custodio']['nombre'])}</p><p class="c">{_e(f['custodio']['cargo'])}</p></div>
<table class="f"><tr><td><p class="n">{_e(f['analista']['nombre'])}</p><p class="c">{_e(f['analista']['cargo'])}</p></td>
<td><p class="n">{_e(f['coordinador']['nombre'])}</p><p class="c">{_e(f['coordinador']['cargo'])}</p></td></tr></table></div>"""


def a_pdf(est: dict) -> bytes:
    """WeasyPrint si está disponible; si no, respaldo con fpdf2 (mismo contenido y orden)."""
    try:
        from weasyprint import HTML

        uri = "data:image/png;base64," + base64.b64encode(ENCABEZADO.read_bytes()).decode()
        doc = f"<html><head><meta charset='utf-8'><style>{_PAGE}{_CSS}</style></head><body>{cuerpo_html(est, uri)}</body></html>"
        return HTML(string=doc).write_pdf()
    except Exception:
        return _pdf_fpdf(est)


def _pdf_fpdf(est: dict) -> bytes:
    from fpdf import FPDF

    def _latin1(t):
        return _lat(t.replace("…", "..."))

    pdf = FPDF(format="A4")
    pdf.set_margins(22, 6, 22)
    pdf.set_auto_page_break(True, 14)
    pdf.add_page()
    ancho = 210 - 44
    pdf.image(str(ENCABEZADO), x=22, y=6, w=ancho)
    pdf.set_y(6 + ancho * 1.33 / 7.35 + 8)
    t = est["titulo"]
    pdf.set_font("Times", "U", 13.5)
    pdf.cell(0, 7, _latin1(t), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Times", "", 13.5)
    pdf.multi_cell(0, 7, _latin1(est["ubicacion"]), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    pdf.set_font("Times", "B", 13.5)
    pdf.cell(0, 7, _latin1(f"ACTA N. \xb0 {est['numero']}"), align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    pdf.set_font("Times", "", 12)
    pdf.multi_cell(0, 5.6, _latin1(est["apertura"]), align="J", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    w = ancho * 0.78
    x0 = 22 + (ancho - w) / 2
    for k, v in est["tabla"]:
        pdf.set_x(x0)
        pdf.cell(w / 2, 6, _latin1(k), border=1, align="C")
        pdf.cell(w / 2, 6, _latin1(v), border=1, align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    pdf.multi_cell(0, 5.6, _latin1(est["adjunto"]), align="J", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    pdf.multi_cell(0, 5.6, _latin1(est["cierre"]), align="J", new_x="LMARGIN", new_y="NEXT")
    f = est["firmas"]
    pdf.ln(20)
    pdf.cell(0, 6, _latin1(f["custodio"]["nombre"]), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Times", "B", 12)
    pdf.cell(0, 6, _latin1(f["custodio"]["cargo"]), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(18)
    y = pdf.get_y()
    for i, k in enumerate(("analista", "coordinador")):
        pdf.set_xy(22 + i * ancho / 2, y)
        pdf.set_font("Times", "", 12)
        pdf.cell(ancho / 2, 6, _latin1(f[k]["nombre"]), align="C")
        pdf.set_xy(22 + i * ancho / 2, y + 6)
        pdf.set_font("Times", "B", 8.5)
        pdf.cell(ancho / 2, 5, _latin1(f[k]["cargo"]), align="C")
    pdf.set_y(-14)
    pdf.set_auto_page_break(False)
    pdf.set_font("Helvetica", "", 8)
    pdf.cell(0, 5, f"P a g i n a {pdf.page_no()} | {pdf.page_no()}", align="R")
    return bytes(pdf.output())


def a_docx(est: dict) -> bytes:
    from docx import Document
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt

    d = Document()
    sec = d.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.2)
    sec.top_margin, sec.bottom_margin = Cm(0.8), Cm(1.5)
    st = d.styles["Normal"]
    st.font.name, st.font.size = "Times New Roman", Pt(12)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")

    def par(txt="", al="j", b=False, u=False, size=12, antes=0, desp=9):
        p = d.add_paragraph()
        p.alignment = {"j": WD_ALIGN_PARAGRAPH.JUSTIFY, "c": WD_ALIGN_PARAGRAPH.CENTER, "r": WD_ALIGN_PARAGRAPH.RIGHT}[al]
        p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(antes), Pt(desp)
        if txt:
            r = p.add_run(txt)
            r.bold, r.underline, r.font.size = b, u, Pt(size)
        return p

    pb = d.add_paragraph()
    pb.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pb.paragraph_format.space_after = Pt(6)
    pb.add_run().add_picture(str(ENCABEZADO), width=Cm(16.6))
    par(est["titulo"], "c", u=True, size=13.5, antes=6, desp=0)
    par(est["ubicacion"], "c", size=13.5, desp=8)
    par(f"ACTA N. ° {est['numero']}", "r", b=True, size=13.5, desp=10)
    par(est["apertura"])
    t = d.add_table(rows=0, cols=2)
    t.style, t.alignment, t.autofit = "Table Grid", WD_TABLE_ALIGNMENT.CENTER, False
    for k, v in est["tabla"]:
        c = t.add_row().cells
        c[0].width = c[1].width = Cm(6.5)
        for cel, txt in zip(c, (k, v), strict=True):
            cel.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
            cel.paragraphs[0].paragraph_format.space_after = Pt(0)
            cel.paragraphs[0].add_run(txt)
    par("", desp=2)
    par(est["adjunto"])
    par(est["cierre"], desp=40)
    f = est["firmas"]
    par(f["custodio"]["nombre"], "c", desp=4)
    par(f["custodio"]["cargo"], "c", b=True, desp=44).paragraph_format.keep_with_next = True
    t2 = d.add_table(rows=1, cols=2)
    t2.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
    for cel, k in zip(t2.rows[0].cells, ("analista", "coordinador"), strict=True):
        p = cel.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(4)
        p.add_run(f[k]["nombre"])
        q = cel.add_paragraph()
        q.alignment = WD_ALIGN_PARAGRAPH.CENTER
        q.add_run(f[k]["cargo"]).bold = True
        q.runs[0].font.size = Pt(8.5)
    pie = sec.footer.paragraphs[0]
    pie.alignment = WD_ALIGN_PARAGRAPH.RIGHT

    def campo(codigo):
        r = pie.add_run()
        r.font.size = Pt(8)
        for tipo, txt in (("begin", None), (None, codigo), ("end", None)):
            if tipo:
                e = OxmlElement("w:fldChar")
                e.set(qn("w:fldCharType"), tipo)
            else:
                e = OxmlElement("w:instrText")
                e.set(qn("xml:space"), "preserve")
                e.text = txt
            r._r.append(e)

    pie.add_run("P á g i n a ").font.size = Pt(8)
    campo("PAGE")
    pie.add_run(" | ").font.size = Pt(8)
    campo("NUMPAGES")
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def anexo_xlsx(est: dict, bienes: list, dep_de) -> bytes:
    """Matriz de los bienes verificados (el 'documento adjunto' del acta): mismos datos de la matriz eSByE."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    ws.title = "Bienes verificados"
    ws.append([f"Anexo del acta N.° {est['numero']} — {est['ubicacion']}"])
    ws["A1"].font = Font(bold=True, size=12)
    ws.append([f"Fuente: matriz de eSByE importada en POLITEM (corte {est.get('fecha_corte_matriz') or '—'})."])
    ws.append([])
    ws.append(["Código", "Descripción", "Marca", "Modelo", "Serie", "Estado", "Custodio", "Valor contable",
               "Dep. acumulada", "Valor en libros"])
    for c in ws[4]:
        c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="0B5C3B")
    for b in bienes:
        dep = dep_de(b)
        ws.append([b.codigo, _n(b.descripcion), _n(b.marca), _n(b.modelo), _n(b.serie), b.estado, _n(b.custodio.nombre),
                   float(b.valor_adquisicion), float(dep), float(Decimal(b.valor_adquisicion) - dep)])
    ini, fin = 5, 4 + len(bienes)
    ws.append(["TOTAL", f"{len(bienes)} ítems", "", "", "", "", "", f"=SUM(H{ini}:H{fin})", f"=SUM(I{ini}:I{fin})",
               f"=SUM(J{ini}:J{fin})"])
    for c in ws[ws.max_row]:
        c.font = Font(bold=True)
    for fila in ws.iter_rows(min_row=5, min_col=8, max_col=10):
        for c in fila:
            c.number_format = "#,##0.00"
    for i, w in enumerate([14, 34, 14, 18, 16, 10, 24, 14, 14, 14], 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A5"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
