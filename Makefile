PY := .venv/bin/python
PIP := .venv/bin/pip
MOCK ?= 0
ifeq ($(MOCK),1)
  MOCKFLAG := --mock
else
  MOCKFLAG :=
endif

.PHONY: env test run-a run-b judge analyze panel clean

env:
	python3 -m venv .venv
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements.txt -r requirements-dev.txt

test:
	$(PY) -m pytest tests/ -q

run-a:
	$(PY) -m src.runner --condition A $(MOCKFLAG)

run-b:
	$(PY) -m src.runner --condition B $(MOCKFLAG)

judge:
	$(PY) -m src.score
	$(PY) -m src.judge $(MOCKFLAG)

analyze:
	$(PY) -m src.analyze

panel:
	$(PY) -m src.aggregate_panel

clean:
	rm -f results/raw_*.jsonl results/scored_*.jsonl results/judged.jsonl
	rm -f results/summary.json results/report.md results/panel_sheet.csv
	rm -f results/blinding.json results/blinding.jsonl results/panel_section.md
