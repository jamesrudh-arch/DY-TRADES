# Python service and unbundled browser assets; npm dependencies are test-only.
PYTHON ?= python3
NODE ?= node

.PHONY: test check validate

test:
	$(PYTHON) -m unittest discover -s tests -v

check:
	$(PYTHON) -m compileall -q nexus_ai scripts tests
	$(NODE) --check static/dashboard.js
	$(NODE) --check static/sw.js
	$(PYTHON) -m json.tool static/manifest.webmanifest > /dev/null

validate: check test
