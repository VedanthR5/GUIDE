# Overleaf sync for reports/midway (needs OVERLEAF_MIDWAY_PROJECT and your Overleaf Git token when prompted;
# username is "git"). The GitHub Action does the same automatically.
OVERLEAF_MIDWAY_PROJECT ?= 6afc8add2959938fe3b107be
OVERLEAF_URL = https://git.overleaf.com/$(OVERLEAF_MIDWAY_PROJECT)

.PHONY: test lint overleaf-pull overleaf-push
test:
	python -m pytest -q
lint:
	ruff check src tests scripts
overleaf-pull:
	git subtree pull --prefix=reports/midway $(OVERLEAF_URL) master -m "Sync midway report from Overleaf"
overleaf-push:
	git subtree push --prefix=reports/midway $(OVERLEAF_URL) master
