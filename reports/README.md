# Reports (synced with Overleaf)

Each report folder mirrors its own Overleaf project through Overleaf's Git remote. Edits made in Overleaf and edits pushed to `main` both end up in both places.

| Folder | Overleaf project |
|---|---|
| `reports/midway/` | Midway executive summary (project id in repo variable `OVERLEAF_MIDWAY_PROJECT`) |
| `reports/final/` | add later, same way |

## How the sync works

- **Automatic:** `.github/workflows/overleaf-sync.yml` runs every hour, on any push to `main` that touches `reports/midway/**`, and on demand (Actions → overleaf-sync → Run workflow). It pulls Overleaf changes into `reports/midway/` with `git subtree pull`, then pushes repo changes back with `git subtree push`. The first run imports the Overleaf project into `reports/midway/`.
- **Manual:** `make overleaf-pull` and `make overleaf-push` (Git username `git`, password = your Overleaf Git token).
- **Needs:** repo secret `OVERLEAF_TOKEN` (Overleaf → Account Settings → Git integration → Generate token) and repo variable `OVERLEAF_MIDWAY_PROJECT`.

## Rules to avoid conflicts

- Overleaf has one branch (`master`). Pull before you push.
- Don't edit the same file in Overleaf and locally at the same time.
- People write prose in `main.tex` (usually in Overleaf). Scripts and agents write only `tables/*.tex` and `figures/*`, which `main.tex` includes with `\input{tables/...}`.
- Keep the course template and its margins unchanged.
- If the sync job fails with a merge conflict, resolve it locally with `make overleaf-pull`, then push.
