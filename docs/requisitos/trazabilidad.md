# Matriz de trazabilidad

Fuente: Anexo A del anteproyecto (A.2, A.3, A.10). Estado al 21-12-2026 (base funcional, verificable con `pytest`) (M=Debe, S=Deberia, C=Podria).

| ID | Requisito | MoSCoW | Modulo | Dia S0 | Estado |
|---|---|---|---|---|---|
| RF-01 | Importar exportacion eSByE CSV/XLSX (alias, validacion, filas rechazadas) | M | `application/importar_esbye; infrastructure/security/csv_sanitizer` | 1 | Implementado |
| RF-02 | Buscar custodios por nombre, cedula o unidad | M | `api/admin; repositories` | 1 | Implementado |
| RF-03 | Resumen del custodio (bienes, valor en libros, criticos, constatacion vencida) | S | `application/consultar_bienes; domain/calculo` | 2 | Implementado |
| RF-04 | Informe de estado general | M | `application/generar_informe; rag/*` | 2 | Implementado |
| RF-05 | Informe de bienes criticos y candidatos a baja | M | `application/generar_informe` | 2 | Implementado |
| RF-06 | Informe de situacion de constatacion fisica | M | `application/generar_informe` | 2 | Implementado |
| RF-07 | Consulta en lenguaje natural restringida al custodio | S | `rag/retrieval (filtro SQL obligatorio)` | 2 | Implementado |
| RF-08 | Citas por codigo de bien con acceso a la evidencia | M | `rag/prompts; web/templates` | 2-4 | Implementado |
| RF-09 | Validacion del informe y reintento unico | M | `rag/validator` | 3 | Implementado |
| RF-10 | Calculo determinista (totales, depreciacion, valor en libros) | M | `domain/calculo` | 2 | Implementado |
| RF-11 | Exportar a Word / PDF | S | `infrastructure/reports` | 4 | Implementado |
| RF-12 | Control de acceso por rol | M | `api/deps; infrastructure/security` | 1,3 | Implementado |
| RF-13 | Bitacora de auditoria | M | `application/auditar; infrastructure/db` | 3 | Implementado |
| RF-14 | Proveedor de generacion/embeddings por configuracion con respaldo a plantilla | M | `infrastructure/llm; config` | 2 | Implementado. Ollama probado con respuestas simuladas; falta medir con un modelo real |
| RF-15 | Listado de bienes con filtros y paginacion | S | `api/custodio` | 4 | Implementado |
| RF-16 | Reindexar tras carga de datos | S | `rag; application/importar_esbye` | 1-2 | Implementado |
| RF-17 | Autenticacion de custodios registrados en eSByE (Argon2id) | M | `application/autenticar` | 1 | Implementado |
| RF-18 | TOTP para administradores | S | `infrastructure/security/totp` | 3 | Implementado |
| RF-19 | Aislamiento por custodio + RLS PostgreSQL | M | `infrastructure/db; tests/security` | 3 | Implementado |
| RF-20 | Bitacora insert-only visible solo al admin | M | `application/auditar` | 3 | Implementado |
| RF-21 | Portal del custodio e informe de bienes sin uso | S | `api/custodio` | 4 | Implementado |
| RF-22 | Fechas de entrega/devolucion y avisos | C | `domain; web` | 4 | Implementado (avisos a 30 días y vencidos) |
| RF-23 | Tratamiento de datos no confiables (inyeccion de formulas / prompt injection) | M | `csv_sanitizer; rag/prompts` | 1-3 | Implementado |
| RF-24 | Firma Modo A: FirmaEC asistida + validacion pyHanko | S | `infrastructure/signing` | 4 | Implementado. Requiere cargar los certificados raíz de confianza en `var/confianza/` |
| RF-25 | Firma Modo B: manuscrita en celular por QR de un solo uso | S | `infrastructure/signing; api/firma` | 4 | Implementado |
| RF-26 | PWA PC y celular | M | `web/` | 4 | Implementado |

## No funcionales

| ID | Criterio | Verificacion | Estado |
|---|---|---|---|
| RNF-01 | Cifras 100 % = calculo determinista | tests/unit, evaluation | Probado (unitarias e integración) |
| RNF-02 | 0 citas inexistentes; fidelidad >= 0,90 (RAGAS) | rag/validator, evaluation | Validador implementado; RAGAS pendiente (evaluación) |
| RNF-03 | <=10 s plantilla; <=60 s p95 modelo local en perfil GPU; CPU: se reporta lo medido; listados <=2 s | scripts/benchmark | Plantilla medida: 8–25 ms; modelo local por medir |
| RNF-04 | 0 fugas entre custodios; HTTPS en produccion (sin SSO) | tests/security | Probado (HTTP y PostgreSQL RLS); HTTPS al desplegar |
| RNF-05 | Privacidad: despliegue 100 % local | docker-compose | Prompts sin nombres ni cédulas; solo proveedores locales |
| RNF-06 | SUS >= 70; informe en <=3 interacciones | evaluation/sus | Pendiente (SUS con usuarios) |
| RNF-07 | Capas desacopladas; cobertura >=70 % del nucleo | pytest --cov | 83 % de cobertura global (`pytest --cov`) |
| RNF-08 | Windows 10/11 y Linux; imagen Docker | Dockerfile | Python 3.10+ y Docker; falta probar en el equipo del piloto |
| RNF-09 | Importacion CSV/XLSX; adaptador sustituible | domain/ports | Implementado (adapter + puertos) |
| RNF-10 | Respaldo automatico a plantilla con aviso | infrastructure/llm | Probado |
| RNF-11 | Cada informe guarda evidencias, validacion, modelo y tiempos; bitacora insert-only | db | Implementado |
| RNF-12 | Interfaz e informes 100 % en espanol | web | Implementado |
| RNF-13 | Confidencialidad de la bitacora (solo admin) | tests/security | Probado |
| RNF-14 | Contingencia de firma (un solo modo si hay atraso) | signing | Implementado (dos modos independientes) |
| RNF-15 | Uso en movil | web (PWA) | Implementado (PWA, diseño adaptable); falta probar en celular real |

## Extensión solicitada: acta de constatación física de bienes (formato de la Unidad de Bienes)
No corresponde a un RF numerado del anteproyecto; se agrega a pedido del autor con el formato institucional entregado (`EXT. MORONA - BODEGA.docx`) y el flujo de la demo anterior (`legacy/poc-demo`).

| Ref. | Descripción | Componente | Estado |
|---|---|---|---|
| EXT-01 | Acta por dependencia con formato fijo (solo cambian dependencia, responsable, firmantes, fecha, N.º y cifras) | `domain/acta; application/actas` | Implementado |
| EXT-02 | Cifras de la matriz eSByE: ítems, valor contable y depreciación acumulada (valor contable − valor en libros de eSByE) | `application/actas` | Implementado |
| EXT-03 | Salida Word, PDF y anexo Excel con la matriz de bienes verificados | `infrastructure/reports/acta_render` | Implementado |
| EXT-04 | Emisión individual y por lote; envío al custodio responsable; anulación | `api/actas` | Implementado |
| EXT-05 | El custodio solo ve las actas enviadas a él (filtro + RLS); todo queda en la bitácora | `api/actas; db/postgres` | Implementado |
| EXT-06 | Firma del acta con FirmaEC / manuscrita (reutilizar `application/firmar`) | — | Pendiente |

