#!/usr/bin/env bash
# Two-way sync between a report folder (default reports/midway) and its Overleaf project.
#
# Usage: scripts/overleaf_sync.sh [sync|pull]
#   sync (default)  merge Overleaf and repo edits, push the result to Overleaf, write it into the folder
#   pull            same merge, but leave Overleaf untouched (only the repo folder changes)
#
# Env:
#   OVERLEAF_TOKEN    Overleaf Git token (prompted if empty and interactive). Never printed.
#   OVERLEAF_PROJECT  Overleaf project id (the part after git.overleaf.com/)
#   PREFIX            repo folder to mirror (default reports/midway)
#   OVERLEAF_URL      override the remote URL (used by local tests)
#   OVERLEAF_FIRST_SYNC=merge   merge an existing folder with an existing project on first sync
#
# How it works: reports/.overleaf/<name>.base stores the Overleaf commit the folder was last
# synced with. The script clones Overleaf, commits the folder's committed contents (git HEAD)
# on top of that base, and merges Overleaf's branch into it. Git's 3-way merge then keeps edits
# from both sides and stops on real conflicts. It never relies on repo history, so squash
# merges and shallow checkouts are fine. The first run, with no folder yet, just imports.
# The script commits in the repo but does not push to GitHub.
set -euo pipefail

MODE="${1:-sync}"
case "$MODE" in sync|pull) ;; *) echo "usage: $0 [sync|pull]" >&2; exit 2 ;; esac

fail() {
  if [ -n "${GITHUB_ACTIONS:-}" ]; then echo "::error::$*"; else echo "error: $*" >&2; fi
  exit 1
}

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"
PREFIX="${PREFIX:-reports/midway}"
PREFIX="${PREFIX%/}"
NAME="$(basename "$PREFIX")"
BASE_FILE="reports/.overleaf/$NAME.base"
PROJECT="${OVERLEAF_PROJECT:-}"
if [ -z "${OVERLEAF_URL:-}" ]; then
  [ -n "$PROJECT" ] || fail "OVERLEAF_PROJECT is empty. Set the repo variable OVERLEAF_MIDWAY_PROJECT (Settings > Secrets and variables > Actions > Variables)."
  OVERLEAF_URL="https://git@git.overleaf.com/$PROJECT"
fi

# Strip spaces and newlines that sneak in when a token is pasted.
TOKEN="$(printf '%s' "${OVERLEAF_TOKEN:-}" | tr -d '[:space:]')"
if [ -z "$TOKEN" ] && [ -t 0 ]; then
  read -rsp "Overleaf Git token: " TOKEN; echo
  TOKEN="$(printf '%s' "$TOKEN" | tr -d '[:space:]')"
fi
[ -n "$TOKEN" ] || fail "No Overleaf token. Add the repo secret OVERLEAF_TOKEN (Overleaf > Account Settings > Git integration > Generate token), or export OVERLEAF_TOKEN locally."

# Refuse to overwrite uncommitted work in the folder.
if [ -n "$(git status --porcelain -- "$PREFIX" "$BASE_FILE")" ]; then
  fail "$PREFIX has uncommitted changes. Commit or stash them, then rerun."
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# Hand the token to git through GIT_ASKPASS, so it never appears in a URL, argv, or the log.
cat > "$TMP/askpass" <<'EOF'
#!/bin/sh
case "$1" in
  Username*) echo git ;;
  *) printf '%s\n' "$OVERLEAF_SYNC_TOKEN" ;;
esac
EOF
chmod +x "$TMP/askpass"
export OVERLEAF_SYNC_TOKEN="$TOKEN" GIT_ASKPASS="$TMP/askpass" GIT_TERMINAL_PROMPT=0
OL="$TMP/overleaf"
olgit() { git -C "$OL" -c credential.helper= "$@"; }

# Replace everything in $2 except .git with the contents of directory $1.
mirror() {
  mkdir -p "$2"
  find "$2" -mindepth 1 -maxdepth 1 ! -name .git -exec rm -rf {} +
  (cd "$1" && tar -cf - --exclude=./.git .) | (cd "$2" && tar -xf -)
}

echo "Cloning Overleaf project..."
if ! git -c credential.helper= clone -q "$OVERLEAF_URL" "$OL" 2> "$TMP/clone.err"; then
  sed 's/^/  /' "$TMP/clone.err" >&2
  if grep -qiE 'authentication failed|invalid username or password|401' "$TMP/clone.err"; then
    fail "Overleaf rejected the token (authentication failed). Generate a new token in Overleaf > Account Settings > Git integration, from an account that can open the project, and save it as the OVERLEAF_TOKEN secret with no spaces or newlines."
  elif grep -qiE '403|forbidden|repository not found|404|does not exist|no access' "$TMP/clone.err"; then
    fail "The token works but cannot open project $PROJECT. Check the project id, and that the token's Overleaf account is the owner or a collaborator with edit access."
  else
    fail "Could not clone the Overleaf project (see the git output above)."
  fi
fi
# Overleaf's branch is normally master. Use whatever branch the remote's HEAD points to.
if ! git -C "$OL" rev-parse -q --verify HEAD >/dev/null; then
  # HEAD points at a missing branch. If the remote has exactly one branch, use it.
  ONLY="$(git -C "$OL" for-each-ref --format='%(refname:lstrip=3)' refs/remotes/origin | grep -vx HEAD || true)"
  if [ -n "$ONLY" ] && [ "$(printf '%s\n' "$ONLY" | wc -l)" -eq 1 ]; then
    git -C "$OL" checkout -q -B "$ONLY" "origin/$ONLY"
  fi
fi
if ! BRANCH="$(git -C "$OL" symbolic-ref --short -q HEAD)" || ! git -C "$OL" rev-parse -q --verify HEAD >/dev/null; then
  REFS="$(git -C "$OL" -c credential.helper= ls-remote origin 2>/dev/null | awk '{print $2}' | paste -sd ' ' -)"
  fail "The Overleaf project has no commits on its default branch (remote refs: ${REFS:-none}). Open the project in Overleaf, make sure it has files, then rerun."
fi
echo "Overleaf branch: $BRANCH"
olgit config user.name "${GIT_AUTHOR_NAME:-overleaf-sync[bot]}"
olgit config user.email "${GIT_AUTHOR_EMAIL:-overleaf-sync@users.noreply.github.com}"
O="$(olgit rev-parse HEAD)"
REPO_SHA="$(git rev-parse --short HEAD)"

if [ -z "$(git ls-files -- "$PREFIX")" ]; then
  echo "First run: importing Overleaf project into $PREFIX"
  [ ! -e "$PREFIX" ] || [ -z "$(ls -A "$PREFIX")" ] || fail "$PREFIX has untracked files. Remove them before the first import."
  mirror "$OL" "$PREFIX"
  mkdir -p "$(dirname "$BASE_FILE")"
  echo "$O" > "$BASE_FILE"
  git add -A -f -- "$PREFIX" "$BASE_FILE"
  git commit -q -m "Import $NAME report from Overleaf (overleaf@${O:0:7})" -- "$PREFIX" "$BASE_FILE"
  echo "Imported $(git ls-files -- "$PREFIX" | wc -l | tr -d ' ') files."
  exit 0
fi

MERGE_FLAGS=(--no-edit)
if [ -f "$BASE_FILE" ]; then
  B="$(tr -d '[:space:]' < "$BASE_FILE")"
  olgit cat-file -e "$B^{commit}" 2>/dev/null \
    || fail "Base commit $B (from $BASE_FILE) is not in the Overleaf history. Was the Overleaf project reset? Delete $PREFIX and $BASE_FILE in a commit and rerun to re-import."
elif [ "${OVERLEAF_FIRST_SYNC:-}" = merge ]; then
  echo "First run: merging independent copies of $NAME"
  B="$(olgit commit-tree "$(olgit mktree </dev/null)" -m 'Empty base for initial report sync')"
  MERGE_FLAGS+=(--allow-unrelated-histories)
else
  fail "$PREFIX exists but $BASE_FILE is missing, so there is no common base to merge from. Restore that file, or delete $PREFIX in a commit and rerun to re-import."
fi

# Put the repo's committed folder on top of the base, then merge Overleaf's branch into it.
olgit checkout -q -b sync-from-github "$B"
mkdir -p "$TMP/repo"
git archive HEAD:"$PREFIX" | tar -xf - -C "$TMP/repo"
mirror "$TMP/repo" "$OL"
olgit add -A
REPO_CHANGED=0
if ! olgit diff --cached --quiet; then
  olgit commit -q -m "Edits from GitHub (${REPO_SHA})"
  REPO_CHANGED=1
fi
if ! olgit merge -q "${MERGE_FLAGS[@]}" -m "Merge Overleaf edits" "$BRANCH" > "$TMP/merge.out" 2>&1; then
  CONFLICTS="$(olgit diff --name-only --diff-filter=U | paste -sd ' ' -)"
  cat "$TMP/merge.out" >&2
  if [ "$MODE" = pull ]; then
    # Leave the conflict markers in the folder and move the base to Overleaf's branch head, so that
    # once the markers are fixed and committed, 'make overleaf-push' sends the fix without conflict.
    mkdir -p "$(dirname "$BASE_FILE")"
    mirror "$OL" "$PREFIX"
    echo "$O" > "$BASE_FILE"
    echo "Conflict in: $CONFLICTS" >&2
    echo "Resolve the conflicts in $PREFIX, commit $PREFIX and $BASE_FILE, then rerun the script in sync mode." >&2
    exit 1
  fi
  fail "Merge conflict between Overleaf and $PREFIX in: ${CONFLICTS:-unknown files}. Nothing was pushed or committed. See reports/README.md to resolve it locally."
fi
M="$(olgit rev-parse HEAD)"

# Prepare the state directory before the remote can advance.
mkdir -p "$(dirname "$BASE_FILE")"
NEW_BASE="$O"
if [ "$MODE" = sync ] && [ "$M" != "$O" ]; then
  echo "Pushing repo edits to Overleaf..."
  if ! olgit push -q origin "HEAD:$BRANCH" 2> "$TMP/push.err"; then
    sed 's/^/  /' "$TMP/push.err" >&2
    fail "Overleaf refused the push (someone may have edited Overleaf during the sync). Nothing changed in the repo. Rerun the sync."
  fi
  NEW_BASE="$M"
fi

mirror "$OL" "$PREFIX"
echo "$NEW_BASE" > "$BASE_FILE"
git add -A -f -- "$PREFIX" "$BASE_FILE"
if git diff --cached --quiet -- "$PREFIX" "$BASE_FILE"; then
  echo "Already in sync (overleaf@${O:0:7})."
else
  MSG="Sync $NAME report with Overleaf (overleaf@${NEW_BASE:0:7})"
  [ "$REPO_CHANGED" = 1 ] && [ "$MODE" = sync ] && MSG="$MSG, pushed GitHub edits"
  git commit -q -m "$MSG" -- "$PREFIX" "$BASE_FILE"
  echo "$MSG"
fi
