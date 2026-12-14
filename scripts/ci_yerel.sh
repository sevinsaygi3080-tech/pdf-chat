#!/usr/bin/env bash
# scripts/ci_yerel.sh — yerel-CI kapı-zinciri (dr7-O1 kapanışı, 2026-11-12)
#
# Proje GitHub-host'ta DEĞİL (ZIP/Drive-dağıtımı; .github bilinçli-yok) →
# CI'nin-yerine tüm-kapılar tek-komutta. Paket sonrası bütünlük-guard'ı:
#   python3 scripts/paket_dogrula.py  (kurulu-ağaçta, MANIFEST vs disk)
#
# Kullanım: bash scripts/ci_yerel.sh [duman|tam]
#   duman (varsayılan): ruff + collect + hızlı-batch (aday-60/64 + lifecycle +
#             inceleme + core; aynı-process kompozisyonu)
#   tam:            TÜM test-suite headless (uzun; Docker-host'ta önerilir)
#
# Python-seçimi: PDFCHAT_PYTHON env → yoksa .venv/bin/python → python3
set -euo pipefail
cd "$(dirname "$0")/.."

# Temiz-ağaç koşumu: .venv yoksa kur; requirements-dev.txt'i kur ki
# test araçları (pytest/xdist/ruff) ve PyMuPDF .venv içinde olsun.
# Yoksa araçlar yalnız kullanıcı sitesine (~/.local) düşer; testler
# HOME'u geçici klasöre çevirince (tests/conftest.py) çocuk süreçler
# onları bulamaz. --ignore-installed: kullanıcı sitesi görünse bile
# kurulumu .venv'e ika eder.
if [ -z "${PDFCHAT_PYTHON:-}" ]; then
  if [ ! -x ".venv/bin/python" ]; then
    python3 -m venv --system-site-packages .venv
  fi
  PDFCHAT_PYTHON="$(pwd)/.venv/bin/python"
  mapfile -t _bm25_pins < <(grep -E '^(bm25s|rank-bm25)[[:space:]]*[<>=!~]' requirements.txt)
  if [ "${#_bm25_pins[@]}" -ne 2 ]; then
    echo "bm25 pinleri requirements.txt'te bulunamadı" >&2
    exit 1
  fi
  "$PDFCHAT_PYTHON" -m pip install -q --ignore-installed "${_bm25_pins[@]}"
  "$PDFCHAT_PYTHON" -m pip install -q --ignore-installed -r requirements-dev.txt
fi

if ! "$PDFCHAT_PYTHON" -m pytest --version >/dev/null 2>&1; then
  echo "pytest yok — önce bağımlılıkları kurun:" >&2
  echo "  $PDFCHAT_PYTHON -m pip install -r requirements-dev.txt" >&2
  exit 1
fi
# pytest .venv'de yoksa requirements-dev.txt'ten kur (kullanıcı sitesine
# bağımlı kalmamak için); ruff hâlâ ayrıca kurulur.
if ! "$PDFCHAT_PYTHON" -c "import _pytest, pathlib, sys; raise SystemExit(0 if pathlib.Path(_pytest.__file__).resolve().is_relative_to(pathlib.Path(sys.prefix).resolve()) else 1)" >/dev/null 2>&1; then
  "$PDFCHAT_PYTHON" -m pip install -q --ignore-installed -r requirements-dev.txt || true
fi
"$PDFCHAT_PYTHON" -m pip install -q --ignore-installed ruff

# Tam-suite paralel koşar (pytest-xdist, dosya-bazlı dağıtım: aynı dosya
# tek işçide — sıra/durum korunur); araç yoksa seri koşar, kapı aynı kalır.
# PDFCHAT_CI_ISCI=auto|N ile işçi sayısı seçilir.
_CI_PARALEL=""
if ! "$PDFCHAT_PYTHON" -c "import xdist" >/dev/null 2>&1; then
  "$PDFCHAT_PYTHON" -m pip install -q "pytest-xdist>=3,<4" >/dev/null 2>&1 || true
fi
if "$PDFCHAT_PYTHON" -c "import xdist" >/dev/null 2>&1; then
  _CI_PARALEL="-n ${PDFCHAT_CI_ISCI:-auto} --dist worksteal"
fi

# Küçük-tmpfs ortamları (sandbox): PDFCHAT_CI_BASETEMP=/disk/yol ile basetemp taşı
BASTEMP="${PDFCHAT_CI_BASETEMP:-$(mktemp -d /tmp/pdfchat-ci-XXXXXX)}"
mkdir -p "$BASTEMP"  # pytest-8.4 --basetemp parents=False: ebeveyn garantisi (aday-124)
trap 'rm -rf "$BASTEMP"' EXIT

# Adım sonuçları projede kalır: /tmp yeniden-başlatmada silinir; burada
# her adımın çıktısı ve exit-kodu tek dosyaya yazılır (duman/tam/sonuc).
_CI_SONUC_DIR="ci-sonuclari"
mkdir -p "$_CI_SONUC_DIR"
_CI_OLAYLAR="$_CI_SONUC_DIR/ci-olaylar.log"
_ci_kaydet() {  # $1 = adım, $2 = exit-kodu, $3 = süre(sn)
  printf '%s\t%s\t%s\t%s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$1" "$2" "$3" >> "$_CI_OLAYLAR"
}
_ci_sure() { echo $(( $(date +%s) - _CI_BASLANGIC )); }
_ci_adim_basla() { _CI_BASLANGIC=$(date +%s); }
_ci_adim_basla

echo "── [1/4] ruff"
if "$PDFCHAT_PYTHON" -m ruff check src/ tests/ > "$_CI_SONUC_DIR/ruff.log" 2>&1; then
  _ci_kaydet ruff 0 "$(_ci_sure)"; cat "$_CI_SONUC_DIR/ruff.log"
else
  _ci_kaydet ruff 1 "$(_ci_sure)"; cat "$_CI_SONUC_DIR/ruff.log" >&2; exit 1
fi
rm -rf src/.ruff_cache tests/.ruff_cache .ruff_cache
_ci_adim_basla

echo "── [2/4] collect-kapısı"
if ( cd src && "$PDFCHAT_PYTHON" -m pytest ../tests --collect-only -q -p no:cacheprovider ) > "$_CI_SONUC_DIR/collect.log" 2>&1; then
  _ci_kaydet collect 0 "$(_ci_sure)"; tail -1 "$_CI_SONUC_DIR/collect.log"
else
  _ci_kaydet collect 1 "$(_ci_sure)"; tail -20 "$_CI_SONUC_DIR/collect.log" >&2; exit 1
fi
_ci_adim_basla

# Kırmızı koşuda yalnız son satır değil, düşen test adları da görünsün.
# Adım logu proje içinde kalır ($BASTEMP yalnız basetemp); her koşuda
# _ci_kaydet ile sonuc + süre ci-olaylar.log'a yazılır.
_ci_kos() {  # $1 = etiket, kalanı = pytest komutu
  local etiket="$1"; shift
  local log="$_CI_SONUC_DIR/$etiket.log"
  local xml="$PWD/$_CI_SONUC_DIR/$etiket.xml"
  _ci_adim_basla
  if ! ( cd src && env -u DISPLAY PDFCHAT_TEST_TIMEOUT="${PDFCHAT_TEST_TIMEOUT:-120}" "$PDFCHAT_PYTHON" -m pytest "$@" \
         -q -p no:cacheprovider --junitxml="$xml" ) > "$log" 2>&1; then
    _ci_kaydet "$etiket" 1 "$(_ci_sure)"
    if ls "$_CI_SONUC_DIR"/takilma-*.txt >/dev/null 2>&1; then
      echo "TAKILMA KANITI (ci-sonuclari/):" >&2
      ls "$_CI_SONUC_DIR"/takilma-*.txt >&2
      head -40 "$_CI_SONUC_DIR"/takilma-*.txt >&2
    fi
    grep -E '^(FAILED|ERROR)' "$log" | head -20 >&2 || true
    tail -1 "$log" >&2
    echo "CI-YEREL: KIRMIZI ($etiket)" >&2
    echo "CI-YEREL SONUC: $_CI_SONUC_DIR/$etiket.log" >&2
    exit 1
  fi
  _ci_kaydet "$etiket" 0 "$(_ci_sure)"
  tail -1 "$log"
  # Atlama raporu: gruplar basılır; ana modül (fastembed vb.) yoksa kırmızı.
  if ! "$PDFCHAT_PYTHON" scripts/atlan_denetle.py "$xml"; then
    _ci_kaydet "$etiket" 1 "$(_ci_sure)"
    echo "CI-YEREL: KIRMIZI ($etiket — ana modül eksik, atlanan testler var)" >&2
    echo "CI-YEREL SONUC: $_CI_SONUC_DIR/$etiket.log" >&2
    exit 1
  fi
}

echo "── [3/4] duman-batch (aynı-process kompozisyonu)"
_ci_kos duman \
    ../tests/test_bellek_aday60.py \
    ../tests/test_diskcache_aday64.py \
    ../tests/test_pdf_page_index_lifecycle.py \
    ../tests/test_inceleme_yamalari.py \
    ../tests/test_core.py \
    --basetemp="$BASTEMP/duman"

if [ "${1:-duman}" = "tam" ]; then
  echo "── [4/4] tam-suite (headless; uzun)"
  _ci_kos tam ../tests $_CI_PARALEL --basetemp="$BASTEMP/tam"
else
  echo "── [4/4] atlandı (tam-suite için: bash scripts/ci_yerel.sh tam)"
fi

# aday-160: derlenmiş AppImage varsa kendi-denemelerini koş (derleme yok).
# dist/ boşsa adım sessizce atlanır; bozuk paket burada yakalanır.
echo "── AppImage dumanı"
_ci_adim_basla
if "$PDFCHAT_PYTHON" scripts/appimage_duman.py --skip-if-missing --gui auto > "$_CI_SONUC_DIR/duman-appimage.log" 2>&1; then
  _ci_kaydet appimage-dumani 0 "$(_ci_sure)"; cat "$_CI_SONUC_DIR/duman-appimage.log"
else
  _ci_kaydet appimage-dumani 1 "$(_ci_sure)"; cat "$_CI_SONUC_DIR/duman-appimage.log" >&2; exit 1
fi

echo "CI-YEREL: YEŞİL"
echo "CI-YEREL SONUCLAR: $_CI_SONUC_DIR/"
