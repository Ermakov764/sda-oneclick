#!/usr/bin/env python3
"""Build the current 22-slide defense deck and speaker guide from archived data."""
from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / 'research' / 'defense-presentation-20261218' / 'build.py'
sys.path.insert(0, str(BUILD.parent))

if __name__ == '__main__':
    runpy.run_path(str(BUILD), run_name='__main__')
