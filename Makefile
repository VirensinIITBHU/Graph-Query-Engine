# Common tasks. Requires Docker (your user must be in the docker group).
COMPOSE = docker compose

.PHONY: up down seed logs reset test test-backend test-data test-live test-frontend

up:            ## build and start everything; the seed job loads the graph on first start
	$(COMPOSE) up -d --build

down:          ## stop containers (keeps data)
	$(COMPOSE) down

seed:          ## re-run the seed job (FORCE_SEED=1 to reload even if data exists)
	$(COMPOSE) run --rm -e FORCE_SEED=$(FORCE_SEED) seed

logs:          ## follow backend logs
	$(COMPOSE) logs -f backend

reset:         ## stop everything and delete the database volumes
	$(COMPOSE) down -v

test: test-backend test-data test-frontend  ## everything except the live LLM tests

test-backend:  ## backend unit + mocked API tests (no LLM, no database)
	$(COMPOSE) run --rm --no-deps backend sh -c "pip install -q -r requirements-dev.txt && python -m unittest tests.test_guards tests.test_answers tests.test_api_mocked tests.test_importing -v"

test-data:     ## checks against the seeded graph (needs the stack running)
	$(COMPOSE) exec backend python -m unittest tests.test_data -v

test-live:     ## end-to-end questions through the real LLM (needs the stack and an API key)
	cd backend && python3 -m unittest tests.test_chat_queries -v

test-frontend: ## lint, type check, unit tests and production build of the frontend
	cd frontend && npm run lint && npx tsc --noEmit && npm test && npm run build
