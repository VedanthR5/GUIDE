# Overleaf sync for reports/midway. Needs your Overleaf Git token in OVERLEAF_TOKEN (or you are
# prompted for it). The GitHub Action runs the same script every hour. See reports/README.md.
OVERLEAF_PROJECT ?= 6afc8add2959938fe3b107be
export OVERLEAF_PROJECT

.PHONY: test lint check-configs overleaf-pull overleaf-push
test:
	python -m pytest -q
lint:
	ruff check src tests scripts modal_app.py
check-configs:
	python scripts/check_configs.py
# Bring Overleaf edits into reports/midway and commit (Overleaf is not changed).
overleaf-pull:
	bash scripts/overleaf_sync.sh pull
# Merge both sides, push repo edits to Overleaf, and commit the result. Then `git push`.
overleaf-push:
	bash scripts/overleaf_sync.sh sync
