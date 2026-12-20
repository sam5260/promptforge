# PromptForge — Termux / Linux make targets.
# Override the interpreter if needed: make test PYTHON=python

PYTHON ?= python3

.DEFAULT_GOAL := help
.PHONY: help test score serve dist clean

help:
	@echo "PromptForge — make targets"
	@echo "  make test    run the full unittest suite (source of truth for the count)"
	@echo "  make score   score nextmsg.py against fixtures/ (private, never shipped)"
	@echo "  make serve   start the web app at http://127.0.0.1:8765/"
	@echo "  make dist    build dist/promptforge-<version>.zip (tests run from the stage)"
	@echo "  make clean   remove dist/, __pycache__/ and *.pyc"
	@echo "  make help    this list (default)"
	@echo "  PYTHON=python make test    pick a different interpreter"

test:
	$(PYTHON) -m unittest discover -s tests

score:
	@test -f fixtures/fx01.json || { \
		echo "fixtures/ is private and never ships with a release."; \
		echo "Point the scorer at your own fixture dir instead:"; \
		echo "  $(PYTHON) nextmsg.py --score <dir>"; \
		exit 2; \
	}
	$(PYTHON) nextmsg.py --score fixtures

serve:
	$(PYTHON) website.py

dist:
	bash scripts/package.sh

clean:
	rm -rf dist
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	find . -type f -name '*.pyc' -delete
