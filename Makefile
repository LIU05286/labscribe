PYTHON ?= python3
export PYTHONPATH := src

.PHONY: install test demo lint clean

install:
	$(PYTHON) -m pip install -e ".[dev]"

test:
	$(PYTHON) -m unittest discover -s tests -v

demo:
	$(PYTHON) -m labscribe demo --config configs/default.toml --out artifacts/demo

lint:
	$(PYTHON) -m compileall -q src edge host evaluation

clean:
	rm -rf artifacts/demo .pytest_cache .ruff_cache

