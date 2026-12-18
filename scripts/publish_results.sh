#!/usr/bin/env bash
# Publish compact reports as results/resultN in a Git repository.
#
# The source repository is cloned into .publish-results (shallow) so a run does
# not stage local code or ignored cache files. Credentials are handled by the
# user's normal Git credential helper or SSH agent; this script never asks for
# or prints a token.
#
#   ./scripts/publish_results.sh --source code/results
#   RESULT_GIT_URL=git@github.com:user/repo.git ./scripts/publish_results.sh
#
# Exit 1 only when publication was attempted and failed. Missing remote/auth
# is reported and treated as a non-fatal skip by scripts/run_experiment.sh.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE="${RESULT_SOURCE:-$ROOT/code/results}"
PUBLISH_ROOT="${PUBLISH_ROOT:-$ROOT/.publish-results}"
BRANCH="${RESULT_GIT_BRANCH:-main}"
REMOTE="${RESULT_GIT_URL:-}"
while [ $# -gt 0 ]; do
  case "$1" in
    --source) SOURCE="$2"; shift 2 ;;
    --branch) BRANCH="$2"; shift 2 ;;
    *) printf 'unknown argument: %s\n' "$1" >&2; exit 2 ;;
  esac
done
if [ "${SOURCE#/}" = "$SOURCE" ]; then SOURCE="$ROOT/$SOURCE"; fi

if [ -z "$REMOTE" ] && [ -d "$ROOT/.git" ]; then
  REMOTE="$(git -C "$ROOT" remote get-url origin 2>/dev/null || true)"
fi
if [ -z "$REMOTE" ]; then
  printf 'PUBLISH_SKIPPED: no RESULT_GIT_URL and no origin remote. Reports remain at %s\n' "$SOURCE"
  exit 0
fi
if [ ! -d "$SOURCE" ]; then
  printf 'PUBLISH_SKIPPED: results directory missing: %s\n' "$SOURCE"
  exit 0
fi

export GIT_TERMINAL_PROMPT="${GIT_TERMINAL_PROMPT:-0}"
if [ ! -d "$PUBLISH_ROOT/.git" ]; then
  rm -rf "$PUBLISH_ROOT"
  mkdir -p "$(dirname "$PUBLISH_ROOT")"
  printf 'Cloning results repository (shallow): %s\n' "$REMOTE"
  git clone --depth 1 "$REMOTE" "$PUBLISH_ROOT" || {
    printf 'PUBLISH_FAILED: git clone failed (check SSH key/credential helper or RESULT_GIT_URL)\n' >&2
    exit 1
  }
fi
git -C "$PUBLISH_ROOT" checkout "$BRANCH" >/dev/null 2>&1 || true
git -C "$PUBLISH_ROOT" pull --ff-only origin "$BRANCH" >/dev/null 2>&1 || true

PY="$ROOT/code/.venv/bin/python"
if [ ! -x "$PY" ]; then PY="${PYTHON_BIN:-python3}"; fi
mkdir -p "$PUBLISH_ROOT/results"
output="$("$PY" "$ROOT/scripts/publish_results.py" --source "$SOURCE" --dest-root "$PUBLISH_ROOT/results")" || {
  printf 'PUBLISH_FAILED: report packaging failed\n' >&2
  exit 1
}
printf '%s\n' "$output"
VERSION="$(printf '%s\n' "$output" | sed -n 's/^PUBLISHED_VERSION=//p' | tail -1)"
if [ -z "$VERSION" ]; then
  printf 'PUBLISH_FAILED: no version returned\n' >&2
  exit 1
fi

git -C "$PUBLISH_ROOT" config user.name "${RESULT_GIT_USER:-sda-result-bot}"
git -C "$PUBLISH_ROOT" config user.email "${RESULT_GIT_EMAIL:-sda-result-bot@users.noreply.github.com}"
git -C "$PUBLISH_ROOT" add -f "results/$VERSION"
if git -C "$PUBLISH_ROOT" diff --cached --quiet; then
  printf 'PUBLISHED_PATH=%s (no changes)\n' "$PUBLISH_ROOT/results/$VERSION"
  exit 0
fi
git -C "$PUBLISH_ROOT" commit -m "Add experiment report $VERSION" >/dev/null || {
  printf 'PUBLISH_FAILED: git commit failed\n' >&2
  exit 1
}
git -C "$PUBLISH_ROOT" push origin "HEAD:$BRANCH" || {
  printf 'PUBLISH_FAILED: git push failed (check repository write access)\n' >&2
  exit 1
}
printf 'PUBLISHED_PATH=%s\n' "$PUBLISH_ROOT/results/$VERSION"
