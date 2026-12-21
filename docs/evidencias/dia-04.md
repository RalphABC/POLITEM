# Día 4: Interfaz y firma

**Estado:** implementado y probado automáticamente en la construcción de la base funcional (21-12-2026).

## Qué se hizo
Interfaz web adaptable (PC y celular, PWA), portal del custodio (filtros, paginación, avisos de devolución, bienes sin uso), informe con pestañas Informe/Evidencias/Trazabilidad/Firma, exportación a Word y PDF, firma Modo A (pyHanko) y Modo B (manuscrita por QR con OTP).

## Módulos
`web/templates`, `web/static`, `api/*`, `application/firmar.py`, `infrastructure/signing`

## Pruebas que lo respaldan
`tests/integration/test_firma.py`, `tests/e2e/test_web.py`

## Evidencia gráfica (completar al ejecutar el sistema)
Agregar capturas a `docs/evidencias/capturas/dia-04-*.png` y enlazarlas aquí.

## Impedimentos y respaldo aplicado
Ninguno registrado. Ajustes pendientes: ver `docs/requisitos/trazabilidad.md`.
