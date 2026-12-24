# Convenience targets. Requires `esphome` (>= 2026.12) on PATH, or override:
#   make check ESPHOME=/path/to/esphome
ESPHOME ?= esphome
CONFIG ?= esphome/lpd8806-string.yaml

.PHONY: check compile upload run logs clean test table budget

check:
	$(ESPHOME) config $(CONFIG)

compile:
	$(ESPHOME) compile $(CONFIG)

upload:
	$(ESPHOME) upload $(CONFIG)

run:
	$(ESPHOME) run $(CONFIG)

logs:
	$(ESPHOME) logs $(CONFIG)

clean:
	rm -rf esphome/.esphome

test:
	python3 -m unittest discover -s tools -v

table:
	python3 tools/power_budget.py --table

budget:
	python3 tools/power_budget.py
