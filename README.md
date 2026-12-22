# POLITEM

Asistente web basado en IA (RAG) para generar **informes verificables** y consultar de forma segura los bienes asignados a custodios en la Unidad de Bienes de la ESPOCH. Trabajo de titulación, Carrera de Software, FIE – ESPOCH.

**Estado:** prototipo funcional (base de Sprint 0). Trazabilidad requisito → módulo → prueba en [`docs/requisitos/trazabilidad.md`](docs/requisitos/trazabilidad.md).

## Qué hace
- Importa la exportación de eSByE (CSV/XLSX): alias de columnas, validación, filas rechazadas, columnas sin mapear, neutralización de fórmulas.
- Genera informes (estado general, críticos, constatación física, consulta en lenguaje natural) con **citas por código de bien**, cifras calculadas por código y un **validador** (citas, cifras, bienes críticos) con un reintento y respaldo a plantilla.
- Emite el **acta de constatación física de bienes** por dependencia con el formato institucional fijo (Word, PDF y anexo Excel) y la envía al custodio responsable.
- Recuperación híbrida: filtro obligatorio por custodio + texto completo + vectores, fusionados con RRF.
- Cada custodio ve solo sus bienes; bitácora de auditoría de solo inserción visible solo al administrador (TOTP).
- Exporta a Word y PDF; firma del informe: **Modo A** (FirmaEC + validación con pyHanko) y **Modo B** (manuscrita en el celular por QR de un solo uso).
- Interfaz web adaptable a PC y celular (PWA).

## Inicio rápido (Windows PowerShell, Python 3.10+)
```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1
copy .env.example .env
.\scripts\dev.ps1 install
.\scripts\dev.ps1 seed      # importa datos FICTICIOS y crea usuarios de demostración
.\scripts\dev.ps1 run       # http://127.0.0.1:8000
.\scripts\dev.ps1 test
```
`seed` imprime la clave de demostración y la cédula de tres custodios activados. Usuarios: `analista` (Unidad de Bienes) y `admin` (configura TOTP en su primer ingreso). **Solo para desarrollo**: con `POLITEM_ENV=prod` el seed se niega.

Por defecto usa SQLite (no requiere instalar nada). Para el piloto, PostgreSQL + pgvector:
```powershell
docker compose up -d db
# en .env: POLITEM_DATABASE_URL y POLITEM_ADMIN_DATABASE_URL (ver .env.example)
politem seed
```
Modelo local (opcional): instale Ollama, `ollama pull llama3.1:8b` y ponga `POLITEM_LLM_PROVIDER=ollama`. Si el modelo falla o alucina, se usa la plantilla determinista y el informe lo indica.

PDF: WeasyPrint si sus librerías nativas están disponibles; si no, un respaldo con fpdf2 (el sistema funciona igual).

## Estructura
| Ruta | Contenido |
|---|---|
| `src/politem/` | `domain`, `application`, `rag`, `infrastructure`, `api`, `web` (ver `docs/arquitectura/capas.md`) |
| `tests/` | unit, integration (incl. PostgreSQL), security, e2e |
| `docs/` | anteproyecto, arquitectura, requisitos, seguridad, evidencias por día |
| `evaluation/` | RAGAS/ARES, tiempos, SUS (objetivo d y e) |
| `data/sample/` | exportación **ficticia** con la estructura de eSByE (`scripts/generar_muestra.py`) |
| `legacy/poc-demo/` | demo anterior (antecedente de diseño del Anexo A) |

## Datos
Nunca suba exportaciones reales: `data/real/` está ignorado por git. Los datos de ejemplo son inventados.

## Límites
Los informes requieren revisión humana antes de su uso oficial. La firma manuscrita no equivale jurídicamente a la firma electrónica. Ver `docs/seguridad/README.md`.
