#!/usr/bin/env bash
# Convenience wrapper: ./scripts/setup_api.sh [--check]
set -euo pipefail
exec python3 "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/setup_api.py" "$@"
