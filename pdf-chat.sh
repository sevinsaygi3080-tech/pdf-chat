#!/usr/bin/env bash
# Debian/Linux için tek giriş noktası: docker build + test + AppImage + GUI.
set -Eeuo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
ROOT="$PWD"
IMAGE=${PDFCHAT_IMAGE:-pdf-chat:dev}
VERSION=${APP_VERSION:-$(sed -n 's/^APP_VERSION = "\(.*\)"/\1/p' "$ROOT/src/pdfchat_version.py" | head -n 1)}
# aday-77: kalıcı veri kökü proje-DIŞINDA. Kullanıcı proje klasörünü
# silip taze paket açsa bile önbellek/oturum/anahtarlar/çeviri-paketleri
# korunur (16.-koşum: data 6. kez sıfırdan başladı; ritüel = taze açılım).
DATA_ROOT=${PDFCHAT_DATA_ROOT:-}
if [[ -z "$DATA_ROOT" ]]; then
  DATA_ROOT="${HOME:-$PWD}/pdf-chat-data"
fi
CACHE_ROOT=${PDFCHAT_CACHE_DIR:-${XDG_CACHE_HOME:-${HOME:-$PWD}/.cache}/pdfchat}
MODEL_CACHE=${PDFCHAT_MODEL_CACHE:-}
DOCKER=()
export DOCKER_BUILDKIT="${DOCKER_BUILDKIT:-1}"
trap 'rc=$?; echo "HATA: işlem tamamlanamadı (satır $LINENO, kod $rc). Yukarıdaki hata çıktısına bakın." >&2' ERR

help() {
cat <<'HELP'
PDF Chat yöneticisi (Linux x86_64)
  ./pdf-chat.sh               Etkileşimli menü
  ./pdf-chat.sh --all         İmajı derle, test et ve AppImage oluştur
  ./pdf-chat.sh --all-run     Yukarıdakilerden sonra Docker GUI aç
  ./pdf-chat.sh --build       Yalnızca Docker imajını oluştur/güncelle
  ./pdf-chat.sh --test        Birim ve sanal ekran GUI testleri
  ./pdf-chat.sh --dogrula     Paket-bütünlüğü denetimi (MANIFEST.sha256)
  ./pdf-chat.sh --models      Eksik NLTK/FastEmbed modellerini Docker içinde indir/doğrula
  ./pdf-chat.sh --appimage    Docker içinde AppImage oluştur ve test et
  ./pdf-chat.sh --exe         Yalnızca Windows EXE (Docker+wine) derle
  ./pdf-chat.sh --nuitka      Yalnızca Linux çalıştırılabilir (Docker+Nuitka) derle
  ./pdf-chat.sh --mingw       Yalnızca C/C++ Windows araçları (Docker+mingw-w64) derle
  ./pdf-chat.sh --run         Uygulamayı Docker içinde masaüstünde aç
  ./pdf-chat.sh --oturum-dogrula  Oturum dosyalarını denetle
  ./pdf-chat.sh --oturum-onar     Oturum dosyalarını güvenli onar
  ./pdf-chat.sh --shell       Geliştirme kabuğu (src/ yazılabilir)
  ./pdf-chat.sh --help        Bu yardım

İsteğe bağlı paketler: INSTALL_OPTIONAL=1 ./pdf-chat.sh --all
Dosyalar: varsayılan olarak ev dizini /documents altında salt okunur görünür.
Başka klasör: PDFCHAT_DOCUMENTS_DIR=/mutlak/yol ./pdf-chat.sh --run
Yazma izni: PDFCHAT_DOCUMENTS_MODE=rw ./pdf-chat.sh --run
HELP
  echo "Data yeri: $DATA_ROOT (PDFCHAT_DATA_ROOT ile değiştirilebilir; proje klasörü silinse de veriler kalır)."
  echo "Derleme önbelleği: $CACHE_ROOT (PDFCHAT_CACHE_DIR ile değiştirilebilir)."
}
check_project() {
  [[ "$(uname -s)" = Linux && "$(uname -m)" = x86_64 ]] || { echo 'Bu iş akışı Linux x86_64 gerektirir.' >&2; exit 1; }
  for f in Dockerfile requirements.txt requirements-optional.txt scripts/appdir_builder.sh src/pdf_chat_app_v44.py src/merged_auxiliary_modules.py src/pdfchat_local_actions.py src/pdfchat_document_compare.py src/pdfchat_extraction_audit.py src/pdfchat_page_numbering.py src/pdfchat_citation_inventory.py src/pdfchat_note_context.py src/pdfchat_navigation_audit.py src/pdfchat_crossrefs.py src/pdfchat_text_quality.py src/pdfchat_ocr_compare.py src/pdfchat_ocr_search.py src/pdfchat_ocr_index.py src/pdfchat_ocr_index_compare.py src/pdfchat_ocr_index_audit.py src/pdfchat_ocr_index_map.py src/pdfchat_ocr_index_reset_range.py src/pdfchat_ocr_rank.py src/pdfchat_ocr_page_windows.py src/pdfchat_ocr_quote_audit.py src/pdfchat_ocr_quote_search.py src/pdfchat_pdf_quote_search.py src/pdfchat_quote_sources_compare.py src/pdfchat_text_ocr_coverage.py src/pdfchat_ocr_triage.py src/pdfchat_page_image_cues.py src/pdfchat_layout_repair.py src/pdfchat_table_evidence.py src/pdfchat_models.py src/pdfchat_chunking.py src/pdfchat_semantic_compat.py src/pdfchat_embedding_pool.py src/pdfchat_bm25_compat.py src/vnlp_patch.py scripts/install_fastembed_model.py; do
    [[ -f "$f" ]] || { echo "Eksik proje dosyası: $f. Betiği proje klasöründen kullanın." >&2; exit 1; }
  done
  [[ "$VERSION" =~ ^[a-zA-Z0-9._-]+$ ]] || { echo 'Geçersiz APP_VERSION.' >&2; exit 1; }
  # Salt-okunur proje (ör. --test'in konteyner bağlantısı) klasör oluşturmayı
  # engelleyebilir; kritik değildir: çalışma anı veri/çıktı klasörleri ortam
  # değişkenleriyle hedeflenir. Ölümcül yapılmaz, yalnız uyarılır.
  # aday-77: proje-içi data KULLANILMAZ; sadece data kökü + dist/documents
  # burada hazırlanır. user/system prepare'de, taşıma SONRASI oluşturulur
  # (yoksa taşıma-kontrolü "dolu" görürdü).
  if ! mkdir -p "$DATA_ROOT" dist documents 2>/dev/null; then
    echo 'Uyarı: proje veya data klasörü yazılabilir değil; klasörler önceden oluşturulamadı.' >&2
  fi
}
check_docker() {
  if ! command -v docker >/dev/null 2>&1; then
    echo 'Docker kurulu değil. Debian 13 için Docker Engine kurup başlatın; betik sistemi kendiliğinden değiştirmez.' >&2
    echo 'Docker Debian kurulum: https://docs.docker.com/engine/install/debian/' >&2
    exit 1
  fi
  if docker info >/dev/null 2>&1; then
    DOCKER=(docker)
  elif command -v sudo >/dev/null && sudo -n docker info >/dev/null 2>&1; then
    echo 'Docker erişimi için sudo kullanılıyor.'
    DOCKER=(sudo docker)
  else
    echo 'Docker daemon erişilemiyor. Çalıştığını ve kullanıcı yetkilerini kontrol edin.' >&2
    echo 'Gerekirse: sudo systemctl start docker; ardından oturumu yeniden açın veya sudo ile çalıştırın.' >&2
    exit 1
  fi
}
# Eski sürümün data/home içeriği mevcut kullanıcı verileriyle güvenli birleştirilir.
# Çakışan kaynaklar asla üzerine yazılmaz; data/user altında ayrı yedeklenir.
HOME_MIGRATION_BACKUP=""
migrate_home_tree() {
  local src="$1" dst="$2" rel="$3" entry name target relative backup_parent
  [[ -r "$src" && -x "$src" ]] || { echo "Eski veri dizini okunamıyor: $src" >&2; return 1; }
  while IFS= read -r -d '' entry; do
    name=${entry##*/}
    target="$dst/$name"
    relative="${rel:+$rel/}$name"
    if [[ ! -e "$target" && ! -L "$target" ]]; then
      mv -nT -- "$entry" "$target"
      [[ ! -e "$entry" && ! -L "$entry" ]] || { echo "Taşıma çakışması: $entry" >&2; return 1; }
    elif [[ -d "$entry" && ! -L "$entry" && -d "$target" && ! -L "$target" ]]; then
      migrate_home_tree "$entry" "$target" "$relative"
      rmdir -- "$entry"
    else
      if [[ -z "$HOME_MIGRATION_BACKUP" ]]; then
        HOME_MIGRATION_BACKUP=$(mktemp -d "$DATA_ROOT/user/.home-tasima-yedegi.XXXXXX")
      fi
      backup_parent=$(dirname -- "$HOME_MIGRATION_BACKUP/$relative")
      mkdir -p -- "$backup_parent"
      mv -nT -- "$entry" "$HOME_MIGRATION_BACKUP/$relative"
      [[ ! -e "$entry" && ! -L "$entry" ]] || { echo "Yedek taşıma çakışması: $entry" >&2; return 1; }
    fi
  done < <(find "$src" -mindepth 1 -maxdepth 1 -print0)
}
migrate_legacy_home() {
  local legacy="$DATA_ROOT/home"
  [[ -e "$legacy" || -L "$legacy" ]] || return 0
  echo 'Eski data/home verileri data/user içine güvenle taşınıyor.'
  if [[ -d "$legacy" && ! -L "$legacy" ]]; then
    migrate_home_tree "$legacy" "$DATA_ROOT/user" ""
    rmdir -- "$legacy"
  else
    HOME_MIGRATION_BACKUP=$(mktemp -d "$DATA_ROOT/user/.home-tasima-yedegi.XXXXXX")
    mv -T -- "$legacy" "$HOME_MIGRATION_BACKUP/home"
  fi
  if [[ -n "$HOME_MIGRATION_BACKUP" ]]; then
    echo "Çakışan veya özel eski veriler korunmuştur: $HOME_MIGRATION_BACKUP"
  fi
}
aday77_data_tasi() {
  # aday-77: proje-içi data varsa yeni kalıcı köke TAŞINIR (mv; asla
  # silinmez). user/system yeni yerde zaten varsa (iki dolu kopya) dokunma:
  # çakışma-belirsizliği yerine eski kopya yerinde kalır, kullanıcı karar verir.
  local eski="$ROOT/data" entry
  [[ -d "$eski" && ! -L "$eski" ]] || return 0
  if [[ -d "$DATA_ROOT/user" || -d "$DATA_ROOT/system" ]]; then
    echo "UYARI: hem $eski hem $DATA_ROOT dolu görünüyor; eski kopya yerinde bırakıldı. Doğru olanı seçip diğerini elle kaldırın." >&2
    return 0
  fi
  echo "aday-77: proje-içi data kalıcı yere taşınıyor: $DATA_ROOT (önbellek/oturum/anahtarlar korunur)"
  while IFS= read -r -d '' entry; do
    mv -nT -- "$entry" "$DATA_ROOT/${entry##*/}"
    [[ ! -e "$entry" && ! -L "$entry" ]] || { echo "Taşıma çakışması: $entry" >&2; return 1; }
  done < <(find "$eski" -mindepth 1 -maxdepth 1 -print0)
  rmdir -- "$eski" 2>/dev/null || echo "Not: $eski tam boşaltılamadı; elle denetleyin." >&2
}
prepare() { check_project; aday77_data_tasi; mkdir -p "$DATA_ROOT/user" "$DATA_ROOT/system" "$CACHE_ROOT"; check_docker; migrate_legacy_home; }
image_exists() { "${DOCKER[@]}" image inspect "$IMAGE" >/dev/null 2>&1; }
image_content_hash() {
  # Dockerfile + requirements içeriğinin özeti: apt/pip katmanı değişiklikleri
  # import taramasına görünmez (paketi kurulu gören eski imaj sessizce
  # kullanılırdı); etiket karşılaştırması bunu kapatır.
  cat "$ROOT/Dockerfile" "$ROOT/requirements.txt" "$ROOT/requirements-optional.txt" 2>/dev/null \
    | sha256sum | cut -c1-12
}
image_content_label() {
  "${DOCKER[@]}" image inspect "$IMAGE" \
    --format '{{ index .Config.Labels "org.pdfchat.content-hash" }}' 2>/dev/null || true
}
ensure_image() {
  # Otomatik onarım eski OCR'lı imajı temel imajla değiştirmesin. Kullanıcı
  # INSTALL_OPTIONAL değerini açıkça verdiyse tercihine dokunma.
  if [[ ! ${INSTALL_OPTIONAL+x} ]] && image_exists && \
      "${DOCKER[@]}" run --rm --entrypoint python "$IMAGE" -c \
      'import pytesseract, pypdfium2, shutil; assert shutil.which("tesseract"); assert {"tur","eng"} <= set(pytesseract.get_languages())' >/dev/null 2>&1; then
    export INSTALL_OPTIONAL=1
    echo 'Mevcut OCR kurulumu otomatik imaj onarımında korunacak.'
  fi
  if ! image_exists; then build; fi
  # İçerik hash'i uyuşmazlığında yeniden derle: tarama yalnız importlanabilir
  # paketleri görür; Dockerfile apt katmanı değişikliğini (ör. libXcursor1)
  # göremez. Etiketsiz eski imaj (etiket boş) da burada yenilenir.
  local icerik_hash etiket_hash
  icerik_hash=$(image_content_hash)
  etiket_hash=$(image_content_label)
  if [[ "$etiket_hash" != "$icerik_hash" ]]; then
    echo 'Dockerfile/requirements içeriği değişti; imaj yeniden derleniyor.'
    build
  fi
  # Eski sürümden kalan imajları sessizce kullanma. Paket/model eksikse derle.
  if ! "${DOCKER[@]}" run --rm --entrypoint python "$IMAGE" -c \
    'import nltk, spacy, fastembed, xx_sent_ud_sm, bm25s, tiktoken, ctranslate2, sentencepiece, tkinterweb, cohere, mistune, zeyrek, tkinterdnd2, os, hashlib; assert hasattr(cohere,"ClientV2") and callable(getattr(cohere.ClientV2,"chat_stream",None)); assert spacy.__version__.startswith("3.8."); assert os.environ.get("HOME") == "/data/user"; p=os.path.join(os.environ["TIKTOKEN_CACHE_DIR"], "9b5ad71b2ce5302211f9c61530b329a4922fc6a4"); assert hashlib.sha256(open(p, "rb").read()).hexdigest()=="223921b76ee99bde995b7ff738513eef100fb51d18c93597a113bcffe865b2a7"; b=os.environ.get("PDFCHAT_BUNDLED_NLTK_DATA",""); assert b and os.path.isfile(b+"/tokenizers/punkt_tab/turkish/ortho_context.tab") and os.path.isfile(b+"/corpora/stopwords/turkish"); m=os.environ.get("PDFCHAT_BUNDLED_FASTEMBED",""); assert m and all(os.path.isfile(os.path.join(m,n)) and os.path.getsize(os.path.join(m,n))==s for n,s in [("config.json",673),("special_tokens_map.json",964),("tokenizer_config.json",1416),("tokenizer.json",17083009),("model_optimized.onnx",235052644)])' >/dev/null 2>&1; then
    echo 'Docker imajında gereken paketler yok veya uyumsuz; imaj yeniden derleniyor.'
    build
    "${DOCKER[@]}" run --rm --entrypoint python "$IMAGE" -c \
      'import nltk, spacy, fastembed, xx_sent_ud_sm, bm25s, tiktoken, ctranslate2, sentencepiece, tkinterweb, cohere, mistune, zeyrek, tkinterdnd2, os, hashlib; assert hasattr(cohere,"ClientV2") and callable(getattr(cohere.ClientV2,"chat_stream",None)); assert spacy.__version__.startswith("3.8."); assert os.environ.get("HOME") == "/data/user"; p=os.path.join(os.environ["TIKTOKEN_CACHE_DIR"], "9b5ad71b2ce5302211f9c61530b329a4922fc6a4"); assert hashlib.sha256(open(p, "rb").read()).hexdigest()=="223921b76ee99bde995b7ff738513eef100fb51d18c93597a113bcffe865b2a7"; b=os.environ.get("PDFCHAT_BUNDLED_NLTK_DATA",""); assert b and os.path.isfile(b+"/tokenizers/punkt_tab/turkish/ortho_context.tab") and os.path.isfile(b+"/corpora/stopwords/turkish"); m=os.environ.get("PDFCHAT_BUNDLED_FASTEMBED",""); assert m and all(os.path.isfile(os.path.join(m,n)) and os.path.getsize(os.path.join(m,n))==s for n,s in [("config.json",673),("special_tokens_map.json",964),("tokenizer_config.json",1416),("tokenizer.json",17083009),("model_optimized.onnx",235052644)])'
  fi
  # Kullanıcı OCR içeren imaj istediğinde önceden var olan temel imajı da
  # kontrol et; aksi halde --run eski OCR'sız imajı sessizce kullanabilir.
  if [[ "${INSTALL_OPTIONAL:-0}" == 1 ]]; then
    if ! "${DOCKER[@]}" run --rm --entrypoint python "$IMAGE" -c \
      'import pytesseract, pypdfium2, pymupdf4llm, shutil; assert shutil.which("tesseract"); assert {"tur","eng"} <= set(pytesseract.get_languages())' >/dev/null 2>&1; then
      echo 'İsteğe bağlı PDF/OCR paketleri, araçları veya dil verileri eksik; imaj yeniden derleniyor.'
      build
      "${DOCKER[@]}" run --rm --entrypoint python "$IMAGE" -c \
        'import pytesseract, pypdfium2, pymupdf4llm, shutil; assert shutil.which("tesseract"); assert {"tur","eng"} <= set(pytesseract.get_languages())'
    fi
  fi
}
build() {
  local model_dir="${MODEL_CACHE:-$DATA_ROOT/system/models/fastembed-pinned}" stage="$ROOT/.fastembed-build" file
  local -a model_mounts=(-v "$DATA_ROOT:/data")
  local -a model_args=(--dir /data/system/models/fastembed-pinned)
  echo '══ Pinlenmiş FastEmbed modeli indiriliyor/doğrulanıyor ══'
  echo "Kalıcı klasör: $model_dir (kesilen indirme sonraki çalışmada devam eder)."
  mkdir -p "$model_dir"
  if [[ -n "$MODEL_CACHE" ]]; then
    model_mounts+=(-v "$model_dir:/model-cache")
    model_args=(--dir /model-cache)
  fi
  "${DOCKER[@]}" run --rm --user "$(id -u):$(id -g)" --entrypoint python \
    -v "$ROOT/scripts/install_fastembed_model.py:/pdfchat-install-model.py:ro" "${model_mounts[@]}" \
    python:3.12-slim-bookworm /pdfchat-install-model.py "${model_args[@]}" --legacy-cache /data/system/fastembed
  [[ ! -e "$stage" && ! -L "$stage" ]] || { echo "Geçici derleme alanı zaten var: $stage" >&2; return 1; }
  mkdir "$stage"
  trap 'rm -rf -- "$ROOT/.fastembed-build"' EXIT
  for file in config.json special_tokens_map.json tokenizer_config.json tokenizer.json model_optimized.onnx; do
    cp -l -- "$model_dir/$file" "$stage/$file" 2>/dev/null || cp -- "$model_dir/$file" "$stage/$file"
  done
  echo '══ Docker imajı derleniyor (FastEmbed yerleşik) ══'
  local -a cache_args=()
  image_exists && cache_args=(--cache-from "$IMAGE")
  "${DOCKER[@]}" build --build-arg "BUILDKIT_INLINE_CACHE=1" \
    --build-arg "INSTALL_OPTIONAL=${INSTALL_OPTIONAL:-0}" "${cache_args[@]}" \
    --label "org.pdfchat.content-hash=$(image_content_hash)" -t "$IMAGE" .
  rm -rf -- "$stage"
  trap - EXIT
}
test_all() {
  # Boş test klasörünü 5 dakikalık imaj derlemesinden ÖNCE yakala (fail-fast).
  local -a _on_denetim=("$ROOT"/tests/test_*.py)
  [[ -f "${_on_denetim[0]}" ]] || { echo 'HATA: tests/test_*.py bulunamadı.' >&2; return 1; }
  # aday-50: paket-bütünlüğü — bayat/ekstra dosya, 5 dakikalık imaj derlemesi
  # ÖNCE temiz-çıkarım talimatıyla yakalanır (zincir-6 üçüncü koşum dersi).
  echo '══ Paket-bütünlüğü (MANIFEST.sha256) ══'
  python3 "$ROOT/scripts/paket_dogrula.py" "$ROOT" || return 1
  ensure_image
  # Testler /app kökünden betik ve yapılandırma dosyalarını da okur.
  # Eski imajdaki dosyaları güncel testlerle karıştırma.
  # aday-110: TÜM proje-kökü tek-mount (ro) — manifest↔/app-paritesi ARTIK
  # YAPISAL. Geçmiş: aday-106'da kalemi-kalem-mount (9+10 öge) yetmedi;
  # kullanıcı 2. koşumu yine 9×EKSİK verdi (legacy/*, .dockerignore,
  # .gitignore, ruff.toml manifest'te vardı ama hibrit-/app'te yoktu).
  # Tek-kök-mount: /app birebir workspace; testler daima tam-ağacı görür.
  local test_mounts=(
    -v "$ROOT:/app:ro" -v "$DATA_ROOT:/data"
  )
  # GUI aşamasının kapsamı seçilmiş birkaç dosyayla sınırlı kalmasın.
  # Dosyaları gruplamak bağımsız pytest süreçleriyle bellek birikimini sınırlar.
  local -a test_files=("$ROOT"/tests/test_*.py) gui_group=()
  local file start count=${#test_files[@]}
  echo '══ Otomatik testler (ekransız; GUI testleri atlanır) ══'
  "${DOCKER[@]}" run --rm --user "$(id -u):$(id -g)" \
    -e PDFCHAT_AUTO_DOWNLOAD=0 "${test_mounts[@]}" \
    "$IMAGE" python -m pytest -q -p no:cacheprovider /app/tests
  echo '══ Tüm test dosyaları Xvfb ile tekrar çalıştırılıyor (masaüstünde pencere açılmaz) ══'
  # xvfb-run container PID 1 olduğunda Xvfb'nin hazır sinyalini alamayıp
  # wait üzerinde sonsuza kadar bekleyebilir. Docker init PID 1 olsun.
  for ((start=0; start<count; start+=29)); do
    gui_group=()
    for file in "${test_files[@]:start:29}"; do
      gui_group+=("/app/tests/${file##*/}")
    done
    echo "Xvfb grubu: $((start + 1))–$((start + ${#gui_group[@]})) / $count dosya"
    "${DOCKER[@]}" run --rm --init --user "$(id -u):$(id -g)" \
      -e PDFCHAT_AUTO_DOWNLOAD=0 "${test_mounts[@]}" \
      "$IMAGE" xvfb-run -a python -m pytest -q -p no:cacheprovider "${gui_group[@]}"
  done
}
ensure_ceviri_paketleri() {
  # Ölümcül değil: ağ yoksa/indirme düşerse GUI yine açılır; eksik pakette
  # uygulama ilk çeviri isteğinde tek onay penceresi açar (politika aynı).
  echo '══ Pinlenmiş çeviri paketleri (Argos) data klasörüne hazırlanıyor ══'
  if ! "${DOCKER[@]}" run --rm --user "$(id -u):$(id -g)" \
      -e PDFCHAT_SYSTEM_DIR=/data/system \
      -v "$ROOT/src:/app/src:ro" -v "$ROOT/scripts:/app/scripts:ro" -v "$DATA_ROOT:/data" \
      "$IMAGE" python /app/scripts/install_translate_paketleri.py; then
    echo 'UYARI: Çeviri paketleri şimdi hazırlanamadı; ilk çeviri isteğinde uygulama tek kez sorar.' >&2
  fi
}
models() {
  ensure_image
  echo '══ Dil ve arama modelleri Docker içinde hazırlanıyor ══'
  echo "Kalıcılık: $DATA_ROOT/system (internet ve yeterli boş disk alanı gerekir)."
  "${DOCKER[@]}" run --rm --user "$(id -u):$(id -g)" \
    -e "HF_HUB_DISABLE_XET=${HF_HUB_DISABLE_XET:-1}" \
    -v "$ROOT/src:/app/src:ro" -v "$DATA_ROOT:/data" \
    "$IMAGE" python /app/src/pdfchat_models.py
  ensure_ceviri_paketleri
}
# aday-100: Windows-EXE — AppImage-gibi-Docker-yolu (kullanıcı-kararı:
# "Actions/PS1 yok, Docker ile oluşturulacak"). İmaj: Dockerfile.exe
# (wine + Windows-Python-3.12.8 + PyInstaller; cross-compile-YOK-gerçeği
# wine-içinde-Windows-Python-ile-çözülür — aday-100-kanıtlı-pipeline).
# aday-114: builder-imaj-stampı — eski-imaj-tuzası-kapatıldı. Önceden builder
# imajı SADECE etiket-yoksa-kuruluyordu → Dockerfile-değişikliği (örn. aday-113
# libc6-dev) mevcut-etiketli-imaja-ASLA-yansımadı; kullanıcı-logu-1'de aynı
# limits.h-FATAL yeniden-üretildi. Şimdi: Dockerfile-sha256'sı stamp-ile
# uyuşmazsa (veya imaj/stamp-yoksa) rebuild; stamp SADECE başarılı-buildden
# sonra-yazılır → yarıda-kalan-build-sonraki-koşumda-tekrar-dener.
builder_imaji() {
  local image="$1" dockerfile="$2" stamp="$3" kurulum_adi="$4" hash mevcut
  hash=$(sha256sum "$dockerfile" | awk '{print $1}')
  mevcut=$(cat "$stamp" 2>/dev/null || true)
  if [[ "$mevcut" != "$hash" ]] \
     || ! "${DOCKER[@]}" image inspect "$image" >/dev/null 2>&1; then
    echo "══ $kurulum_adi kuruluyor ══"
    "${DOCKER[@]}" build -f "$dockerfile" -t "$image" .
    mkdir -p "$(dirname "$stamp")"
    printf '%s\n' "$hash" > "$stamp"
  fi
}

# aday-101: Linux çalıştırılabilir (Nuitka-standalone) — Docker-yolu
# (kullanıcı-kararı: "linux makinede çalıştırılabilir dosya ... Docker ile";
# NK-SMOKE-kanıtlı-pipeline — aday-97; Dockerfile.nuitka). Çıktı:
# dist/nuitka/pdf-chat-nuitka.dist/pdf-chat-nuitka
nuitka_derle() {
  check_docker
  local nk_image="pdf-chat-nuitka-builder:dev"
  builder_imaji "$nk_image" Dockerfile.nuitka "$ROOT/dist/.builder-stamp/nuitka.sha256" \
    "Nuitka-derleme imajı (gcc + nuitka + tk)"
  echo "══ Linux çalıştırılabilir derleniyor (Nuitka standalone) ══"
  "${DOCKER[@]}" run --rm \
    -u "$(id -u):$(id -g)" \
    -v "$ROOT:/proje" -w /proje \
    -e HOME=/tmp \
    "$nk_image"
  local exe="$ROOT/dist/nuitka/pdf-chat-nuitka.dist/pdf-chat-nuitka"
  [[ -x "$exe" ]] \
    && echo "══ Hazır: dist/nuitka/pdf-chat-nuitka.dist/pdf-chat-nuitka ══" \
    || { echo "Nuitka-derlemesi-üretilemedi — Dockerfile.nuitka-log'una bakın." >&2; return 1; }
}

meta_guncelle() {
  # Derlenen paketlerin gömülü BUILD-COMMIT'lerini dogrulama/derleme-meta.toml'e eşle,
  # ardından tazelik kapısını --strict ile koş: drift varsa derleme başarısız olur.
  # CI paket derlemesi bu adımı PDFCHAT_META_GUNCELLE=0 ile atlar; iki paket
  # ayrı işlerde derlenir ve depoda meta güncellemesi yapılmaz.
  if [[ "${PDFCHAT_META_GUNCELLE:-1}" == 0 ]]; then
    echo 'meta_guncelle atlandı (PDFCHAT_META_GUNCELLE=0).'
    return 0
  fi
  if command -v python3 >/dev/null 2>&1; then
    python3 "$ROOT/scripts/derleme_meta_guncelle.py" --repo "$ROOT" \
      || echo "UYARI: derleme-meta.toml güncellenemedi; tazelik kapısı yine de koşuyor." >&2
    python3 "$ROOT/scripts/artefakt_tazelik.py" --repo "$ROOT" --strict
  fi
}

exe_derle() {
  check_docker
  if [[ ! -d "$ROOT/build/py-site" ]]; then
    echo 'HATA: build/py-site eksik. Önce şu komutu çalıştırın: bash scripts/exe_site_hazirla.sh' >&2
    return 1
  fi
  local exe_image="pdf-chat-exe-builder:dev"
  builder_imaji "$exe_image" Dockerfile.exe "$ROOT/dist/.builder-stamp/exe.sha256" \
    "EXE-derleme imajı (wine + Windows Python)"
  echo "══ Windows EXE derleniyor (wine + PyInstaller) ══"
  "${DOCKER[@]}" run --rm \
    -u "$(id -u):$(id -g)" \
    -v "$ROOT:/proje" -w /proje \
    -e HOME=/tmp \
    -e "PDFCHAT_BUILD_COMMIT=${PDFCHAT_BUILD_COMMIT:-$(git -C "$ROOT" rev-parse --short=7 HEAD 2>/dev/null || true)}" \
    "$exe_image"     wine 'C:\Python312\python.exe' -m PyInstaller --clean -y --noconfirm \
      scripts/pdfchat_exe.spec
  [[ -f "$ROOT/dist/pdfchat_exe/pdf-chat.exe" ]] \
    && echo "══ EXE hazır: dist/pdfchat_exe/pdf-chat.exe (+ _internal) ══" \
    || { echo "EXE-üretilemedi — Dockerfile.exe-log'una bakın." >&2; return 1; }
  meta_guncelle
}

mingw_derle() {
  check_docker
  local mw_image="pdf-chat-mingw-builder:dev"
  builder_imaji "$mw_image" Dockerfile.mingw "$ROOT/dist/.builder-stamp/mingw.sha256" \
    "mingw-w64 derleme imajı"
  echo "══ C/C++ yardımcıları Windows .exe derleniyor (mingw-w64) ══"
  "${DOCKER[@]}" run --rm \
    -u "$(id -u):$(id -g)" \
    -v "$ROOT:/proje" -w /proje \
    "$mw_image"
  ls "$ROOT"/dist/mingw/*.exe >/dev/null 2>&1 \
    && echo "══ Hazır: dist/mingw/*.exe ══" \
    || { echo "mingw-derlemesi üretilemedi — Dockerfile.mingw-log'una bakın." >&2; return 1; }
}

appimage() {
  ensure_image
  # Aday 16: yarıda kalan koşumların derleme alanları diski doldurur; üretim
  # öncesi temizle ve dist diskinde en az 5 GB boşluk iste (AppDir ~1,5 GB +
  # AppImage ~0,5 GB + açma-duman alanı ~1,5 GB + oyun payı).
  rm -rf "$ROOT/dist"/.pdf-chat-build.* 2>/dev/null || true
  rm -f "$ROOT/dist"/.pdf-chat-"$VERSION"-*.AppImage 2>/dev/null || true
  local bos_kb
  bos_kb=$(df -Pk "$ROOT/dist" 2>/dev/null | awk 'NR==2{print $4}')
  if [[ -n "$bos_kb" && "$bos_kb" -lt 5242880 ]]; then
    echo "HATA: AppImage üretimi için dist diskinde en az 5 GB boş alan gerekli (mevcut ~$((bos_kb / 1024 / 1024)) GB)." >&2
    echo 'Temizlik önerileri: rm -rf ~/pdf-chat/dist/.pdf-chat-build.* ; eski ~/pdf-chat/dist/*.AppImage kopyaları; docker builder prune' >&2
    return 1
  fi
  mkdir -p "$CACHE_ROOT/appimage"
  echo '══ AppImage Docker içinde üretiliyor ve test ediliyor ══'
  "${DOCKER[@]}" run --rm --init --user "$(id -u):$(id -g)" \
    -e "APP_VERSION=$VERSION" \
    -e "PDFCHAT_BUILD_COMMIT=${PDFCHAT_BUILD_COMMIT:-$(git -C "$ROOT" rev-parse --short=7 HEAD 2>/dev/null || true)}" \
    -v "$ROOT/src:/app/src:ro" -v "$ROOT/scripts:/app/scripts:ro" \
    -v "$ROOT/LICENSE:/app/notices/LICENSE:ro" -v "$ROOT/THIRD_PARTY_NOTICES.md:/app/notices/THIRD_PARTY_NOTICES.md:ro" \
    -v "$DATA_ROOT:/data" -v "$ROOT/dist:/output" \
    -v "$CACHE_ROOT/appimage:/output/.pdf-chat-cache" "$IMAGE" bash /app/scripts/appdir_builder.sh
  echo "Çıktı: $ROOT/dist/pdf-chat-$VERSION-x86_64.AppImage"
  meta_guncelle
}
run_gui() {
  ensure_image
  ensure_ceviri_paketleri
  : "${DISPLAY:?DISPLAY yok. Grafik masaüstünde X11 veya XWayland oturumundan çalıştırın.}"
  [[ "$DISPLAY" == :* || "$DISPLAY" == unix:* ]] || { echo 'Yerel X11/XWayland DISPLAY gerekli.' >&2; exit 1; }
  command -v xauth >/dev/null 2>&1 || { echo 'xauth bulunamadı. Debian: sudo apt install xauth' >&2; exit 1; }
  [[ -d /tmp/.X11-unix ]] || { echo 'X11 soket dizini bulunamadı.' >&2; exit 1; }
  local docs mode authdir authfile cookie
  docs=${PDFCHAT_DOCUMENTS_DIR:-${HOME:?HOME ayarlı olmalı}}
  mode=${PDFCHAT_DOCUMENTS_MODE:-ro}
  [[ "$docs" = /* && -d "$docs" ]] || { echo "Belge dizini mutlak ve mevcut olmalı: $docs" >&2; exit 1; }
  [[ "$docs" != *:* && "$ROOT" != *:* ]] || { echo 'Dizin yolunda : karakteri desteklenmiyor.' >&2; exit 1; }
  [[ "$mode" == ro || "$mode" == rw ]] || { echo 'PDFCHAT_DOCUMENTS_MODE sadece ro veya rw olabilir.' >&2; exit 1; }
  # Sadece mevcut ekrana ait X11 cookie kopyalanır; xhost + kullanılmaz.
  authdir=$(mktemp -d "${TMPDIR:-/tmp}/pdfchat-xauth.XXXXXX")
  authfile="$authdir/Xauthority"
  touch "$authfile"; chmod 600 "$authfile"
  cookie=$(xauth nlist "$DISPLAY" 2>/dev/null || true)
  if [[ -z "$cookie" ]]; then
    rm -rf "$authdir"
    echo "DISPLAY=$DISPLAY için Xauthority kaydı bulunamadı. XAUTHORITY ve masaüstü oturumunu kontrol edin." >&2
    exit 1
  fi
  printf '%s\n' "$cookie" | sed 's/^..../ffff/' | xauth -f "$authfile" nmerge -
  echo "══ Docker uygulama penceresi açılıyor ══"
  echo "Dosya seçici başlangıcı: /documents → $docs ($mode)"
  echo "Yazılabilir çıktı klasörü: /exports → $ROOT/documents"
  echo "Not: Docker uygulaması seçilen klasördeki tüm okunabilir dosyaları görebilir."
  # Normal çıkışta ve sinyalde yetki dosyasını sil. Yol, trap kurulurken
  # gömülür: set -u altında kabuk çıkışında işlevin yerel değişkeni ölür,
  # '$authdir' genişletmesi "bağlanmamış değişken" hatası verirdi.
  trap "rm -rf '$authdir'" EXIT
  "${DOCKER[@]}" run --rm --hostname "$(hostname)" --user "$(id -u):$(id -g)" \
    --workdir /documents \
    -e DISPLAY -e XAUTHORITY=/tmp/pdfchat-xauth -e "PDFCHAT_AUTO_DOWNLOAD=${PDFCHAT_AUTO_DOWNLOAD:-1}" \
    -e "PDFCHAT_BUILD_COMMIT=${PDFCHAT_BUILD_COMMIT:-$(git -C "$ROOT" rev-parse --short=7 HEAD 2>/dev/null || true)}" \
    -e "PDFCHAT_GROQ_TPM_LIMIT=${PDFCHAT_GROQ_TPM_LIMIT:-8000}" \
    -e "HF_HUB_DISABLE_XET=${HF_HUB_DISABLE_XET:-1}" \
    -e OLLAMA_API_KEY -e PDFCHAT_OLLAMA_BASE_URL -e GROQ_API_KEY -e COHERE_API_KEY \
    -e PDFCHAT_PDF_ENGINE \
    -v "$authfile:/tmp/pdfchat-xauth:ro" -v /tmp/.X11-unix:/tmp/.X11-unix:ro \
    -v "$DATA_ROOT:/data" -v "$docs:/documents:$mode" \
    -v "$ROOT/documents:/exports" -v "$ROOT/src:/app/src:ro" "$IMAGE"
  rm -rf "$authdir"
  trap - EXIT
}
shell_dev() {
  ensure_image
  [[ -t 0 && -t 1 ]] || { echo 'Geliştirme kabuğu için etkileşimli terminal gerekli.' >&2; exit 1; }
  "${DOCKER[@]}" run --rm -it --user "$(id -u):$(id -g)" \
    -v "$DATA_ROOT:/data" -v "$ROOT/src:/app/src" -v "$ROOT/tests:/app/tests" "$IMAGE" bash
}
oturum_arac() {
  ensure_image
  local eylem="$1"; shift
  "${DOCKER[@]}" run --rm --user "$(id -u):$(id -g)" \
    -v "$DATA_ROOT:/data" -v "$ROOT/src:/app/src:ro" "$IMAGE" \
    python /app/src/pdf_chat_app_v44.py "$eylem" "$@"
}
run_all() { build; test_all; appimage; }

case "${1:-}" in
  --help|-h) help ;;
  --build) prepare; build ;;
  --test) prepare; test_all ;;
  --dogrula) python3 "$ROOT/scripts/paket_dogrula.py" "$ROOT" ;;
  --oturum-dogrula|--oturum-onar) prepare; oturum_arac "$@" ;;
  --models) prepare; models ;;
  --appimage) prepare; appimage ;;
  --exe) prepare; exe_derle ;;
  --nuitka) prepare; nuitka_derle ;;
  --mingw) prepare; mingw_derle ;;
  --run) prepare; run_gui ;;
  --shell) prepare; shell_dev ;;
  --all) prepare; run_all ;;
  --all-run) prepare; run_all; run_gui ;;
  '')
    [[ -t 0 ]] || { help; exit 1; }
    help
    echo
    echo '1) Tümünü yap: Docker + test + AppImage'
    echo '2) Tümünü yap ve uygulama penceresini aç'
    echo '3) Uygulama penceresini aç'
    echo '4) Yalnızca testler'
    echo '5) Yalnızca AppImage'
  echo '5b) Yalnızca Windows EXE (Docker+wine)'
  echo '5c) Yalnızca Linux çalıştırılabilir (Docker+Nuitka)'
  echo '5d) Yalnızca C/C++ Windows araçları (Docker+mingw-w64)' 
    echo '6) Docker imajını oluştur/güncelle'
    echo '7) Geliştirme kabuğu'
    echo '8) Eksik modelleri Docker içinde indir/doğrula'
    echo '0) Çıkış'
    read -r -p 'Seçim: ' choice
    case "$choice" in
      1) prepare; run_all ;; 2) prepare; run_all; run_gui ;;
      3) prepare; run_gui ;; 4) prepare; test_all ;; 5) prepare; appimage ;;
      5b) prepare; exe_derle ;; 5c) prepare; nuitka_derle ;; 5d) prepare; mingw_derle ;;
      6) prepare; build ;; 7) prepare; shell_dev ;; 8) prepare; models ;; 0) exit 0 ;;
      *) echo 'Geçersiz seçim.' >&2; exit 1 ;;
    esac ;;
  *) help; exit 1 ;;
esac
