from politem.infrastructure.esbye_adapter import importar

CSV = ("Código Bien,Descripción,Estado,Cédula Custodio,Custodio Actual,Valor Contable,Vida Útil,Columna Rara\n"
       "A-1,Silla,Bueno,123,Ana,100.50,5,x\n"
       "A-2,=cmd|' /C calc'!A0,Malo,123,Ana,50,3,y\n"
       "A-3,Mesa,Excelente,123,Ana,10,3,z\n"
       "A-1,Repetido,Bueno,123,Ana,10,3,z\n"
       ",Sin codigo,Bueno,123,Ana,10,3,z\n")


def test_alias_rechazos_sin_mapear_y_formulas():
    r = importar("x.csv", CSV.encode("utf-8"))
    assert r.ok and len(r.filas) == 2 and len(r.rechazos) == 3
    assert r.sin_mapear == ["Columna Rara"]
    assert r.filas[1].descripcion.startswith("'=")  # formula neutralizada
    assert {x["fila"] for x in r.rechazos} == {4, 5, 6}


def test_columnas_obligatorias_faltantes():
    r = importar("x.csv", b"Descripcion,Estado\nSilla,Bueno\n")
    assert not r.ok and "codigo" in r.faltantes
