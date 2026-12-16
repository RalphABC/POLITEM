# POLITEM

Sistema web con IA verificable (RAG) para el control de bienes por custodio, con informes trazables y acceso seguro. Trabajo de titulacion, Carrera de Software, FIE - ESPOCH.

**Estado:** base del prototipo (Sprint 0, ver `docs/requisitos/plan_sprint0.md`).

## Inicio rapido (Windows PowerShell)

```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1
copy .env.example .env
.\scripts\dev.ps1 install
.\scripts\dev.ps1 test
.\scripts\dev.ps1 run      # http://127.0.0.1:8000
docker compose up -d db      # PostgreSQL + pgvector
```

## Estructura

| Ruta | Contenido |
|---|---|
| `src/politem/` | domain, application, rag, infrastructure, api, web |
| `tests/` | unit, integration, security, e2e, golden |
| `docs/` | anteproyecto, arquitectura, requisitos, seguridad, evidencias |
| `evaluation/` | RAGAS/ARES, tiempos, SUS |
| `data/` | sample (ficticio), normativa, real (ignorado por git) |
| `legacy/` | PoC anterior (antecedente) |

Trazabilidad requisito -> modulo: `docs/requisitos/trazabilidad.md`. Flujo de trabajo: `CONTRIBUTING.md`.
