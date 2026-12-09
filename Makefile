PY ?= python3

.PHONY: verify analyze test clean

verify: test analyze ## everything a reader should be able to run

test: ## regression tests on the published numbers + pipeline round-trip
	$(PY) -m unittest discover -s tests -v

analyze: ## recompute both runs from raw
	@$(PY) src/analyze.py --all datasets/ > /dev/null && echo "analyze: ok — both runs recomputed"

clean:
	find . -name __pycache__ -type d -exec rm -rf {} +
