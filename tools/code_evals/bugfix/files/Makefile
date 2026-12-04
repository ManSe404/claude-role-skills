.PHONY: lint typecheck test

lint:
	python -m ruff check --no-cache src tests

typecheck:
	python -m mypy --strict --cache-dir=/dev/null src

test:
	PYTHONPATH=src python -m unittest discover -s tests
