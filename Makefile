# Convenience targets. Requires `esphome` (>= 2026.12) on PATH, or override:
#   make check ESPHOME=/path/to/esphome
# Pick the board with BOARD=s2mini (default) or BOARD=d1mini.
ESPHOME ?= esphome
BOARD ?= s2mini
CONFIG := esphome/lpd8806-string-$(BOARD).yaml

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
