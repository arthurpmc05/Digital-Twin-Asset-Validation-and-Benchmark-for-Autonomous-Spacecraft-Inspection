PYTHON ?= python3

.PHONY: verify selfcheck verify-copy

verify:
	$(PYTHON) verify/verify.py

selfcheck:
	$(PYTHON) pipeline/statistics/selfcheck.py
	$(PYTHON) pipeline/adapter/check_layers.py

verify-copy:
	$(PYTHON) twin-studio/check_copy.py
