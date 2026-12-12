test:
	uv run pytest tests/

formatting:
	uv run black .

check-formatting:
	uv run black . --check

check-code:
	uv run flake8 tests kgi_mcp

check-coverage:
	uv run pytest --cov=kgi_mcp tests/

check-coverage-report:
	uv run pytest --cov=kgi_mcp --cov-report term-missing --cov-report=html tests/

audit: check-formatting check-code check-coverage

.PHONY: test formatting check-formatting check-code check-coverage check-coverage-report audit
