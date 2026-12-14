#!/usr/bin/env bash
# scripts/test_yerel.sh — manuel test koşumu için giriş noktası.
#
# Kullanım:
#   bash scripts/test_yerel.sh                  # tests/ tamamı (paralel)
#   bash scripts/test_yerel.sh tests/test_core.py
#   bash scripts/test_yerel.sh -k anahtar       # ek pytest argümanları aynen geçer
#
# .venv yoksa kurar; pytest/PyMuPDF .venv içinde değilse
# requirements-dev.txt'i .venv'e kurar (ci_yerel.sh ile aynı kural:
# testler HOME'u geçici klasöre çevirir, kullanıcı sitesi (~/.local)
# çocuk süreçlerde görünmez). Sistem pythonu ile koşmayın: araçlar
# orada bulunamaz, testler bozuk görünür.
set -euo pipefail
cd "$(dirname "$0")/.."

# AppImage tazelik denetimi: ucuz ve erken adım. Paket bayatsa pahalı
# venv kurulumu ve testlere başlamadan kırmızı dön; paket yoksa atla.
python3 scripts/appimage_duman.py --freshness-only --skip-if-missing

# Pip önbelleği proje içinde (.pip-cache/, gitignore'da).
# CI ile aynı kural: önbellek yoksa yaratılır, doluysa kullanılır.
export PIP_CACHE_DIR="${PIP_CACHE_DIR:-$PWD/.pip-cache}"
mkdir -p "$PIP_CACHE_DIR"

if [ ! -x ".venv/bin/python" ]; then
  python3 -m venv --system-site-packages .venv
fi
PDFCHAT_PYTHON="$(pwd)/.venv/bin/python"

if ! "$PDFCHAT_PYTHON" -c "import _pytest, pymupdf, pathlib, sys; _p = pathlib.Path(sys.prefix).resolve(); raise SystemExit(0 if pathlib.Path(_pytest.__file__).resolve().is_relative_to(_p) and pathlib.Path(pymupdf.__file__).resolve().is_relative_to(_p) else 1)" >/dev/null 2>&1; then
  echo "Test araçları .venv içinde değil — requirements-dev.txt kuruluyor..." >&2
  "$PDFCHAT_PYTHON" -m pip install -q --ignore-installed -r requirements-dev.txt
fi

if ! "$PDFCHAT_PYTHON" -m pytest --version >/dev/null 2>&1; then
  echo "HATA: pytest hâlâ yok. Şunu koşun:" >&2
  echo "  $PDFCHAT_PYTHON -m pip install --ignore-installed -r requirements-dev.txt" >&2
  exit 1
fi

# Argümansız: tests/ tamamı. Paralel (xdist) varsayılanı yalnız
# kullanıcı -n/--dist vermediyse eklenir; kullanıcının seçimi ezilmez.
if [ "$#" -eq 0 ]; then
  set -- tests/
fi
_PARALEL=()
_kullanici_paralel=0
for _a in "$@"; do
  case "$_a" in
    -n|--dist|--dist=*) _kullanici_paralel=1 ;;
  esac
done
if [ "$_kullanici_paralel" -eq 0 ] && "$PDFCHAT_PYTHON" -c "import xdist" >/dev/null 2>&1; then
  _PARALEL=(-n auto --dist worksteal)
fi

exec "$PDFCHAT_PYTHON" -m pytest "$@" "${_PARALEL[@]}" -q -p no:cacheprovider
