from decimal import Decimal

from politem.rag.validator import normalizar_monto, validar


def test_normaliza_formatos():
    assert normalizar_monto("1.234,56") == Decimal("1234.56")
    assert normalizar_monto("1,234.56") == Decimal("1234.56")
    assert normalizar_monto("160,18") == Decimal("160.18")


def test_detecta_cita_cifra_y_omision():
    v = validar("- [A-1] ok USD 10,00 y [Z-9] USD 99,99. 7 bienes.", {"A-1", "B-2"}, {Decimal("10.00")}, {3},
                ["A-1", "B-2"])
    assert v.citas_inexistentes == ["Z-9"] and v.cifras_no_verificadas == ["99,99"]
    assert v.conteos_no_verificados == ["7"] and v.criticos_omitidos == ["B-2"] and not v.ok


def test_texto_correcto():
    assert validar("- [A-1] USD 10,00. 3 bienes.", {"A-1"}, {Decimal("10.00")}, {3}, ["A-1"]).ok
