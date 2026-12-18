PYTHON := /opt/anaconda3/envs/insuretwin/bin/python

.PHONY: setup test evaluate health backend frontend docker-up docker-down
setup:
	cd backend && $(PYTHON) -m pip install -r requirements.txt
	cd frontend && npm ci
test:
	cd backend && $(PYTHON) -m pytest -q
	cd frontend && npm run lint && npm test -- --run && npm run build
evaluate:
	cd backend && $(PYTHON) -m evaluation.runner
health:
	curl --fail http://localhost:8000/api/health/ready
backend:
	cd backend && $(PYTHON) -m uvicorn app.main:app --reload --port 8000
frontend:
	cd frontend && npm run dev
docker-up:
	docker compose up --build
docker-down:
	docker compose down
