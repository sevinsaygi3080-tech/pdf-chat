#!/usr/bin/env bash
# Windows EXE (Dockerfile.exe) için konak-tarafı site-packages hazırlığı.
# Dockerfile.exe build/py-site klasörünü kopyalar; bu betik klasörü üretir.
# Yöntem (aday-191): pip wine altında ölü; tekerler konakta çözülür.
# Gereksinim: python3 + pip, uv (python3 -m pip install uv), ağ erişimi.
# Kullanım: bash scripts/exe_site_hazirla.sh
set -euo pipefail
KOK="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$KOK"
CACHE_ROOT="${PDFCHAT_CACHE_DIR:-${XDG_CACHE_HOME:-${HOME:-$PWD}/.cache}/pdfchat}"
export UV_CACHE_DIR="${UV_CACHE_DIR:-$CACHE_ROOT/uv}"
export PIP_CACHE_DIR="${PIP_CACHE_DIR:-$CACHE_ROOT/pip}"
mkdir -p "$UV_CACHE_DIR" "$PIP_CACHE_DIR"
if ! command -v uv >/dev/null 2>&1; then
  echo 'HATA: uv bulunamadı. Kurulum: python3 -m pip install uv' >&2
  exit 1
fi
if ! python3 -m pip --version >/dev/null 2>&1; then
  echo 'HATA: python3 pip bulunamadı.' >&2
  exit 1
fi
rm -rf build/py-site build/py-wheels
mkdir -p build/py-wheels build/py-site
echo '══ Saf-Python paketlerin Windows tekerleri üretiliyor ══'
# Yalnız kaynak dağıtım (sdist) olan üç paket; içerik saf Python.
python3 -m pip wheel --no-deps -w build/py-wheels \
  odfpy==1.4.1 rank-bm25==0.2.2 zeyrek==0.2.0
echo '══ Windows site-packages hazırlanıyor (uv, Python 3.12) ══'
echo "uv önbelleği: $UV_CACHE_DIR (kalıcı ve paylaşılan)"
# uv hedef-yorumcunun marker larını doğru değerlendirir (aday-191).
# numpy==1.26.4 pini requirements-exe.txt içindedir.
uv pip install --target build/py-site --python-version 3.12 \
  --python-platform windows --find-links build/py-wheels \
  -r requirements.txt -r requirements-exe.txt
echo "Hazır: build/py-site ($(du -sh build/py-site | cut -f1))"
