# Día 1: Datos y autenticación

**Estado:** implementado y probado automáticamente en la construcción de la base funcional (21-12-2026).

## Qué se hizo
Esquema relacional (custodio, bien, chunk, informe, auditoría, firma), importación de la exportación de eSByE (alias de columnas, filas rechazadas, columnas sin mapear, neutralización de fórmulas), autenticación de custodios registrados (activación con código de un solo uso, Argon2id).

## Módulos
`infrastructure/db/models.py`, `esbye_adapter.py`, `application/importar_esbye.py`, `application/activacion.py`, `api/auth.py`

## Pruebas que lo respaldan
`tests/unit/test_importacion.py`, `tests/e2e/test_web.py::test_activacion_solo_con_codigo_valido`, `::test_importacion_web_con_filas_rechazadas`

## Evidencia gráfica (completar al ejecutar el sistema)
Agregar capturas a `docs/evidencias/capturas/dia-01-*.png` y enlazarlas aquí.

## Impedimentos y respaldo aplicado
Ninguno registrado. Ajustes pendientes: ver `docs/requisitos/trazabilidad.md`.
