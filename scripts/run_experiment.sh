#!/usr/bin/env bash
# One-command tiny experiment: install, test, dataset, pilot, development,
# freeze, test, report, summary, artifact archive.
#
#   ./scripts/run_experiment.sh                 # tiny real run (auto model/device)
#   SEEDS="1 2" ./scripts/run_experiment.sh     # two iterations/seeds
#   DRY_RUN=1 ./scripts/run_experiment.sh       # pipeline/config check without models
#   JUDGE_BACKEND=api ... ./scripts/run_experiment.sh
#
# Exit status is 0 when all stages that can run completed; expected
# PILOT/BLOCKED/INVALID outcomes are recorded in SUMMARY.md and do not abort.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO="$ROOT/repo"
# Optional private env file written by scripts/setup_api.sh. It is outside the
# repository by default and should have mode 600.
SDA_ENV_FILE="${SDA_ENV_FILE:-$HOME/.sda_env}"
if [ -f "$SDA_ENV_FILE" ]; then
  set -a
  # shellcheck disable=SC1090
  . "$SDA_ENV_FILE" || { printf 'ERROR: cannot source %s\n' "$SDA_ENV_FILE" >&2; exit 1; }
  set +a
fi
export PYTHONHASHSEED=0
export PYTHONUNBUFFERED=1
export TOKENIZERS_PARALLELISM=false
export TRANSFORMERS_VERBOSITY=error
export HF_HUB_DISABLE_TELEMETRY=1
export HF_HOME="${HF_HOME:-$ROOT/.hf-cache}"
mkdir -p "$HF_HOME"

PYTHON_BIN="${PYTHON_BIN:-python3}"
VENV="${VENV:-$REPO/.venv}"
PY="$VENV/bin/python"
if [ ! -x "$PY" ]; then PY="$PYTHON_BIN"; fi
DRY_RUN="${DRY_RUN:-0}"
if [ -z "${SKIP_INSTALL:-}" ]; then
  if [ "$DRY_RUN" = "1" ]; then SKIP_INSTALL=1; else SKIP_INSTALL=0; fi
fi
AUTO_INSTALL_SYSTEM="${AUTO_INSTALL_SYSTEM:-1}"
PUSH_RESULTS="${PUSH_RESULTS:-1}"
RUN_TESTS="${RUN_TESTS:-1}"
SEEDS="${SEEDS:-1}"
RESULTS_ROOT="${RESULTS_ROOT:-results}"
RUN_PREFIX="${RUN_PREFIX:-tiny}"
BASE_CONFIG="${BASE_CONFIG:-configs/tiny.yaml}"
STAMP="$(date +%Y%m%d-%H%M%S)"
if [ "${RESULTS_ROOT#/}" = "$RESULTS_ROOT" ]; then LOG_ROOT="$REPO/$RESULTS_ROOT"; else LOG_ROOT="$RESULTS_ROOT"; fi
mkdir -p "$LOG_ROOT"

log() { printf '\n[%s] %s\n' "$(date +%H:%M:%S)" "$*" | tee -a "$LOG_ROOT/oneclick.log"; }

bootstrap_system() {
  if [ "$AUTO_INSTALL_SYSTEM" != "1" ]; then
    log "AUTO_INSTALL_SYSTEM=0: skipping OS package bootstrap"
    return 0
  fi
  if [ -x "$ROOT/scripts/bootstrap_system.sh" ]; then
    log "Checking Ubuntu system packages (python3-venv, git, build tools)"
    "$ROOT/scripts/bootstrap_system.sh" || {
      log "WARNING: system bootstrap failed; continuing only if Python packages are already present"
      return 1
    }
  fi
  return 0
}

install_deps() {
  if [ "$SKIP_INSTALL" = "1" ]; then log "SKIP_INSTALL=1: using $PY"; return 0; fi
  bootstrap_system || true
  if [ ! -x "$VENV/bin/python" ]; then
    log "Creating venv: $VENV"
    if ! "$PYTHON_BIN" -m venv "$VENV"; then
      log "venv failed; retrying after Ubuntu package bootstrap"
      bootstrap_system || { log "ERROR: venv failed and bootstrap unavailable"; return 1; }
      "$PYTHON_BIN" -m venv "$VENV" || { log "ERROR: venv failed"; return 1; }
    fi
    PY="$VENV/bin/python"
  fi
  log "Installing Python requirements"
  "$PY" -m pip install --upgrade pip >/dev/null 2>&1 || true
  "$PY" -m pip install -r "$ROOT/code/requirements-server.txt" || { log "ERROR: pip requirements failed"; return 1; }
  if ! "$PY" -c 'import torch' >/dev/null 2>&1; then
    log "Installing torch${TORCH_VERSION:+==$TORCH_VERSION}"
    if [ -n "${TORCH_INDEX_URL:-}" ]; then
      "$PY" -m pip install "torch${TORCH_VERSION:+==$TORCH_VERSION}" --index-url "$TORCH_INDEX_URL" || return 1
    elif command -v nvidia-smi >/dev/null 2>&1; then
      "$PY" -m pip install "torch${TORCH_VERSION:+==$TORCH_VERSION}" || {
        log "WARNING: GPU torch install failed; falling back to CPU wheel"
        "$PY" -m pip install "torch${TORCH_VERSION:+==$TORCH_VERSION}" --index-url https://download.pytorch.org/whl/cpu || return 1
      }
    else
      "$PY" -m pip install "torch${TORCH_VERSION:+==$TORCH_VERSION}" --index-url https://download.pytorch.org/whl/cpu || return 1
    fi
  fi
  if [ "$BASE_CONFIG" = "configs/cpu_7b.yaml" ]; then
    log "Installing experimental CPU 4-bit backend dependencies"
    "$PY" -m pip install -r "$ROOT/code/requirements-cpu-7b.txt" || return 1
  fi
  return 0
}

preflight() {
  log "Preflight"
  "$PY" - <<'PY' 2>&1 | tee -a "$LOG_ROOT/oneclick.log"
import os, shutil, sys
print('python', sys.version.split()[0], '| executable', sys.executable)
try:
    import torch
    print('torch', torch.__version__, '| cuda', torch.cuda.is_available())
    if torch.cuda.is_available():
        p = torch.cuda.get_device_properties(0)
        print('gpu', p.name, f'{p.total_memory/1e9:.1f} GB')
except Exception as e:
    print('torch unavailable:', e)
for p in ('.', os.environ.get('HF_HOME', '.')):
    try:
        free = shutil.disk_usage(p).free / 1e9
        print('disk', os.path.abspath(p), f'{free:.1f} GB free')
    except Exception as e:
        print('disk check failed', p, e)
PY
  if ! "$PY" -c 'import transformers' >/dev/null 2>&1; then
    log "WARNING: transformers is missing (DRY_RUN should still work for dataset only)"
  fi
}

run_stage() {
  local stage="$1"; shift
  local logfile="$LOG_ROOT/$RUN_ID/run.log"
  mkdir -p "$(dirname "$logfile")"
  log "STAGE $stage (run $RUN_ID)"
  local rc
  ( cd "$REPO" && set -o pipefail && "$PY" -m src.runner --config "$CFG" --stage "$stage" --run-id "$RUN_ID" "$@" 2>&1 | tee -a "$logfile" )
  rc=$?
  return $rc
}

main() {
  install_deps || return 1
  preflight || return 1

  if [ "$RUN_TESTS" = "1" ]; then
    log "Running unit/integration tests"
    if "$PY" -m pytest --version >/dev/null 2>&1; then
      ( cd "$REPO" && "$PY" -m pytest -q tests 2>&1 | tee -a "$LOG_ROOT/oneclick.log" ) || { log "ERROR: pytest failed"; return 1; }
    else
      log "WARNING: pytest unavailable; tests skipped"
    fi
  fi

  local results_abs="$LOG_ROOT"
  local overall=0
  local rc
  local seed run_id cfg seed_list
  local resume_arg=""
  if [ "${RESUME:-0}" = "1" ]; then resume_arg="--resume"; fi
  if [ "$DRY_RUN" = "1" ]; then seed_list="1"; else seed_list="$SEEDS"; fi
  for seed in $seed_list; do
    export SEED="$seed"
    if [ -n "${RUN_ID:-}" ] && [ "$seed_list" = "1" ]; then
      run_id="$RUN_ID"
    else
      run_id="${RUN_PREFIX}-s${seed}-${STAMP}"
    fi
    export RUN_ID="$run_id"
    cfg="$results_abs/$run_id/resolved.yaml"
    mkdir -p "$results_abs/$run_id"
    log "Preparing config for seed=$seed run=$run_id"
    ( cd "$REPO" && OUTPUT_DIR="$RESULTS_ROOT" "$PY" "$ROOT/scripts/prepare.py" \
        --base "$BASE_CONFIG" --out "$cfg" --run-id "$run_id" ) 2>&1 | tee -a "$LOG_ROOT/oneclick.log" \
      || { log "ERROR: prepare failed"; return 1; }
    if [ ! -f "$cfg" ]; then log "ERROR: resolved config missing: $cfg"; return 1; fi
    CFG="$cfg"

    if [ "$DRY_RUN" != "1" ]; then
      log "Pre-downloading weights (retries enabled)"
      ( cd "$REPO" && "$PY" "$ROOT/scripts/download_model.py" --config "$cfg" ) 2>&1 | tee -a "$LOG_ROOT/oneclick.log" \
        || { log "ERROR: model download failed; retry later or pre-download weights"; overall=1; continue; }
    fi

    run_stage dataset --resume; rc=$?
    if [ $rc -ne 0 ]; then log "ERROR: dataset stage rc=$rc"; overall=1; continue; fi

    if [ "$DRY_RUN" = "1" ]; then
      log "DRY_RUN=1: dataset/config validated; skipping model stages"
      continue
    fi

    run_stage pilot; rc=$?
    if [ $rc -eq 3 ]; then
      log "WARNING: pilot gate not passed (rc=3); ALLOW_GATE_FAIL=${ALLOW_GATE_FAIL:-0}"
      [ "${ALLOW_GATE_FAIL:-0}" = "1" ] || { overall=1; continue; }
    elif [ $rc -ne 0 ]; then
      log "ERROR: pilot stage rc=$rc"; overall=1; continue
    fi

    run_stage development --allow-full $resume_arg; rc=$?
    if [ $rc -eq 3 ]; then
      log "WARNING: development returned 3 (missing probe/annotation); freeze may still be possible"
    elif [ $rc -ne 0 ]; then
      log "ERROR: development stage rc=$rc"; overall=1; continue
    fi

    run_stage freeze; rc=$?
    if [ $rc -ne 0 ]; then
      log "ERROR: freeze rc=$rc; test will be skipped for this run"
      overall=1
      continue
    fi

    run_stage test --allow-full $resume_arg; rc=$?
    if [ $rc -ne 0 ] && [ $rc -ne 3 ]; then
      log "ERROR: test stage rc=$rc"; overall=1
    fi

    run_stage report; rc=$?
    [ $rc -eq 0 ] || { log "ERROR: report stage rc=$rc"; overall=1; }
  done

  log "Building summary"
  local summary_title="${RUN_TITLE:-SDA ${BASE_CONFIG##*/} experiment ${STAMP}}"
  ( cd "$REPO" && "$PY" "$ROOT/scripts/summarize.py" --results "$results_abs" \
      --out "$results_abs/SUMMARY.md" --title "$summary_title" ) \
    2>&1 | tee -a "$LOG_ROOT/oneclick.log" || { log "ERROR: summary failed"; overall=1; }

  local archive=""
  if [ "${PACK:-1}" = "1" ]; then
    mkdir -p "$ROOT/artifacts"
    archive="$ROOT/artifacts/experiment-${STAMP}.tar.gz"
    log "Packing artifacts: $archive"
    tar -czf "$archive" -C "$results_abs" --exclude='*.tar.gz' . || { log "ERROR: tar failed"; overall=1; }
  fi

  local published=""
  if [ "$PUSH_RESULTS" = "1" ] && [ "$DRY_RUN" != "1" ] && [ -f "$results_abs/SUMMARY.md" ]; then
    log "Publishing a compact report to GitHub (PUSH_RESULTS=0 disables)"
    : > "$LOG_ROOT/publish.log"
    if RESULT_SOURCE="$results_abs" GIT_TERMINAL_PROMPT="${GIT_TERMINAL_PROMPT:-0}" \
        "$ROOT/scripts/publish_results.sh" --source "$results_abs" 2>&1 | tee -a "$LOG_ROOT/publish.log"; then
      published="$(sed -n 's/^PUBLISHED_PATH=//p' "$LOG_ROOT/publish.log" | tail -1)"
      if [ -n "$published" ]; then log "Published report: $published"; fi
    else
      log "WARNING: report publication failed or Git credentials are unavailable; local reports are intact"
    fi
  fi

  log "DONE. Summary: $results_abs/SUMMARY.md"
  if [ -n "$archive" ]; then log "Artifacts: $archive"; else log "Artifacts: not packed (PACK=0)"; fi
  printf '\n============================================================\n'
  if [ "$overall" -eq 0 ]; then
    printf 'Эксперименты прошли, отчеты лежат:\n'
  else
    printf 'Эксперименты завершились с ошибками/предупреждениями, отчеты лежат:\n'
  fi
  printf '  сводка:   %s\n' "$results_abs/SUMMARY.md"
  printf '  запуски:  %s\n' "$results_abs"
  local report_hint
  for report_hint in "$results_abs"/*/report; do
    [ -d "$report_hint" ] && printf '  отчёт:    %s\n' "$report_hint" && break
  done
  if [ -n "$archive" ]; then printf '  архив:    %s\n' "$archive"; fi
  if [ -n "$published" ]; then printf '  GitHub:   %s\n' "$published"; fi
  printf '============================================================\n'
  return $overall
}

main "$@"
exit $?

