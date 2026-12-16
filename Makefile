test:
	uv run pytest tests/

formatting:
	uv run isort .
	uv run black .

check-formatting:
	uv run isort . --check-only
	uv run black . --check

check-code:
	uv run flake8 tests kgi_mcp

check-coverage:
	uv run pytest --cov=kgi_mcp tests/

check-coverage-report:
	uv run pytest --cov=kgi_mcp --cov-report term-missing --cov-report=html tests/

coverage-badge: check-coverage
	@pct=$$(uv run coverage report | awk '$$1 == "TOTAL" { print $$NF }' | tr -d '%'); \
	if   [ $$pct -ge 90 ]; then color=brightgreen; \
	elif [ $$pct -ge 80 ]; then color=green; \
	elif [ $$pct -ge 70 ]; then color=yellowgreen; \
	elif [ $$pct -ge 60 ]; then color=yellow; \
	elif [ $$pct -ge 50 ]; then color=orange; \
	else color=red; fi; \
	sed -i -E "s|(badge/coverage-)[0-9]+%25-[a-z]+|\1$$pct%25-$$color|" README.md; \
	echo "Coverage badge: $$pct% $$color"

audit: check-formatting check-code coverage-badge

.PHONY: test formatting check-formatting check-code check-coverage check-coverage-report coverage-badge audit
