# ADR-0001: Monolito modular con FastAPI y PostgreSQL+pgvector

**Estado:** aceptada

**Contexto:** prototipo de 5 dias, un servidor, datos relacionales y vectores con aislamiento por custodio.

**Decision:** FastAPI + Jinja2/HTMX, PostgreSQL con pgvector, RLS.

**Consecuencias:** una sola base permite aplicar el filtro por custodio al unir SQL, FTS y vectores.
