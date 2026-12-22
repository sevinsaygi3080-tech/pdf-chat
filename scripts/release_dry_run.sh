#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

ETIKET="${1:-v$(grep -m1 'APP_VERSION' src/pdf_chat_app_v44.py | sed -E 's/.*"([^"]+)".*/\1/')}"
echo "dry-run release: etiket=$ETIKET"

python3 scripts/surum_etiketi_dogrula.py "$ETIKET"
python3 scripts/paket_dogrula.py
python3 scripts/artefakt_tazelik.py --strict
python3 scripts/gizli_anahtar_tara.py
.venv/bin/python -m ruff check scripts/gizli_anahtar_tara.py tests/test_gizli_anahtar_tara.py
.venv/bin/python -m pytest tests/test_gizli_anahtar_tara.py -p no:cacheprovider -q

echo "DRY-RUN RELEASE: YEŞİL"
