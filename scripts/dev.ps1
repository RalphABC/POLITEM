# Atajos para Windows. Uso: .\scripts\dev.ps1 install|run|test|db-up|db-down
param([Parameter(Position=0)][string]$Tarea = "run")
switch ($Tarea) {
  "install" { python -m pip install -e ".[dev]" }
  "run"     { uvicorn politem.main:app --reload --app-dir src }
  "test"    { pytest -m "not integration" -q }
  "db-up"   { docker compose up -d db }
  "db-down" { docker compose down }
  default   { Write-Host "Tareas: install, run, test, db-up, db-down" }
}
