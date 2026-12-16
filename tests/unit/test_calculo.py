from datetime import date
from decimal import Decimal

import pytest

from politem.domain.calculo import constatacion_vencida, depreciacion_acumulada, valor_en_libros


def test_depreciacion_tope_en_base_depreciable():
    dep = depreciacion_acumulada(Decimal("1000"), 5, date(2010, 1, 1), date(2026, 1, 1))
    assert dep == Decimal("900.00")  # 90 % del costo (residual 10 %)


def test_valor_en_libros_nuevo():
    assert valor_en_libros(Decimal("1000"), 10, date(2026, 1, 1), date(2026, 1, 1)) == Decimal("1000.00")


def test_vida_util_invalida():
    with pytest.raises(ValueError):
        depreciacion_acumulada(Decimal("1"), 0, date(2026, 1, 1), date(2026, 1, 2))


def test_constatacion_vencida():
    assert constatacion_vencida(None, date(2026, 1, 1))
    assert not constatacion_vencida(date(2025, 12, 1), date(2026, 1, 1))
    assert constatacion_vencida(date(2024, 1, 1), date(2026, 1, 1))
