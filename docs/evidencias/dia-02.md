# Día 2: Recuperación y generación

**Estado:** implementado y probado automáticamente en la construcción de la base funcional (21-12-2026).

## Qué se hizo
Un documento por bien, embeddings (hash n-gramas por defecto; multilingual-e5 opcional), recuperación híbrida con filtro obligatorio por custodio (texto completo + vectores) fusionada con RRF, cálculo determinista de totales y depreciación lineal con residual del 10 %, generación con plantilla determinista u Ollama.

## Módulos
`rag/*`, `domain/calculo.py`, `application/estadisticas.py`

## Pruebas que lo respaldan
`tests/unit/test_calculo.py`, `test_rrf.py`, `tests/integration/test_informes.py`, `test_ollama.py`

## Evidencia gráfica (completar al ejecutar el sistema)
Agregar capturas a `docs/evidencias/capturas/dia-02-*.png` y enlazarlas aquí.

## Impedimentos y respaldo aplicado
Ninguno registrado. Ajustes pendientes: ver `docs/requisitos/trazabilidad.md`.
