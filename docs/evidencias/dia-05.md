# Día 5: Pruebas, ajustes y despliegue

**Estado:** implementado y probado automáticamente en la construcción de la base funcional (21-12-2026).

## Qué se hizo
Pruebas de aislamiento y de cifras, ajustes, Docker Compose con pgvector, CI y manual de instalación (README).

## Módulos
`Dockerfile`, `docker-compose.yml`, `.github/workflows/ci.yml`, `README.md`

## Pruebas que lo respaldan
`pytest` completo; ruta PostgreSQL: `pip install -e ".[dev,pgtest]" && pytest -m integration`

## Evidencia gráfica (completar al ejecutar el sistema)
Agregar capturas a `docs/evidencias/capturas/dia-05-*.png` y enlazarlas aquí.

## Impedimentos y respaldo aplicado
Ninguno registrado. Ajustes pendientes: ver `docs/requisitos/trazabilidad.md`.
