# Ubicación de capas y patrones en el código

| Capa / patrón | Módulo |
|---|---|
| Presentación | `web/templates`, `web/static` (Jinja2 + HTMX + PWA) |
| API / aplicación | `api/*.py` (routers), `application/*.py` (casos de uso: `generar_informe`, `importar_esbye`, `firmar`, `auditar`, `estadisticas`, `activacion`) |
| Núcleo RAG y dominio | `rag/chunking.py`, `retrieval.py`, `rrf.py`, `prompts.py`, `generation.py`, `validator.py`, `seguridad_datos.py`; `domain/calculo.py`, `domain/ports.py` |
| Infraestructura | `infrastructure/db` (SQLAlchemy, PostgreSQL+pgvector, RLS), `esbye_adapter.py`, `repositories`, `reports`, `signing`, `security`; `config.py` |
| Repository | `infrastructure/repositories/bienes.py` |
| Adapter | `infrastructure/esbye_adapter.py` |
| Strategy | `Embedder` (`HashEmbedder`, `E5Embedder`) y generador (`PlantillaGenerador`, `OllamaGenerador`) |
| Factory | `crear_embedder()`, `crear_generador()` |
| Facade | `application/generar_informe.generar()` |
| Builder | `rag/prompts.ConstructorPrompt` |
| Singleton | `config.get_settings()` |

## Flujo de «generar informe»
1. Autorización (un custodio solo accede a lo suyo; si no, se audita `acceso_denegado`).
2. Cálculo determinista de cifras (`estadisticas.calcular`), nunca por el modelo.
3. Recuperación híbrida con filtro obligatorio por custodio: texto completo + vectores, fusión RRF.
4. Generación (Ollama o plantilla) con el contenido recuperado tratado como dato.
5. Validación (citas, cifras, cantidades, bienes críticos); un reintento correctivo; respaldo a plantilla.
6. Persistencia del informe con evidencias, validación, modelo y tiempos, y registro de auditoría.

## Dos motores de base de datos
SQLite (por defecto, sin instalar nada) y PostgreSQL + pgvector (piloto: HNSW, `tsvector`, RLS, bitácora con privilegios revocados). Las pruebas de `tests/integration/test_postgres.py` validan la ruta PostgreSQL.
