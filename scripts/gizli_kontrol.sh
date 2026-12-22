#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/gizli_anahtar_tara.py
.venv/bin/python -m ruff check scripts/gizli_anahtar_tara.py tests/test_gizli_anahtar_tara.py
.venv/bin/python -m pytest tests/test_gizli_anahtar_tara.py -p no:cacheprovider -q
