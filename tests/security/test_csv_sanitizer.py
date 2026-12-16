import pytest

from politem.infrastructure.security.csv_sanitizer import neutralizar_celda

pytestmark = pytest.mark.security


@pytest.mark.parametrize("x", ["=1+1", "+cmd", "-2", "@SUM(A1)"])
def test_neutraliza(x):
    assert neutralizar_celda(x).startswith("'")


def test_texto_normal_intacto():
    assert neutralizar_celda("Laptop HP") == "Laptop HP"
