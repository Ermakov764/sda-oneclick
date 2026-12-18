#!/usr/bin/env python3
"""Render additional scientific figures using saved artifacts, without inference."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code"))
from src.offline.report_figures import build

if __name__ == "__main__":
    print(build(ROOT))
