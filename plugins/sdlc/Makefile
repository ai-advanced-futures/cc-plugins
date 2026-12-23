# Live tests of the sdlc plugin (ADR-0001). Local, on demand. Not run by CI.
# Sets SDLC_ITEST=1, the money gate that tests/integration/conftest.py requires.
SHELL := /bin/bash

TIER ?=

# A tier is the first part of a test name: readonly (check and recommend), setup (the areas base,
# review, shipping and gate with given answers, a run with no answer, and a run that continues a stopped step).
PYTEST := SDLC_ITEST=1 uv run --quiet --with pytest python -m pytest tests/integration -m integration -rs

.PHONY: itest
itest:
	@test -n "$(TIER)" || { echo "TIER is required: make itest TIER=readonly|setup|all"; exit 2; }
ifeq ($(TIER),all)
	$(PYTEST)
else ifneq ($(filter $(TIER),readonly setup),)
	$(PYTEST) -k "test_$(TIER)_"
else
	@echo "unknown TIER '$(TIER)': use readonly|setup|all"; exit 2
endif
