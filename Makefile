# Overleaf sync for reports/midway. Needs your Overleaf Git token in OVERLEAF_TOKEN (or you are
# prompted for it). The GitHub Action runs the same script every hour. See reports/README.md.
OVERLEAF_PROJECT ?= 6afc8add2959938fe3b107be
export OVERLEAF_PROJECT

.PHONY: test lint check-configs calibrate index tables figures report-data overleaf-pull overleaf-push
test:
	python -m pytest -q
lint:
	ruff check src tests scripts modal_app.py t5_gates
check-configs:
	python scripts/check_configs.py
# Calibrate every `auto` mask parameter on the cached dev drafts (CPU) -> configs/budgets_dev.yaml.
calibrate:
	python scripts/calibrate_budgets.py
# Rebuild results/index.csv from results/<run>/ (one row per run).
index:
	python scripts/make_index.py
# Rebuild midway and final report tables. The sync copies committed tables to Overleaf.
tables:
	python scripts/make_tables.py
	python scripts/make_tables.py --report final
# Redraw the midway and final reports' shared figures from final runs.
figures:
	python scripts/make_figures.py
	python scripts/make_figures.py --out reports/final/figures --report final
report-data: index tables figures
# Bring Overleaf edits into reports/midway and commit (Overleaf is not changed).
overleaf-pull:
	bash scripts/overleaf_sync.sh pull
# Merge both sides, push repo edits to Overleaf, and commit the result. Then `git push`.
overleaf-push:
	bash scripts/overleaf_sync.sh sync
