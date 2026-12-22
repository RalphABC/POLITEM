"""DDL especifico de PostgreSQL: pgvector (HNSW), texto completo, RLS y bitacora de solo insercion.

Se ejecuta con el rol propietario (POLITEM_ADMIN_DATABASE_URL). La aplicacion se conecta con un rol
sin privilegios de superusuario (politem_app), de modo que RLS se aplica siempre (negar por defecto).
"""

DDL = [
    "CREATE EXTENSION IF NOT EXISTS vector",
    "ALTER TABLE chunk ADD COLUMN IF NOT EXISTS tsv tsvector "
    "GENERATED ALWAYS AS (to_tsvector('spanish', texto)) STORED",
    "CREATE INDEX IF NOT EXISTS ix_chunk_tsv ON chunk USING gin (tsv)",
    "CREATE INDEX IF NOT EXISTS ix_chunk_hnsw ON chunk USING hnsw (embedding vector_cosine_ops)",
    # --- Seguridad por filas (RLS): sin politica = sin acceso ---
    "ALTER TABLE bien ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE bien FORCE ROW LEVEL SECURITY",
    "ALTER TABLE chunk ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE chunk FORCE ROW LEVEL SECURITY",
    "ALTER TABLE informe ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE informe FORCE ROW LEVEL SECURITY",
    "ALTER TABLE bien_sin_uso ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE bien_sin_uso FORCE ROW LEVEL SECURITY",
    "ALTER TABLE acta ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE acta FORCE ROW LEVEL SECURITY",
    *[
        f"DROP POLICY IF EXISTS pol_{t} ON {t}"
        for t in ("bien", "chunk", "informe", "bien_sin_uso", "acta")
    ],
    "CREATE POLICY pol_bien ON bien USING (current_setting('app.rol', true) IN ('analista','admin') "
    "OR custodio_id = NULLIF(current_setting('app.custodio_id', true), '')::int)",
    "CREATE POLICY pol_chunk ON chunk USING (current_setting('app.rol', true) IN ('analista','admin') "
    "OR custodio_id = NULLIF(current_setting('app.custodio_id', true), '')::int)",
    "CREATE POLICY pol_informe ON informe USING (current_setting('app.rol', true) IN "
    "('analista','admin') OR custodio_id = NULLIF(current_setting('app.custodio_id', true), '')::int)",
    "CREATE POLICY pol_bien_sin_uso ON bien_sin_uso USING (current_setting('app.rol', true) IN "
    "('analista','admin') OR custodio_id = NULLIF(current_setting('app.custodio_id', true), '')::int)",
    # el custodio solo ve las actas que se le enviaron
    "CREATE POLICY pol_acta ON acta USING (current_setting('app.rol', true) IN ('analista','admin') "
    "OR (estado = 'enviada' AND custodio_id = NULLIF(current_setting('app.custodio_id', true), '')::int))",
    # --- Bitacora de solo insercion ---
    """CREATE OR REPLACE FUNCTION auditoria_inmutable() RETURNS trigger AS $$
       BEGIN RAISE EXCEPTION 'auditoria es de solo insercion'; END; $$ LANGUAGE plpgsql""",
    "DROP TRIGGER IF EXISTS trg_auditoria_ro ON auditoria",
    "CREATE TRIGGER trg_auditoria_ro BEFORE UPDATE OR DELETE ON auditoria "
    "FOR EACH ROW EXECUTE FUNCTION auditoria_inmutable()",
    "DO $$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='politem_app') THEN "
    "CREATE ROLE politem_app LOGIN PASSWORD 'politem_app'; END IF; END $$",
    "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO politem_app",
    "REVOKE UPDATE, DELETE, TRUNCATE ON auditoria FROM politem_app",
    "GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO politem_app",
]
