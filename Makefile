.PHONY: up down logs test fresh

up:            ## build + start the whole stack
	docker compose up --build

down:          ## stop everything
	docker compose down

logs:          ## tail backend logs (watch retrains fire)
	docker compose logs -f backend

test:          ## run backend unit tests locally
	cd backend && DATA_ROOT=/tmp/f1data python -m pytest tests/ -q

fresh:         ## wipe data volume and rebuild from scratch
	docker compose down -v && docker compose up --build
