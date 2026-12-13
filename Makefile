# Private SAS Pro test tiers (PLAN.md §4). SASPRO_SRC picks the checkout under test;
# default: the clean upstream-dev worktree next to this one.
PY ?= $(abspath ../../.venv/bin/python)
export QT_QPA_PLATFORM ?= offscreen
export PYTHONUNBUFFERED = 1
PYTEST = $(PY) -m pytest -W ignore -p no:randomly

.PHONY: fast stage heavy golden metrics sync hotzones

fast:            ## every refactor step, before every commit (< 60 s)
	$(PYTEST) -q -rsX -m "not stage and not heavy" --durations=5 tests

stage:           ## before a PR that ends a stage or touches dispatch, apply_edit, I/O, stacking; nightly CI
	$(PYTEST) -q -rsX -m "not heavy" --durations=10 tests

heavy:           ## models / GPU (none yet)
	$(PYTEST) -q -m heavy tests

golden:          ## re-record every golden; then log each change in tests/GOLDEN_LOG.md (R13)
	SASPRO_UPDATE_GOLDEN=1 $(PYTEST) -q -m "not heavy" tests --update-golden

metrics:
	scripts/metrics.sh

sync:
	scripts/sync.sh

hotzones:
	scripts/hotzones.sh
