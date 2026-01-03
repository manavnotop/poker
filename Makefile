.PHONY: fix format lint

fix:
	uv run ruff check --select I --fix .
	uv run ruff format .

format:
	uv run ruff format .

lint:
	uv run ruff check .

test: 
	uv run test.py 1
	uv run test.py 2
	uv run test.py 3
	uv run test.py 4
	uv run test.py 5
	uv run test.py 6
	uv run test.py 7
	uv run test.py 8
	uv run test.py 9
	uv run test.py quick
