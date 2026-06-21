# cylytics — unified dev tasks across backend (Python/uv) and frontend (npm).
# Usage: `make lint`, `make format`, `make test`, `make check`.

BACKEND := backend
FRONTEND := frontend

.PHONY: help install lint lint-backend lint-frontend format format-backend \
        format-frontend test test-backend test-frontend coverage \
        coverage-backend coverage-frontend check

help:
	@echo "make install    - install backend (uv) and frontend (npm) deps"
	@echo "make lint        - lint backend (ruff) and frontend (eslint + prettier check)"
	@echo "make format      - auto-format backend (ruff) and frontend (prettier)"
	@echo "make test        - run backend (pytest) and frontend (vitest) tests"
	@echo "make coverage    - run both test suites with coverage (enforces thresholds)"
	@echo "make check       - lint + typecheck + test (what CI should run)"

install:
	cd $(BACKEND) && uv sync
	cd $(FRONTEND) && npm install

lint: lint-backend lint-frontend

lint-backend:
	cd $(BACKEND) && uv run ruff check . && uv run ruff format --check .

lint-frontend:
	cd $(FRONTEND) && npm run lint && npm run format:check

format: format-backend format-frontend

format-backend:
	cd $(BACKEND) && uv run ruff check --fix . && uv run ruff format .

format-frontend:
	cd $(FRONTEND) && npm run format

test: test-backend test-frontend

test-backend:
	cd $(BACKEND) && uv run pytest -q

test-frontend:
	cd $(FRONTEND) && npm test

coverage: coverage-backend coverage-frontend

coverage-backend:
	cd $(BACKEND) && uv run pytest --cov --cov-report=term-missing

coverage-frontend:
	cd $(FRONTEND) && npm run test:coverage

check: lint
	cd $(FRONTEND) && npm run typecheck
	$(MAKE) test
