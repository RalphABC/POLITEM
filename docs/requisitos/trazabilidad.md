# Matriz de trazabilidad

Fuente: Anexo A del anteproyecto (A.2, A.3, A.10). **Completar la columna Estado conforme avance el Sprint 0** (M=Debe, S=Deberia, C=Podria).

| ID | Requisito | MoSCoW | Modulo | Dia S0 | Estado |
|---|---|---|---|---|---|
| RF-01 | Importar exportacion eSByE CSV/XLSX (alias, validacion, filas rechazadas) | M | `application/importar_esbye; infrastructure/security/csv_sanitizer` | 1 | Pendiente |
| RF-02 | Buscar custodios por nombre, cedula o unidad | M | `api/admin; repositories` | 1 | Pendiente |
| RF-03 | Resumen del custodio (bienes, valor en libros, criticos, constatacion vencida) | S | `application/consultar_bienes; domain/calculo` | 2 | Pendiente |
| RF-04 | Informe de estado general | M | `application/generar_informe; rag/*` | 2 | Pendiente |
| RF-05 | Informe de bienes criticos y candidatos a baja | M | `application/generar_informe` | 2 | Pendiente |
| RF-06 | Informe de situacion de constatacion fisica | M | `application/generar_informe` | 2 | Pendiente |
| RF-07 | Consulta en lenguaje natural restringida al custodio | S | `rag/retrieval (filtro SQL obligatorio)` | 2 | Pendiente |
| RF-08 | Citas por codigo de bien con acceso a la evidencia | M | `rag/prompts; web/templates` | 2-4 | Pendiente |
| RF-09 | Validacion del informe y reintento unico | M | `rag/validator` | 3 | Pendiente |
| RF-10 | Calculo determinista (totales, depreciacion, valor en libros) | M | `domain/calculo` | 2 | Pendiente |
| RF-11 | Exportar a Word / PDF | S | `infrastructure/reports` | 4 | Pendiente |
| RF-12 | Control de acceso por rol | M | `api/deps; infrastructure/security` | 1,3 | Pendiente |
| RF-13 | Bitacora de auditoria | M | `application/auditar; infrastructure/db` | 3 | Pendiente |
| RF-14 | Proveedor de generacion/embeddings por configuracion con respaldo a plantilla | M | `infrastructure/llm; config` | 2 | Pendiente |
| RF-15 | Listado de bienes con filtros y paginacion | S | `api/custodio` | 4 | Pendiente |
| RF-16 | Reindexar tras carga de datos | S | `rag; application/importar_esbye` | 1-2 | Pendiente |
| RF-17 | Autenticacion de custodios registrados en eSByE (Argon2id) | M | `application/autenticar` | 1 | Pendiente |
| RF-18 | TOTP para administradores | S | `infrastructure/security/totp` | 3 | Pendiente |
| RF-19 | Aislamiento por custodio + RLS PostgreSQL | M | `infrastructure/db; tests/security` | 3 | Pendiente |
| RF-20 | Bitacora insert-only visible solo al admin | M | `application/auditar` | 3 | Pendiente |
| RF-21 | Portal del custodio e informe de bienes sin uso | S | `api/custodio` | 4 | Pendiente |
| RF-22 | Fechas de entrega/devolucion y avisos | C | `domain; web` | 4 | Pendiente |
| RF-23 | Tratamiento de datos no confiables (inyeccion de formulas / prompt injection) | M | `csv_sanitizer; rag/prompts` | 1-3 | Pendiente |
| RF-24 | Firma Modo A: FirmaEC asistida + validacion pyHanko | S | `infrastructure/signing` | 4 | Pendiente |
| RF-25 | Firma Modo B: manuscrita en celular por QR de un solo uso | S | `infrastructure/signing; api/firma` | 4 | Pendiente |
| RF-26 | PWA PC y celular | M | `web/` | 4 | Pendiente |

## No funcionales

| ID | Criterio | Verificacion |
|---|---|---|
| RNF-01 | Cifras 100 % = calculo determinista | tests/unit, evaluation |
| RNF-02 | 0 citas inexistentes; fidelidad >= 0,90 (RAGAS) | rag/validator, evaluation |
| RNF-03 | <=10 s plantilla; <=60 s p95 modelo local en perfil GPU; CPU: se reporta lo medido; listados <=2 s | scripts/benchmark |
| RNF-04 | 0 fugas entre custodios; HTTPS en produccion (sin SSO) | tests/security |
| RNF-05 | Privacidad: despliegue 100 % local | docker-compose |
| RNF-06 | SUS >= 70; informe en <=3 interacciones | evaluation/sus |
| RNF-07 | Capas desacopladas; cobertura >=70 % del nucleo | pytest --cov |
| RNF-08 | Windows 10/11 y Linux; imagen Docker | Dockerfile |
| RNF-09 | Importacion CSV/XLSX; adaptador sustituible | domain/ports |
| RNF-10 | Respaldo automatico a plantilla con aviso | infrastructure/llm |
| RNF-11 | Cada informe guarda evidencias, validacion, modelo y tiempos; bitacora insert-only | db |
| RNF-12 | Interfaz e informes 100 % en espanol | web |
| RNF-13 | Confidencialidad de la bitacora (solo admin) | tests/security |
| RNF-14 | Contingencia de firma (un solo modo si hay atraso) | signing |
| RNF-15 | Uso en movil | web (PWA) |
