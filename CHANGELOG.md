# Changelog

## [0.3.0] - 2026-12-21 — Actas de constatación física
- Acta por dependencia con el formato institucional fijo; solo varían dependencia, responsable, firmantes, fecha, N.º y cifras (de la matriz eSByE).
- Emisión individual y por lote, vista previa, Word/PDF/Excel (anexo), envío al custodio y anulación; auditoría y RLS.

## [0.2.0] - 2026-12-21 — Prototipo funcional
- Importación eSByE, autenticación (Argon2id, TOTP admin), aislamiento por custodio (filtro + RLS), auditoría inmutable con cadena de hashes.
- RAG híbrido (FTS + vectores + RRF), cálculo determinista, validador con reintento y respaldo, proveedor Ollama.
- Informes con evidencias y trazabilidad, exportación Word/PDF, firma Modo A (pyHanko) y Modo B (celular).
- Interfaz web PWA, portal del custodio, panel de la Unidad de Bienes y del administrador.

## [0.1.0] - Base del prototipo
- Estructura de capas, CI, Docker Compose; PoC anterior movido a `legacy/poc-demo`.
