# Atajos para Windows. Uso: .\scripts\dev.ps1 install|seed|run|test|lint|db-up|db-down
param([Parameter(Position=0)][string]$Tarea = "run")
switch ($Tarea) {
  "install" { python -m pip install -e ".[dev]" }
  "seed"    { politem seed }
  "run"     { uvicorn politem.main:app --reload --app-dir src }
  "test"    { pytest -q }
  "lint"    { ruff check src tests }
  "db-up"   { docker compose up -d db }
  "db-down" { docker compose down }
  default   { Write-Host "Tareas: install, seed, run, test, lint, db-up, db-down" }
}
