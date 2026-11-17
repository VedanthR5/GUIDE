# Reports (synced with Overleaf)

Each report folder mirrors its own Overleaf project through Overleaf's Git remote. Edits made in Overleaf and edits pushed to `main` both end up in both places.

| Folder | Overleaf project |
|---|---|
| `reports/midway/` | Midway executive summary (project id in repo variable `OVERLEAF_MIDWAY_PROJECT`) |
| `reports/final/` | add later, same way |

## How the sync works

- **Automatic:** `.github/workflows/overleaf-sync.yml` runs `scripts/overleaf_sync.sh` every hour, on any push to `main` that touches `reports/midway/**`, and on demand (Actions → overleaf-sync → Run workflow). Each run brings Overleaf edits into `reports/midway/` and sends repo edits to Overleaf in one step. Changes from the two sides are combined with a normal Git merge, so edits to different files, or different parts of the same file, both survive.
- **State:** `reports/.overleaf/midway.base` records the Overleaf commit the folder last matched. The merge uses it as the common starting point. Don't edit it by hand.
- **First run:** if `reports/midway/` doesn't exist, the job imports the Overleaf project into it.
- **Branch:** the job uses whatever branch the Overleaf remote has (currently `main`).
- **Needs:** repo secret `OVERLEAF_TOKEN` (Overleaf → Account Settings → Git integration → Generate token, from an account that can edit the project) and repo variable `OVERLEAF_MIDWAY_PROJECT`.

## Running it locally

Set your own Overleaf Git token first (`export OVERLEAF_TOKEN=...`), or the script asks for it. It is never written to disk or printed.

- `make overleaf-pull`: merges Overleaf edits into `reports/midway/` and commits. Overleaf is not changed.
- `make overleaf-push`: does the same merge, pushes the result to Overleaf, and commits. Run `git push` afterwards.

Both only use committed content and refuse to run if `reports/midway/` has uncommitted changes. The folder is rewritten to the synced state, so stray LaTeX build files in it are removed.

## Rules to avoid conflicts

- Don't edit the same lines in Overleaf and in the repo between two syncs.
- People write prose in `main.tex` (usually in Overleaf). Scripts and agents write only `tables/*.tex` and `figures/*`, which `main.tex` includes with `\input{tables/...}`.
- Keep the course template and its margins unchanged.

## If the sync job fails

The job's error message says which case it is.

- **Authentication failed:** the token is wrong or revoked. Generate a new one in Overleaf and replace the `OVERLEAF_TOKEN` secret.
- **Cannot open project:** the token's Overleaf account isn't a collaborator on the project, or the project id is wrong.
- **Merge conflict:** the same lines changed on both sides. Nothing was pushed. Locally, run `make overleaf-pull`. It writes the conflict markers (`<<<<<<<`, `=======`, `>>>>>>>`) into the file. Fix them, commit `reports/`, run `make overleaf-push`, then `git push`.
- **Base commit not in Overleaf history:** the Overleaf project was reset or replaced. Delete `reports/midway/` and `reports/.overleaf/midway.base` in one commit, push, and rerun the job to re-import.
