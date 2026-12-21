.DEFAULT_GOAL := help
.PHONY: help up down logs ps seed test lint cov security backup restore load leak chaos recover reset

help:           ## Show this help
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'

up:             ## Build and start the whole stack (app, db, nginx, prometheus, grafana)
	@test -f .env || cp .env.example .env
	docker compose up --build -d
	@echo "App: http://localhost:8080  | Grafana: http://localhost:3000  | Prometheus: http://localhost:9090"

down:           ## Stop the stack (data is kept)
	docker compose down

reset:          ## Stop the stack AND wipe all data
	docker compose down -v

logs:           ## Follow app logs (JSON)
	docker compose logs -f web

ps:             ## Show container status and health
	docker compose ps

seed:           ## Load demo data (safe to repeat)
	docker compose exec web python seed.py

test:           ## Run unit tests
	pytest -q

cov:            ## Tests with coverage
	pytest -q --cov=app --cov-report=term-missing

lint:           ## Lint with ruff
	ruff check .

security:       ## Static security scan
	bandit -r app -ll

backup:         ## Dump the MySQL database to ./backups
	./scripts/backup.sh

restore:        ## Restore from a dump: make restore FILE=backups/xxx.sql
	./scripts/restore.sh $(FILE)

load:           ## Generate traffic so Grafana graphs move
	python scripts/loadgen.py --duration 60

leak:           ## Simulate an overnight leak for the demo user
	python scripts/loadgen.py --leak

chaos:          ## Kill the web container (watch the alert fire in Prometheus)
	docker compose stop web

recover:        ## Bring the web container back
	docker compose start web
