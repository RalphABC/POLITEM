# Arquitectura

Monolito modular en capas (presentacion, aplicacion, nucleo RAG/dominio, infraestructura). Cada capa depende solo de la inferior; el nucleo usa puertos (`domain/ports.py`).

Flujo: ingesta e indexacion al importar; consulta -> calculo determinista -> recuperacion hibrida (filtro por custodio + FTS + vectores, RRF) -> generacion -> validacion (un reintento) -> plantilla de respaldo.

Patrones: Repository, Adapter (eSByE), Strategy (LLM/Embedder), Factory, Facade (generar informe), Builder (prompt), Singleton (`get_settings`).

Decisiones en `adr/`.
