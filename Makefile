.PHONY: install run test lint db-up db-down
install:
	python -m pip install -e ".[dev]"
run:
	uvicorn politem.main:app --reload --app-dir src
test:
	pytest -m "not integration" -q
lint:
	ruff check src tests
db-up:
	docker compose up -d db
db-down:
	docker compose down
