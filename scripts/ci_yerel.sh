#!/usr/bin/env bash
# scripts/ci_yerel.sh — yerel-CI kapı-zinciri (dr7-O1 kapanışı, 2026-11-12)
#
# Proje GitHub-host'ta DEĞİL (ZIP/Drive-dağıtımı; .github bilinçli-yok) →
# CI'nin-yerine tüm-kapılar tek-komutta. Paket sonrası bütünlük-guard'ı:
#   python3 scripts/paket_dogrula.py  (kurulu-ağaçta, MANIFEST vs disk)
#
# Kullanım: bash scripts/ci_yerel.sh [duman|surum|tam]
#   duman (varsayılan): ruff + collect + hızlı-batch (aday-60/64 + lifecycle +
#             inceleme + core + e5/intent-resolver sözleşmesi; aynı-process
#             kompozisyonu)
#   surum:          duman koşumu + artefakt tazeliği --strict (sürüm kontrolü;
#             drift uyarısı CI'yı KIRMIZI yapar)
#   tam:            TÜM test-suite headless (uzun; Docker-host'ta önerilir)
#
# Python-seçimi: PDFCHAT_PYTHON env → yoksa .venv/bin/python → python3
set -euo pipefail
cd "$(dirname "$0")/.."

_CI_KIP="${1:-duman}"
_CI_STRICT=()
if [ "$_CI_KIP" = "surum" ]; then
  _CI_STRICT=(--strict --surum-denetimi)
fi

# AppImage-oturumu sızıntısı (2026-12-16): Vibe-Desktop AppImage içinden
# koşulduğunda LD_LIBRARY_PATH, AppImage'in kendi libstdc++'ını sızdırıyor;
# sistem tesseract 'GLIBCXX_3.4.32 not found' ile düşüyor → aday86 OCR
# entegrasyon testi sahte-KIRMIZI. Sızıntı yolunu süz.
if [ -n "${LD_LIBRARY_PATH:-}" ] && printf '%s' "$LD_LIBRARY_PATH" | grep -q 'vibe-app-server'; then
  LD_LIBRARY_PATH="$(printf '%s' "$LD_LIBRARY_PATH" | tr ':' '\n' | grep -v 'vibe-app-server' | paste -sd: - || true)"
  export LD_LIBRARY_PATH
fi

# Eşzamanlı-koşum kilidi (flock): iki ci_yerel.sh aynı basetemp + ci-sonuclari
# dosyalarını paylaşırsa geçici klasörler birbirini siler (2026-12-14 kanıtı).
# Kilit dosyası ci-sonuclari/ altında (gitignore'lu); süreç ölünce kernel bırakır.
_CI_KILIT="${PDFCHAT_CI_KILIT:-ci-sonuclari/.kilidi}"
if command -v flock >/dev/null 2>&1; then
  mkdir -p "$(dirname "$_CI_KILIT")"
  exec 9>"$_CI_KILIT"
  if ! flock -n 9; then
    echo "HATA: başka bir ci_yerel.sh koşumu sürüyor — ikinci koşum basetemp ve kayıt dosyalarını paylaşamaz." >&2
    echo "  Önce onun bitmesini bekleyin (kilit: $_CI_KILIT)." >&2
    exit 1
  fi
else
  echo "UYARI: flock yok — kilit uygulanamadı, eşzamanlı koşum riski sürüyor" >&2
fi

# Temiz-ağaç koşumu: .venv yoksa kur. Paket kurulumu tek yerde,
# aşağıdaki venv korumasındadır (bm25 pinleri requirements-dev.txt
# üzerinden gelir; ayrı bm25 kurulumu yinelenir, koşulmaz).
# --ignore-installed: kullanıcı sitesi görünse bile .venv'e kurar.
# Pip önbelleği proje içinde (.pip-cache/, gitignore'da): taze
# kurulum ağdan değil önbellekten beslenir (ilk kurulum 3dk12sn idi).
export PIP_CACHE_DIR="${PIP_CACHE_DIR:-$PWD/.pip-cache}"
mkdir -p "$PIP_CACHE_DIR"
if [ -z "${PDFCHAT_PYTHON:-}" ]; then
  if [ ! -x ".venv/bin/python" ]; then
    python3 -m venv --system-site-packages .venv
  fi
  PDFCHAT_PYTHON="$(pwd)/.venv/bin/python"
fi

# Test araçları (pytest, PyMuPDF) venv içinde olmalı: conftest
# HOME'u geçici klasöre çevirir, kullanıcı sitesi (~/.local) xdist
# işçilerinde ve çocuk süreçlerde görünmez. Araçlar venv dışında
# ise requirements-dev.txt'i venv'e kur (tek kurulum yeri).
# Venv dışı python'da kurulum denenmez; yalnız uyarı verilir —
# paralel koşum ve çocuk-süreç testleri orada çalışmayabilir.
if "$PDFCHAT_PYTHON" -c "import sys; raise SystemExit(0 if sys.prefix != sys.base_prefix else 1)" >/dev/null 2>&1; then
  if ! "$PDFCHAT_PYTHON" -c "import _pytest, pymupdf, pathlib, sys; _p = pathlib.Path(sys.prefix).resolve(); raise SystemExit(0 if pathlib.Path(_pytest.__file__).resolve().is_relative_to(_p) and pathlib.Path(pymupdf.__file__).resolve().is_relative_to(_p) else 1)" >/dev/null 2>&1; then
    "$PDFCHAT_PYTHON" -m pip install -q --ignore-installed -r requirements-dev.txt
  fi
else
  echo "UYARI: venv dışı python — test araçları kullanıcı sitesindeyse paralel/çocuk-süreç testleri HOME değişince bulunamayabilir" >&2
fi

if ! "$PDFCHAT_PYTHON" -m pytest --version >/dev/null 2>&1; then
  echo "pytest yok — önce bağımlılıkları kurun:" >&2
  echo "  $PDFCHAT_PYTHON -m pip install -r requirements-dev.txt" >&2
  exit 1
fi
# Fail-fast venv denetimi (adım 1'den önce): pytest/PyMuPDF venv içinde
# çözülmeli. Çözülmezse xdist işçileri ve çocuk süreçler HOME geçici
# olunca (tests/conftest.py) ModuleNotFoundError ile ölür; burada tek
# açık mesajla dur. Venv dışı python'da denetlenmez (üstteki uyarı yeter).
if "$PDFCHAT_PYTHON" -c "import sys; raise SystemExit(0 if sys.prefix != sys.base_prefix else 1)" >/dev/null 2>&1; then
  if ! "$PDFCHAT_PYTHON" -c "import _pytest, pymupdf, pathlib, sys; _p = pathlib.Path(sys.prefix).resolve(); raise SystemExit(0 if pathlib.Path(_pytest.__file__).resolve().is_relative_to(_p) and pathlib.Path(pymupdf.__file__).resolve().is_relative_to(_p) else 1)" >/dev/null 2>&1; then
    echo "HATA: pytest/PyMuPDF .venv içinde değil — kurulum başarısız mı?" >&2
    echo "  $PDFCHAT_PYTHON -m pip install --ignore-installed -r requirements-dev.txt" >&2
    echo "  Sonra yeniden koşun; araçlar kullanıcı sitesindeyse xdist işçileri temp HOME altında onları bulamaz." >&2
    exit 1
  fi
fi
"$PDFCHAT_PYTHON" -m pip install -q --ignore-installed --requirement requirements-ci.txt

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

# Basetemp proje içinde (ci-sonuclari/ altında, gitignore'lu): /tmp
# sistem tarafından temizlenirse xdist işçi klasörleri (popen-gw*)
# kaybolur ve yüzlerce ayar hatası çıkar (2026-12-14 kanıtı: 973 hata).
# PDFCHAT_CI_BASETEMP ile yine de başka yere taşınabilir.
# Kök export edilir: ev koruması (tests/conftest.py) yalnız sistem
# geçici klasörünü ve bu kökü izinli sayar; desen kolu yoktur.
mkdir -p ci-sonuclari  # basetemp ebeveyni + sonuç klasörü (aşağıda yenilenir)
BASTEMP="${PDFCHAT_CI_BASETEMP:-$(mktemp -d "$PWD/ci-sonuclari/basetemp-XXXXXX")}"
export PDFCHAT_CI_BASETEMP="$BASTEMP"
mkdir -p "$BASTEMP"  # pytest-8.4 --basetemp parents=False: ebeveyn garantisi (aday-124)
trap '_rc=$?; if [ "$_rc" -ne 0 ]; then "$PDFCHAT_PYTHON" scripts/ci_hata_raporu.py "$_CI_SONUC_DIR" "$_CI_OLAYLAR" >/dev/null 2>&1 || true; echo "CI-YEREL HATA RAPORU: $_CI_SONUC_DIR/hata-raporu.txt" >&2; fi; rm -rf "$BASTEMP"' EXIT

# Adım sonuçları projede kalır: /tmp yeniden-başlatmada silinir; burada
# her adımın çıktısı ve exit-kodu tek dosyaya yazılır (duman/tam/sonuc).
_CI_SONUC_DIR="ci-sonuclari"
mkdir -p "$_CI_SONUC_DIR"
_CI_OLAYLAR="$_CI_SONUC_DIR/ci-olaylar.log"
_ci_kaydet() {  # $1 = adım, $2 = exit-kodu, $3 = süre(sn), $4 = uyarı sayısı (isteğe bağlı); 6. sütun kip
  printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$1" "$2" "$3" "${4:-}" "$_CI_KIP" >> "$_CI_OLAYLAR"
}
_ci_sure() { echo $(( $(date +%s) - _CI_BASLANGIC )); }
_ci_adim_basla() { _CI_BASLANGIC=$(date +%s); }
_ci_adim_basla

# Gizli anahtar ve gizli dosya kapısı.
_ci_adim_basla
if ! "$PDFCHAT_PYTHON" scripts/gizli_anahtar_tara.py > "$_CI_SONUC_DIR/gizli-anahtar.log" 2>&1; then
  _ci_kaydet gizli-dosya 1 "$(_ci_sure)"; cat "$_CI_SONUC_DIR/gizli-anahtar.log" >&2; exit 1
fi
_ci_kaydet gizli-dosya 0 "$(_ci_sure)"; cat "$_CI_SONUC_DIR/gizli-anahtar.log"

# Derleme sonrası adım: dist/'te paket varsa meta commit'lerini paketlerin
# gömülü BUILD-COMMIT'lerine eşle (appdir_builder.sh AppImage içine
# usr/src/BUILD-COMMIT, pdfchat_exe.spec EXE içine _internal/BUILD-COMMIT yazar).
echo "── derleme-meta-guncelle"
_ci_adim_basla
if compgen -G "dist/pdf-chat-*-x86_64.AppImage" >/dev/null || [ -e dist/pdfchat_exe ]; then
  if "$PDFCHAT_PYTHON" scripts/derleme_meta_guncelle.py > "$_CI_SONUC_DIR/derleme-meta.log" 2>&1; then
    _ci_kaydet derleme-meta 0 "$(_ci_sure)"; cat "$_CI_SONUC_DIR/derleme-meta.log"
  else
    _ci_kaydet derleme-meta 1 "$(_ci_sure)"; cat "$_CI_SONUC_DIR/derleme-meta.log" >&2
  fi
else
  echo "dist/ içinde paket yok; meta güncellemesi atlandı."
  _ci_kaydet derleme-meta 0 "$(_ci_sure)"
fi

# Artefakt tazeliği: izlenen derleme meta verisi (dogrulama/derleme-meta.toml)
# AppImage/EXE için kaynak yollarında sonraki commit veya kaydedilmemiş
# değişiklik varsa CI KIRMIZI — paketler güncel kodla yeniden derlenmeli.
echo "── [0/5] artefakt-tazeligi"
_ci_adim_basla
if ! compgen -G "dist/pdf-chat-*-x86_64.AppImage" >/dev/null && [ ! -d dist/pdfchat_exe ]; then
  echo "dist/ içinde paket yok; artefakt tazeliği atlandı."
  _CI_UYARI=$(grep -c '^UYARI:' "$_CI_SONUC_DIR/artefakt-tazeligi.log" 2>/dev/null || true)
  _ci_kaydet artefakt-tazeligi 0 "$(_ci_sure)" "$_CI_UYARI"
elif "$PDFCHAT_PYTHON" scripts/artefakt_tazelik.py "${_CI_STRICT[@]}" > "$_CI_SONUC_DIR/artefakt-tazeligi.log" 2>&1; then
  _CI_UYARI=$(grep -c '^UYARI:' "$_CI_SONUC_DIR/artefakt-tazeligi.log" || true)
  _ci_kaydet artefakt-tazeligi 0 "$(_ci_sure)" "$_CI_UYARI"; cat "$_CI_SONUC_DIR/artefakt-tazeligi.log"
else
  _CI_UYARI=$(grep -c '^UYARI:' "$_CI_SONUC_DIR/artefakt-tazeligi.log" || true)
  _ci_kaydet artefakt-tazeligi 1 "$(_ci_sure)" "$_CI_UYARI"; cat "$_CI_SONUC_DIR/artefakt-tazeligi.log" >&2; exit 1
fi
_ci_adim_basla

echo "── [1/5] ruff"
if "$PDFCHAT_PYTHON" -m ruff check . > "$_CI_SONUC_DIR/ruff.log" 2>&1; then
  _ci_kaydet ruff 0 "$(_ci_sure)"; cat "$_CI_SONUC_DIR/ruff.log"
else
  _ci_kaydet ruff 1 "$(_ci_sure)"; cat "$_CI_SONUC_DIR/ruff.log" >&2; exit 1
fi
rm -rf src/.ruff_cache tests/.ruff_cache .ruff_cache
_ci_adim_basla

echo "── [2/5] collect-kapısı"
if ( cd src && "$PDFCHAT_PYTHON" -m pytest ../tests --collect-only -q -p no:cacheprovider ) > "$_CI_SONUC_DIR/collect.log" 2>&1; then
  _ci_kaydet collect 0 "$(_ci_sure)"; tail -1 "$_CI_SONUC_DIR/collect.log"
else
  _ci_kaydet collect 1 "$(_ci_sure)"; tail -20 "$_CI_SONUC_DIR/collect.log" >&2; exit 1
fi
_ci_adim_basla

# Kırmızı koşuda yalnız son satır değil, düşen test adları da görünsün.
# Adım logu proje içinde kalır ($BASTEMP yalnız basetemp); her koşuda
# _ci_kaydet ile sonuc + süre ci-olaylar.log'a yazılır.
# Ekran: xvfb-run varsa sanal ekran (kullanıcının masaüstü kullanılmaz);
# yoksa DISPLAY olduğu gibi geçer (yoksa GUI testleri atlanır).
# xvfb-run DISPLAY'i kendisi kurar; koşu öncesi silinmez (926 atlama).
_CI_EKRAN=()
if command -v xvfb-run >/dev/null 2>&1; then
  _CI_EKRAN=(xvfb-run -a)
fi
_ci_kos() {  # $1 = etiket, kalanı = pytest komutu
  local etiket="$1"; shift
  local log="$_CI_SONUC_DIR/$etiket.log"
  local xml="$PWD/$_CI_SONUC_DIR/$etiket.xml"
  _ci_adim_basla
  if ! ( cd src && "${_CI_EKRAN[@]}" env PDFCHAT_TEST_TIMEOUT="${PDFCHAT_TEST_TIMEOUT:-120}" "$PDFCHAT_PYTHON" -m pytest "$@" \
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

echo "── [3/5] duman-batch (aynı-process kompozisyonu)"
_ci_kos duman \
    ../tests/test_bellek_aday60.py \
    ../tests/test_diskcache_aday64.py \
    ../tests/test_pdf_page_index_lifecycle.py \
    ../tests/test_inceleme_yamalari.py \
    ../tests/test_core.py \
    ../tests/test_ui_sozluk.py \
    ../tests/test_i18n_tara.py \
    ../tests/test_aday184.py \
    ../tests/test_embedding_model_secimi.py \
    ../tests/test_e5_prefix.py \
    ../tests/test_semantic_intent_resolver_model.py \
    ../tests/test_semantic_index_on_ek.py \
    ../tests/test_gomme_sozlesmesi.py \
    ../tests/test_gizli_anahtar_tara_genis.py \
    ../tests/test_html_metin_duzeni.py \
    ../tests/test_offline_paket.py \
    ../tests/test_ci_tedarik_zinciri.py \
    ../tests/test_dokuman_tutarliligi.py \
    ../tests/test_oturum_iki_surec.py \
    ../tests/test_baslangic_yukleme_uyarilari.py \
    ../tests/test_pdf_arama_ui.py \
    ../tests/test_benchmark_karsilastir.py \
    ../tests/test_alinti_kaynak_dogrulama.py \
    ../tests/test_pasif_pdf_on_yukleme.py \
    ../tests/test_pdfium_yeni_dokuman.py \
    --basetemp="$BASTEMP/duman"

# Benchmark kapısı (2026-12-16): getirme/tip kalitesi eşiği — sessiz
# retrieval gerilemelerini CI kırmızı yapar. Eşikler benchmark dosyalarında.
# Gerçek-derlem kapısı kullanıcı-PDF'lerine bağlı; USB/dizin yoksa ATLANDI.
# Fusion kapısı (2026-12-16): kullanıcı-görü BM25+FastEmbed birleşimi;
# --gate-onbellek-ister ile soğuk vektör-önbelleğinde ATLANIR (sıcak koşum
# ~2 dk; soğuk koşum ~75 dk gömme olurdu — ısıtma tek seferlik, mesajda).
echo "── [4/5] benchmark-kapısı (sentetik QA + soru-tipi + OCR gürültü + OCR rakam + gerçek-derlem + fusion + anlam-semantik + havuz-vektör + performans)"
_ci_adim_basla
if [ "${PDFCHAT_CI_BENCHMARK:-1}" = "0" ]; then
  echo "── [4/5] benchmark-kapısı atlandı (PDFCHAT_CI_BENCHMARK=0)"
  _ci_kaydet benchmark 0 "$(_ci_sure)"
elif "$PDFCHAT_PYTHON" tests/benchmark_synthetic_qa.py --gate > "$_CI_SONUC_DIR/benchmark.log" 2>&1 \
   && "$PDFCHAT_PYTHON" tests/benchmark_soru_tipi.py --gate >> "$_CI_SONUC_DIR/benchmark.log" 2>&1 \
   && "$PDFCHAT_PYTHON" tests/benchmark_ocr_gurultu.py --gate >> "$_CI_SONUC_DIR/benchmark.log" 2>&1 \
   && "$PDFCHAT_PYTHON" tests/benchmark_ocr_rakam.py --gate >> "$_CI_SONUC_DIR/benchmark.log" 2>&1 \
   && "$PDFCHAT_PYTHON" tests/benchmark_gercek_derlem.py --gate >> "$_CI_SONUC_DIR/benchmark.log" 2>&1 \
   && PDFCHAT_EMBED_ISLEM=yerel "$PDFCHAT_PYTHON" tests/benchmark_fusion.py --gate --gate-onbellek-ister >> "$_CI_SONUC_DIR/benchmark.log" 2>&1 \
   && PDFCHAT_EMBED_ISLEM=yerel "$PDFCHAT_PYTHON" tests/benchmark_anlam_semantik.py --gate --gate-onbellek-ister >> "$_CI_SONUC_DIR/benchmark.log" 2>&1 \
   && PDFCHAT_EMBED_ISLEM=yerel "$PDFCHAT_PYTHON" tests/benchmark_havuz_vektor.py --gate --gate-onbellek-ister >> "$_CI_SONUC_DIR/benchmark.log" 2>&1 \
   && "$PDFCHAT_PYTHON" tests/benchmark_performans.py --gate >> "$_CI_SONUC_DIR/benchmark.log" 2>&1 \
   && "$PDFCHAT_PYTHON" tests/benchmark_puanlayici.py --gate >> "$_CI_SONUC_DIR/benchmark.log" 2>&1; then
  _ci_kaydet benchmark 0 "$(_ci_sure)"; cat "$_CI_SONUC_DIR/benchmark.log"
else
  _ci_kaydet benchmark 1 "$(_ci_sure)"; cat "$_CI_SONUC_DIR/benchmark.log" >&2
  exit 1
fi

if [ "$_CI_KIP" = "tam" ]; then
  echo "── [5/5] tam-suite (headless; uzun)"
  _ci_kos tam ../tests $_CI_PARALEL --basetemp="$BASTEMP/tam"
else
  echo "── [5/5] atlandı (tam: ... tam; sürüm: ... surum)"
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
"$PDFCHAT_PYTHON" scripts/ci_ozet.py "$_CI_OLAYLAR" || true
