import pytest

pytestmark = [pytest.mark.integration, pytest.mark.security]


@pytest.mark.skip(reason="Sprint 0 Dia 3: requiere PostgreSQL con RLS")
def test_custodio_no_ve_bienes_de_otro():
    ...
