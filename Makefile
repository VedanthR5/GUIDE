# Overleaf sync for reports/midway. Needs your Overleaf Git token in OVERLEAF_TOKEN (or you are
# prompted for it). The GitHub Action runs the same script every hour. See reports/README.md.
OVERLEAF_PROJECT ?= 6afc8add2959938fe3b107be
export OVERLEAF_PROJECT

.PHONY: test lint check-configs calibrate index tables report-data overleaf-pull overleaf-push
test:
	python -m pytest -q
lint:
	ruff check src tests scripts modal_app.py
check-configs:
	python scripts/check_configs.py
# Calibrate every `auto` mask parameter on the cached dev drafts (CPU) -> configs/budgets_dev.yaml.
calibrate:
	python scripts/calibrate_budgets.py
# Rebuild results/index.csv from results/<run>/ (one row per run).
index:
	python scripts/make_index.py
# Rebuild reports/midway/tables/*.tex from final runs. Commit and push: the sync copies them to Overleaf.
tables:
	python scripts/make_tables.py
report-data: index tables
# Bring Overleaf edits into reports/midway and commit (Overleaf is not changed).
overleaf-pull:
	bash scripts/overleaf_sync.sh pull
# Merge both sides, push repo edits to Overleaf, and commit the result. Then `git push`.
overleaf-push:
	bash scripts/overleaf_sync.sh sync
