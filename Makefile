.PHONY: dev-api dev-web test lint typecheck seed docker-up docker-down

dev-api:
	cd apps/api && uvicorn ragbench.main:app --reload

dev-web:
	cd apps/web && npm run dev

test:
	cd apps/api && python -m pytest -q

lint:
	cd apps/api && ruff check ragbench tests ../../scripts
	cd apps/web && npm run lint

typecheck:
	cd apps/web && npm run typecheck

seed:
	PYTHONPATH=apps/api python scripts/seed_demo.py

docker-up:
	docker compose up --build

docker-down:
	docker compose down
