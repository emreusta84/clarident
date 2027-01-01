.PHONY: up down logs test seed lint ios-gen

up:
	docker compose up --build -d
	@echo "API: http://localhost:8000/docs"

down:
	docker compose down

logs:
	docker compose logs -f api

test:
	docker compose run --rm -e AUTO_SEED=false api pytest

seed:
	docker compose run --rm api python -m app.scripts.seed --reset

lint:
	docker compose run --rm api ruff check app tests

ios-gen:
	cd ios && xcodegen generate
