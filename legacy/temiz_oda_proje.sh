#!/usr/bin/env bash
# ══════════════════════════════════════════════════════════════════════════════
#  PDF CHAT -- TEMIZ ODA v3.9.7
# ══════════════════════════════════════════════════════════════════════════════
#
#  v3.9.6 -> v3.9.7 Degisiklikler:
#    - --fresh moduna [6/6] APPIMAGE adimi eklendi
#      * Docker build bittikten ve uygulama calistiktan sonra, ayni imaj
#        kullanilarak stand-alone AppImage uretilir
#      * AppImage icine Python + tum pip paketleri + sistem kutuphaneleri
#        (libX11, libfreetype, fontconfig, harfbuzz, pango, cairo, ...)
#        + fontlar + NLTK/SpaCy/FastEmbed modelleri gomulur
#      * Host'ta Docker gerektirmez (sadece build icin gerekir)
#      * Cikti: dist/pdf-chat-gui-<version>-x86_64.AppImage
#    - Teknik not: AppImage SADECE Linux icindir (formatin dogasi).
#      Windows/macOS icin PyInstaller + her platformda ayri build gerekir.
#
#  v3.9.5 -> v3.9.6 Degisiklikler:
#    - PDF/UA sistem araçları KALDIRILDI (saf Python ilkesine dönüş)
#      * tesseract-ocr, ghostscript, qpdf artık kurulmuyor
#      * ocrmypdf/pikepdf/pypdf requirements.txt'ten kaldırıldı
#    - Yeni yaklaşım: Hibrit Format (Pydantic Document modeli + TOML cache)
#      * pymupdf4llm markdown → Pydantic Document → TOML cache
#      * LLM context için markdown (düşük token)
#    - pydantic + rtoml requirements.txt'e eklendi
#
#  v3.9.4 -> v3.9.5 Degisiklikler:
#    - PDF/UA desteği için sistem araçları eklendi (Faz 6) — GERİ ALINDI
#
#  v3.9.3 -> v3.9.4 Degisiklikler:
#    - FONTCONFIG_FILE env var KALDIRILDI (fontconfig'i kirletiyordu)
#    - local.conf icine cachedir ve conf.d include eklendi
#    - Xft rendering dogrulama eklendi (entrypoint)
#    - Font debug ciktisi eklendi (ilk calistirmada gorulur)
#    - --fresh derleme onerisi eklendi (Dockerfile degisikligi icin)
#
#  Kullanim:
#    ./temiz_oda_proje.sh              # Onbellekli derleme + calistir
#    ./temiz_oda_proje.sh --fresh      # Onbelleksiz tam derleme + calistir + AppImage
#    ./temiz_oda_proje.sh --appimage   # Sadece AppImage uret (imaj hazirsa)
# ══════════════════════════════════════════════════════════════════════════════

set -euo pipefail

# ── Komut Satiri Secenekleri ──
# A12 fix: Katmanli build stratejisi
#   (default)  → Sadece COPY src/ layer'i yenilenir (~5 saniye)
#   --fresh    → Tüm cache atlanır, tam yeniden derleme (~80 dakika) + AppImage
#   --update-base → Sistem katmanlarını günceller (apt, pip, modeller) (~70 dakika)
#   --rebuild-app → pip install + modeller hariç, app katmanlarını yeniden (~10 dakika)
#   --appimage → Sadece AppImage üret (imaj hazır olduğunda, build adımlarını atlar)
NO_CACHE=""
BUILD_MODE="incremental"
APPIMAGE_ONLY="false"
if [[ "${1:-}" == "--fresh" || "${1:-}" == "--no-cache" ]]; then
    NO_CACHE="--no-cache"
    BUILD_MODE="fresh"
    echo "🔄 --fresh: Docker onbellegi atlanarak tam yeniden derleme yapilacak (~80 dk) + AppImage"
elif [[ "${1:-}" == "--update-base" ]]; then
    NO_CACHE="--no-cache"
    BUILD_MODE="update-base"
    echo "🔄 --update-base: Sistem katmanlari (apt, pip, modeller) guncelleniyor (~70 dk)"
elif [[ "${1:-}" == "--rebuild-app" ]]; then
    BUILD_MODE="rebuild-app"
    echo "🔄 --rebuild-app: pip install + modeller hariç app katmanları yeniden (~10 dk)"
elif [[ "${1:-}" == "--appimage" ]]; then
    APPIMAGE_ONLY="true"
    BUILD_MODE="appimage-only"
    echo "📦 --appimage: Sadece AppImage üretilecek (Docker imajı hazır olmalı)"
else
    echo "⚡ Hızlı mod: Sadece kod değişiklikleri (~5 saniye)"
    echo "   --fresh       : Tam yeniden derleme + AppImage"
    echo "   --update-base : Sistem + pip + modeller güncelleme"
    echo "   --rebuild-app : App katmanları (requirements hariç) yeniden"
    echo "   --appimage    : Sadece AppImage üret (imaj hazırsa)"
fi

# ── Degisken Tanimlamalari ──
IMAJ_ADI="pdf-chat-gui-temiz-oda"
KONTEYNER_ADI="pdf-chat-gui-run"
DOCKERFILE_GECICI=".Dockerfile.temizoda"

# ── Klasor Yapisi ──
PROJE_ROOT="/home/elma/.config/pdf-chat"
VERI_DIZINI="$PROJE_ROOT/data"
ESKI_MODEL_DIZINI="$PROJE_ROOT/models"

# ══════════════════════════════════════════════════════════════════════════════
#  [1/5] SISTEM VE DIZIN KONTROLLERI
# ══════════════════════════════════════════════════════════════════════════════
echo "🔍 [1/5] Sistem ve dizin kontrolleri yapiliyor..."

if [ ! -d "src" ] || [ ! -f "requirements.txt" ]; then
    echo "❌ Hata: 'src' dizini veya 'requirements.txt' bulunamadi!"
    exit 1
fi

# Ana dosyayı bul (hem normal hem --appimage modunda gerekli)
ANA_DOSYA=$(find src -maxdepth 1 \( -name "pdf_chat_app-*.py" -o -name "pdf_chat_app_*.py" \) -exec basename {} \; | sort -V | tail -n 1)
if [ -z "$ANA_DOSYA" ]; then
    echo "❌ Hata: 'src/' altında geçerli uygulama dosyası bulunamadı!"
    exit 1
fi
echo "🎯 Ana uygulama dosyası: src/$ANA_DOSYA"

# ── --appimage modunda: Docker komutunu hazırla, [2/5]-[5/5] atlanacak ──
# build_appimage fonksiyonu aşağıda (satır ~795) tanımlı. Bash'de fonksiyonlar
# runtime'da lookup edilir, yani çağrıldığı anda tanımlı olmalılar. --appimage
# modunda [2/5]-[5/5] arası kod bir `if` guard ile atlanır ve build_appimage
# çağrısı script'in en sonunda yapılır (fonksiyon tanımından sonra).
if [ "$APPIMAGE_ONLY" = "true" ]; then
    echo "📦 --appimage modu: build adımları atlanacak, direkt AppImage üretim"

    # Docker komutunu hazırla (sudo gerekiyorsa)
    DOCKER_CMD="docker"
    if ! docker ps >/dev/null 2>&1; then
        DOCKER_CMD="sudo docker"
        sudo -v
    fi
fi

# ── Eski verileri yeni konuma tasi ──
if [ -d "$ESKI_MODEL_DIZINI/fastembed" ] && [ -n "$(ls -A "$ESKI_MODEL_DIZINI/fastembed" 2>/dev/null)" ]; then
    echo "📦 Eski FastEmbed verisi tasinıyor..."
    mkdir -p "$VERI_DIZINI/system/fastembed"
    cp -rn "$ESKI_MODEL_DIZINI/fastembed/"* "$VERI_DIZINI/system/fastembed/" 2>/dev/null || true
fi

if [ -d "$ESKI_MODEL_DIZINI" ]; then
    for gguf_file in "$ESKI_MODEL_DIZINI"/*.gguf; do
        if [ -f "$gguf_file" ]; then
            gguf_basename=$(basename "$gguf_file")
            if [ ! -f "$VERI_DIZINI/system/models/$gguf_basename" ]; then
                echo "📦 GGUF model tasinıyor: $gguf_basename"
                mkdir -p "$VERI_DIZINI/system/models"
                cp -n "$gguf_file" "$VERI_DIZINI/system/models/" 2>/dev/null || true
            fi
        fi
    done
fi

# Sistem veri dizinleri olustur
mkdir -p "$VERI_DIZINI/user/sessions" \
         "$VERI_DIZINI/user/logs" \
         "$VERI_DIZINI/user/cache" \
         "$VERI_DIZINI/user/pdf" \
         "$VERI_DIZINI/system/nltk_data" \
         "$VERI_DIZINI/system/spacy" \
         "$VERI_DIZINI/system/fastembed" \
         "$VERI_DIZINI/system/models" \
         "$VERI_DIZINI/system/fonts"
chmod -R 777 "$PROJE_ROOT"

echo "📁 Veri kökü:     $VERI_DIZINI/"
echo "📁 Kullanıcı:     $VERI_DIZINI/user/"
echo "📁 Sistem:        $VERI_DIZINI/system/"
echo "📁 GGUF modeller: $VERI_DIZINI/system/models/"
echo "📁 Özel fontlar:  $VERI_DIZINI/system/fonts/"

# ── Host'tan özel font kopyalama ──
_USER_FONTS_DIR="$HOME/.fonts"
_USER_FONTS_DIR2="$HOME/.local/share/fonts"
_COPIED_COUNT=0

for _fdir in "$_USER_FONTS_DIR" "$_USER_FONTS_DIR2"; do
    if [ -d "$_fdir" ]; then
        for _font_file in "$_fdir"/*.ttf "$_fdir"/*.otf "$_fdir"/**/*.ttf "$_fdir"/**/*.otf; do
            if [ -f "$_font_file" ]; then
                _font_basename=$(basename "$_font_file")
                if [ ! -f "$VERI_DIZINI/system/fonts/$_font_basename" ]; then
                    cp -n "$_font_file" "$VERI_DIZINI/system/fonts/" 2>/dev/null || true
                    _COPIED_COUNT=$((_COPIED_COUNT + 1))
                fi
            fi
        done
    fi
done

if [ "$_COPIED_COUNT" -gt 0 ]; then
    echo "🔤 $_COPIED_COUNT kullanıcı fontu kopyalandi → data/system/fonts/"
fi

# ── Önceden yüklenen verileri tespit et ──
echo ""
echo "📊 Önceden yüklenen veriler:"

NLTK_STATUS="❌ Yok"
[ -d "$VERI_DIZINI/system/nltk_data/tokenizers/punkt_tab" ] && NLTK_STATUS="✅ Yüklü"
echo "   NLTK punkt_tab:  $NLTK_STATUS"

SPACY_STATUS="❌ Yok"
[ -f "$VERI_DIZINI/system/spacy/xx_sent_ud_sm/meta.json" ] && SPACY_STATUS="✅ Yüklü"
echo "   SpaCy model:     $SPACY_STATUS"

FASTEMBED_STATUS="❌ Yok"
if find "$VERI_DIZINI/system/fastembed/models" -name "*.onnx" -print -quit 2>/dev/null | grep -q .; then
    FASTEMBED_STATUS="✅ Yüklü"
elif find "$VERI_DIZINI/system/fastembed" -path "*/snapshots/*/*.onnx" -print -quit 2>/dev/null | grep -q .; then
    FASTEMBED_STATUS="✅ Yüklü (HF cache)"
fi
echo "   FastEmbed ONNX:  $FASTEMBED_STATUS"

GGUF_STATUS="❌ Yok"
gguf_count=$(find "$VERI_DIZINI/system/models" -name "*.gguf" 2>/dev/null | wc -l)
[ "$gguf_count" -gt 0 ] && GGUF_STATUS="✅ $gguf_count dosya"
echo "   GGUF modeller:   $GGUF_STATUS"

FONT_COUNT=$(find "$VERI_DIZINI/system/fonts" \( -name "*.ttf" -o -name "*.otf" \) 2>/dev/null | wc -l)
echo "   Özel fontlar:    ✅ $FONT_COUNT dosya (volume)"
echo ""

# ── Docker ve Grafik Arac Kontrolleri ──
if ! command -v docker &> /dev/null; then
    echo "🐳 Docker kuruluyor..."
    if command -v apt-get &> /dev/null; then
        sudo apt-get update && sudo apt-get install -y docker.io docker-buildx
    elif command -v pacman &> /dev/null; then
        sudo pacman -S --noconfirm docker docker-buildx
    elif command -v dnf &> /dev/null; then
        sudo dnf install -y docker docker-buildx
    else
        echo "❌ Desteklenmeyen paket yöneticisi. Docker'ı manuel kurun."
        exit 1
    fi
fi

if ! command -v xhost &> /dev/null; then
    echo "🖥️  xhost kuruluyor..."
    if command -v apt-get &> /dev/null; then
        sudo apt-get install -y x11-xserver-utils
    elif command -v pacman &> /dev/null; then
        sudo pacman -S --noconfirm xorg-xhost
    elif command -v dnf &> /dev/null; then
        sudo dnf install -y xorg-x11-xauth
    else
        echo "⚠️  xhost kurulamadı — manuel kurulum gerekebilir"
    fi
fi

if ! systemctl is-active --quiet docker; then
    echo "🐳 Docker baslatiliyor..."
    sudo systemctl enable --now docker.socket
    sudo systemctl start docker.service
    sleep 2
fi

DOCKER_CMD="docker"
if ! docker ps >/dev/null 2>&1; then
    echo "⚠️  Docker soketine normal kullaniciyla erisilemedi. Sudo moduna geciliyor..."
    DOCKER_CMD="sudo docker"
    sudo -v
fi

# ── Ana uygulama dosyasini bul ──
ANA_DOSYA=$(find src -maxdepth 1 \( -name "pdf_chat_app-*.py" -o -name "pdf_chat_app_*.py" \) -exec basename {} \; | sort -V | tail -n 1)
if [ -z "$ANA_DOSYA" ]; then
    echo "❌ Hata: 'src/' altinda geçerli uygulama dosyasi bulunamadi!"
    exit 1
fi
echo "🎯 Ana uygulama dosyasi: src/$ANA_DOSYA"

# ══════════════════════════════════════════════════════════════════════════════
#  DPI HESAPLAMA
# ══════════════════════════════════════════════════════════════════════════════
echo "⚙️  Ekran çözünürlügü ve DPI hesaplaniyor..."

REAL_DPI=""
_xrdb_dpi=$(xrdb -query 2>/dev/null | grep -i "Xft.dpi" | awk '{print $2}') || true
if [ -n "$_xrdb_dpi" ]; then
    REAL_DPI="$_xrdb_dpi"
    echo "   xrdb Xft.dpi: $REAL_DPI"
fi

if [ -z "$REAL_DPI" ]; then
    _xdpy_dpi=$(xdpyinfo 2>/dev/null | grep -i "resolution" | head -1 | grep -oE '[0-9]+' | head -1) || true
    if [ -n "$_xdpy_dpi" ]; then
        REAL_DPI="$_xdpy_dpi"
        echo "   xdpyinfo DPI: $REAL_DPI"
    fi
fi

if [ -z "$REAL_DPI" ]; then
    _xrandr_out=$(xrandr 2>/dev/null | grep " connected" | head -1) || true
    if [ -n "$_xrandr_out" ]; then
        _phys_mm=$(echo "$_xrandr_out" | grep -oE '[0-9]+mm' | head -1 | grep -oE '[0-9]+') || true
        _res_w=$(echo "$_xrandr_out" | grep -oE '[0-9]+x[0-9]+' | head -1 | cut -d'x' -f1) || true
        if [ -n "$_phys_mm" ] && [ -n "$_res_w" ] && [ "$_phys_mm" -gt 0 ] 2>/dev/null; then
            REAL_DPI=$(echo "scale=0; $_res_w * 254 / $_phys_mm / 10" | bc 2>/dev/null) || true
            echo "   xrandr fiziksel DPI: $REAL_DPI"
        fi
    fi
fi

if [ -z "$REAL_DPI" ]; then REAL_DPI="96"; fi

_KDE_SCALE_FACTOR=""
if command -v kreadconfig6 &> /dev/null; then
    _KDE_SCALE_FACTOR=$(kreadconfig6 --group KScreen --key ScaleFactor 2>/dev/null) || true
elif command -v kreadconfig5 &> /dev/null; then
    _KDE_SCALE_FACTOR=$(kreadconfig5 --group KScreen --key ScaleFactor 2>/dev/null) || true
fi

GDK_SCALE_VAL="1"
SCALE_FACTOR=$(echo "scale=2; $REAL_DPI / 96" | bc 2>/dev/null) || SCALE_FACTOR="1.0"
if [ -z "$SCALE_FACTOR" ]; then SCALE_FACTOR="1.0"; fi

if [ -n "$_KDE_SCALE_FACTOR" ]; then
    echo "   KDE ölçek çarpani: $_KDE_SCALE_FACTOR"
    _kde_sf=$(echo "$_KDE_SCALE_FACTOR" | bc 2>/dev/null) || _kde_sf="1.0"
    if [ "$REAL_DPI" = "96" ] && [ "$_kde_sf" != "1.0" ] 2>/dev/null; then
        SCALE_FACTOR="$_kde_sf"
        REAL_DPI=$(echo "scale=0; 96 * $_kde_sf" | bc 2>/dev/null) || REAL_DPI="96"
        echo "   KDE ölçek çarpani uygulandi: DPI=$REAL_DPI"
    fi
fi

_sf_low=$(echo "$SCALE_FACTOR < 0.5" | bc 2>/dev/null) || _sf_low="0"
_sf_high=$(echo "$SCALE_FACTOR > 3.0" | bc 2>/dev/null) || _sf_high="0"
[ "$_sf_low" = "1" ] && SCALE_FACTOR="0.5"
[ "$_sf_high" = "1" ] && SCALE_FACTOR="3.0"

_gdk_check=$(echo "$SCALE_FACTOR >= 1.5" | bc 2>/dev/null) || _gdk_check="0"
[ "$_gdk_check" = "1" ] && GDK_SCALE_VAL="2"

TK_DPI="$REAL_DPI"

echo "🖥️  Sonuç: DPI=$REAL_DPI | Scale=${SCALE_FACTOR}x | GDK_SCALE=$GDK_SCALE_VAL | Tkinter DPI=$TK_DPI"

# ══════════════════════════════════════════════════════════════════════════════
#  [2/5] DOCKERFILE
# ══════════════════════════════════════════════════════════════════════════════
# --appimage modunda [2/5]-[5/5] atlanır (imaj zaten hazır olmalı)
if [ "$APPIMAGE_ONLY" != "true" ]; then

echo "📝 [2/5] Dockerfile hazirlaniyor..."

cat << 'DOCKERFILE' > $DOCKERFILE_GECICI
# ══════════════════════════════════════════════════════════════════════════
#  PDF CHAT -- TEMIZ ODA v3.9.6
#  SISTEM BAGIMSIZ: Font, Rendering, Sembol -- Hepsi imaja gomulu
#  v3.9.6: Saf Python ilkesine dönüş — PDF/UA sistem araçları kaldırıldı
# ══════════════════════════════════════════════════════════════════════════

FROM python:3.12-slim

ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONUNBUFFERED=1

ARG APP_MAIN_FILE
ENV RUN_FILE=${APP_MAIN_FILE}

ENV PDFCHAT_DATA_DIR="/app/data/user"
ENV NLTK_DATA="/app/data/system/nltk_data"
ENV FASTEMBED_CACHE_DIR="/app/data/system/fastembed"

# ══════════════════════════════════════════════════════════════════════════
#  SISTEM PAKETLERI
# ══════════════════════════════════════════════════════════════════════════

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    build-essential \
    bc \
    python3-tk \
    tk-dev \
    libx11-6 \
    libxext6 \
    libxrender1 \
    libxtst6 \
    libxi6 \
    libxft2 \
    libfreetype6 \
    fontconfig \
    libfontconfig1 \
    libharfbuzz0b \
    libharfbuzz-icu0 \
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
    libpangoft2-1.0-0 \
    libcairo2 \
    libglib2.0-0 \
    libfribidi0 \
    libgdk-pixbuf-2.0-0 \
    libpng16-16 \
    librsvg2-2 \
    libgtk-3-0 \
    libffi-dev \
    shared-mime-info \
    libssl3 \
    libcurl4 \
    libexpat1 \
    x11-xserver-utils \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

# ══════════════════════════════════════════════════════════════════════════
#  FONT PAKETLERI
# ══════════════════════════════════════════════════════════════════════════

RUN apt-get update && apt-get install -y --no-install-recommends \
    fonts-dejavu-core \
    fonts-dejavu-extra \
    fonts-liberation \
    fonts-noto-color-emoji \
    fonts-freefont-ttf \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

# ══════════════════════════════════════════════════════════════════════════
#  FONTCONFIG YAPILANDIRMASI
#
#  ONEMLI: /etc/fonts/local.conf dosyasi fontconfig tarafindan
#  OTOMATIK olarak /etc/fonts/fonts.conf icinden include edilir.
#  FONTCONFIG_FILE cevre degiskeni KULLANILMIYOR cunku o
#  fonts.conf'unu tamamen degistiriyor ve conf.d/ dizinindeki
#  onemli rendering ayarlarini (antialias, hinting, LCD filtre)
#  atliyor.
#
#  Bu dosya EKLENIR (replace degil) -> varsayilan ayarlar korunur.
# ══════════════════════════════════════════════════════════════════════════

RUN printf '%s\n' \
    '<?xml version="1.0"?>' \
    '<!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd">' \
    '<fontconfig>' \
    '' \
    '  <!-- Kullanici font dizini (volume mount) -->' \
    '  <dir>/app/data/system/fonts</dir>' \
    '' \
    '  <!-- Varsayilan font aileleri -->' \
    '  <alias binding="strong">' \
    '    <family>sans-serif</family>' \
    '    <prefer>' \
    '      <family>DejaVu Sans</family>' \
    '      <family>Liberation Sans</family>' \
    '      <family>FreeSans</family>' \
    '      <family>Noto Color Emoji</family>' \
    '    </prefer>' \
    '  </alias>' \
    '' \
    '  <alias binding="strong">' \
    '    <family>serif</family>' \
    '    <prefer>' \
    '      <family>DejaVu Serif</family>' \
    '      <family>Liberation Serif</family>' \
    '      <family>FreeSerif</family>' \
    '      <family>Noto Color Emoji</family>' \
    '    </prefer>' \
    '  </alias>' \
    '' \
    '  <alias binding="strong">' \
    '    <family>monospace</family>' \
    '    <prefer>' \
    '      <family>DejaVu Sans Mono</family>' \
    '      <family>Liberation Mono</family>' \
    '      <family>FreeMono</family>' \
    '      <family>Noto Color Emoji</family>' \
    '    </prefer>' \
    '  </alias>' \
    '' \
    '  <!-- Emoji font ailesi -->' \
    '  <alias binding="strong">' \
    '    <family>emoji</family>' \
    '    <prefer>' \
    '      <family>Noto Color Emoji</family>' \
    '    </prefer>' \
    '  </alias>' \
    '' \
    '  <!-- Emoji globaladvance kapali -->' \
    '  <match target="font">' \
    '    <test name="family" compare="eq">' \
    '      <string>Noto Color Emoji</string>' \
    '    </test>' \
    '    <edit name="globaladvance" mode="assign">' \
    '      <bool>false</bool>' \
    '    </edit>' \
    '  </match>' \
    '' \
    '  <!-- Emoji spacing: mono (tutarli glyph genisligi) -->' \
    '  <match target="font">' \
    '    <test name="family" compare="eq">' \
    '      <string>Noto Color Emoji</string>' \
    '    </test>' \
    '    <edit name="spacing" mode="assign">' \
    '      <const>mono</const>' \
    '    </edit>' \
    '  </match>' \
    '' \
    '</fontconfig>' \
    > /etc/fonts/local.conf

# ── Font onbellegini olustur ──
# Bu adim onemli: fontconfig cache olmadan her font aramasi
# dizin taramasi yapar -> yavas + potansiyel rendering hatasi
RUN fc-cache -f -v 2>/dev/null && \
    echo "Font onbellegi: $(fc-list | wc -l) font ailesi"

# ══════════════════════════════════════════════════════════════════════════
#  DIZIN YAPISI (777 -- root olmayan kullanici icin)
# ══════════════════════════════════════════════════════════════════════════

RUN mkdir -p /home/elma/.fonts /home/elma/.cache /home/elma/.cache/fontconfig \
    /app/data/user/sessions /app/data/user/logs /app/data/user/cache /app/data/user/pdf \
    /app/data/system/nltk_data /app/data/system/spacy /app/data/system/fastembed \
    /app/data/system/models /app/data/system/fonts \
    /usr/share/fonts/truetype/user-custom \
    /var/cache/fontconfig \
    && chmod -R 777 /home/elma /app /usr/share/fonts/truetype/user-custom /var/cache/fontconfig

WORKDIR /app

COPY requirements.txt ./
RUN pip3 install --upgrade pip setuptools wheel && \
    pip3 install --no-cache-dir --retries 5 --timeout 120 -r requirements.txt

# ══════════════════════════════════════════════════════════════════════════
#  ON YUKLEME
# ══════════════════════════════════════════════════════════════════════════

RUN python3 -m spacy download xx_sent_ud_sm || echo "SpaCy es gecildi"

RUN mkdir -p /app/data/system/spacy && \
    python3 -c "import spacy, shutil, os; src = spacy.util.get_package_path('xx_sent_ud_sm'); dst = '/app/data/system/spacy/xx_sent_ud_sm'; shutil.copytree(src, dst) if os.path.isdir(src) and not os.path.isdir(dst) else None; print(f'SpaCy: {dst}') if os.path.isdir(dst) else None" \
    || echo "SpaCy kopyalama atlandi"

RUN python3 -c "import nltk; nltk.download('punkt_tab', download_dir='/app/data/system/nltk_data')" \
    || echo "NLTK punkt_tab es gecildi"

RUN python3 -c "import nltk; nltk.download('stopwords', download_dir='/app/data/system/nltk_data')" \
    || echo "NLTK stopwords es gecildi"

RUN python3 -c "from fastembed import TextEmbedding; TextEmbedding('sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2', threads=4, cache_dir='/app/data/system/fastembed')" \
    || echo "FastEmbed es gecildi"

# A4 fix: tiktoken cl100k_base encoding dosyasini build sirasinda onceden indir.
# Container offline calistiginda tiktoken.get_encoding('cl100k_base') DNS hatasi veriyor
# (openaipublic.blob.core.windows.net cozulemiyor) ve bu hata except ImportError ile
# yakalanmiyor → ConnectionError → estimate_tokens() patliyordu.
# Cozum: TIKTOKEN_CACHE_DIR'i /app/data/system/tiktoken_cache altina ayarla ve
# build sirasinda encoding dosyasini indir ki runtime'da offline calissin.
RUN mkdir -p /app/data/system/tiktoken_cache && \
    TIKTOKEN_CACHE_DIR=/app/data/system/tiktoken_cache \
    python3 -c "import tiktoken; enc = tiktoken.get_encoding('cl100k_base'); print(f'tiktoken cl100k_base cached: {len(enc.encode(\"test\"))} tokens')" \
    || echo "tiktoken encoding cache atlandi (online gerekir)"

# A9: bge-reranker-v2-m3 INT8 ONNX modelini build sirasinda indir.
RUN mkdir -p /app/data/system/reranker && \
    python3 -c "from huggingface_hub import hf_hub_download; \
import shutil; \
m = hf_hub_download(repo_id='Xenova/bge-reranker-v2-m3', filename='onnx/model_quantized.onnx'); \
shutil.copy(m, '/app/data/system/reranker/model.onnx'); \
t = hf_hub_download(repo_id='Xenova/bge-reranker-v2-m3', filename='tokenizer.json'); \
shutil.copy(t, '/app/data/system/reranker/tokenizer.json'); \
print('Reranker model indirildi: bge-reranker-v2-m3 INT8 ONNX')" \
    || echo "Reranker model atlandi (online gerekir — RRF fallback)"

COPY src/ ./src/

# ══════════════════════════════════════════════════════════════════════════
#  ENTRYPOINT -- POSIX SH UYUMLU (DASH)
# ══════════════════════════════════════════════════════════════════════════

RUN printf '%s\n' \
    '#!/bin/sh' \
    'set -e' \
    '' \
    '# ==============================================' \
    '# FONT SYSTEM INITIALIZATION' \
    '# ==============================================' \
    '' \
    '# 1) Kullanici fontlarini yukle' \
    'if [ -d "/app/data/system/fonts" ]; then' \
    '    _has_fonts=0' \
    '    for _f in /app/data/system/fonts/*.ttf /app/data/system/fonts/*.otf; do' \
    '        if [ -f "$_f" ]; then' \
    '            _has_fonts=1' \
    '            break' \
    '        fi' \
    '    done' \
    '    if [ "$_has_fonts" = "1" ]; then' \
    '        echo "🔤 Kullanici fontlari yukleniyor..."' \
    '        cp /app/data/system/fonts/*.ttf /app/data/system/fonts/*.otf /usr/share/fonts/truetype/user-custom/ 2>/dev/null || true' \
    '        fc-cache -f 2>/dev/null || true' \
    '        echo "✅ Kullanici fontlari yuklendi"' \
    '    fi' \
    'fi' \
    '' \
    '# ==============================================' \
    '# DPI VE XFT AYARLARI' \
    '# ==============================================' \
    '' \
    '# Tkinter Xft.dpi okuyarak font boyutunu hesaplar.' \
    '# Bu ayar Xft tabanli TUM font renderingi etkiler.' \
    '_TK_DPI="${PDFCHAT_TK_DPI:-96}"' \
    'echo "🖥️  Xft.dpi: $_TK_DPI"' \
    'echo "Xft.dpi: $_TK_DPI" | xrdb -merge 2>/dev/null || true' \
    '' \
    '# Xft rendering kalitesi' \
    'echo "Xft.antialias: 1" | xrdb -merge 2>/dev/null || true' \
    'echo "Xft.hinting: 1" | xrdb -merge 2>/dev/null || true' \
    'echo "Xft.hintstyle: hintslight" | xrdb -merge 2>/dev/null || true' \
    'echo "Xft.rgba: rgb" | xrdb -merge 2>/dev/null || true' \
    'echo "Xft.lcdfilter: lcddefault" | xrdb -merge 2>/dev/null || true' \
    '' \
    '# ==============================================' \
    '# FONT DOGRULAMA (debug)' \
    '# ==============================================' \
    '' \
    '_fc_count=$(fc-list 2>/dev/null | wc -l)' \
    'echo "📊 Fontconfig: $_fc_count font ailesi"' \
    '' \
    '_sans=$(fc-match sans-serif 2>/dev/null | cut -d: -f1)' \
    'echo "📊 sans-serif: $_sans"' \
    '' \
    '# A6/A7 fix: serif font dogrulama — weasyprint EPUB→PDF için kritik' \
    '# Eger serif font resolve olmazsa (DejaVuSerif.ttf yerine DejaVuSansMono.ttf dönerse)' \
    '# weasyprint monospace kullanır ve her paragraf 74 karaktere kesilir.' \
    '_serif=$(fc-match serif 2>/dev/null | cut -d: -f1)' \
    'echo "📊 serif:      $_serif"' \
    'case "$_serif" in' \
    '  *DejaVuSerif*|*LiberationSerif*|*FreeSerif*|*NotoSerif*)' \
    '    echo "✅ serif font doğru resolve edildi (A6 fix aktif)"' \
    '    ;;' \
    '  *Mono*|*mono*)' \
    '    echo "❌ serif MONOSPACEe dustu! A6 fix calismayacak"' \
    '    echo "   Cozum: apt-get install fonts-liberation fonts-dejavu-core"' \
    '    ;;' \
    '  *)' \
    '    echo "⚠ serif font durumu belirsiz: $_serif"' \
    '    ;;' \
    'esac' \
    '' \
    '_mono=$(fc-match monospace 2>/dev/null | cut -d: -f1)' \
    'echo "📊 monospace: $_mono"' \
    '' \
    '_emoji=$(fc-match emoji 2>/dev/null | cut -d: -f1)' \
    'echo "📊 emoji: $_emoji"' \
    '' \
    '# Fontconfig conf.d dosyalari yuklendi mi?' \
    '_conf_count=$(ls /etc/fonts/conf.d/*.conf 2>/dev/null | wc -l)' \
    'echo "📊 conf.d kurallari: $_conf_count"' \
    '' \
    '# Xft ayarlari dogrulama' \
    '_xft_dpi=$(xrdb -query 2>/dev/null | grep "Xft.dpi" | awk "{print \$2}")' \
    'echo "📊 Xft.dpi dogrulama: ${_xft_dpi:-YOK}"' \
    '' \
    '# FreeType surumu' \
    '_ft_ver=$(dpkg -l libfreetype6 2>/dev/null | tail -1 | awk "{print \$3}")' \
    'echo "📊 FreeType: $_ft_ver"' \
    '' \
    '# HarfBuzz surumu' \
    '_hb_ver=$(dpkg -l libharfbuzz0b 2>/dev/null | tail -1 | awk "{print \$3}")' \
    'echo "📊 HarfBuzz: $_hb_ver"' \
    '' \
    '# ==============================================' \
    '# VERI KOPYALAMA (volume bos ise)' \
    '# ==============================================' \
    '' \
    'if [ -d "/app/_image_nltk_data" ]; then' \
    '    if [ -z "$(ls -A /app/data/system/nltk_data/tokenizers 2>/dev/null)" ]; then' \
    '        echo "📦 NLTK kopyalaniyor..."' \
    '        cp -r /app/_image_nltk_data/* /app/data/system/nltk_data/ 2>/dev/null || true' \
    '    fi' \
    'fi' \
    '' \
    'if [ -d "/app/_image_spacy" ]; then' \
    '    if [ ! -f "/app/data/system/spacy/xx_sent_ud_sm/meta.json" ]; then' \
    '        echo "📦 SpaCy kopyalaniyor (meta.json kontrolü)..."' \
    '        cp -rf /app/_image_spacy/* /app/data/system/spacy/ 2>/dev/null || true' \
    '    fi' \
    'fi' \
    '' \
    'if [ -d "/app/_image_fastembed" ]; then' \
    '    if [ -z "$(ls -A /app/data/system/fastembed/models 2>/dev/null)" ]; then' \
    '        echo "📦 FastEmbed kopyalaniyor..."' \
    '        cp -r /app/_image_fastembed/* /app/data/system/fastembed/ 2>/dev/null || true' \
    '    fi' \
    'fi' \
    '' \
    'exec "$@"' \
    > /app/entrypoint.sh && chmod +x /app/entrypoint.sh

# ── On yuklenmis verileri yedek konumuna kopyala ──
RUN mkdir -p /app/_image_nltk_data /app/_image_spacy /app/_image_fastembed && \
    (cp -r /app/data/system/nltk_data/* /app/_image_nltk_data/ 2>/dev/null || true) && \
    (cp -r /app/data/system/spacy/* /app/_image_spacy/ 2>/dev/null || true) && \
    (cp -r /app/data/system/fastembed/* /app/_image_fastembed/ 2>/dev/null || true)

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["sh", "-c", "python3 src/${RUN_FILE}"]
DOCKERFILE

# ══════════════════════════════════════════════════════════════════════════════
#  [3/5] DERLEME
# ══════════════════════════════════════════════════════════════════════════════
echo "🚀 [3/5] Docker imaji derleniyor... (mod: $BUILD_MODE)"
echo "--------------------------------------------------------"
 $DOCKER_CMD rm -f $KONTEYNER_ADI 2>/dev/null || true

if [ "$DOCKER_CMD" = "sudo docker" ]; then
    sudo -v
fi

# A12: Build moduna göre cache flag'leri ayarla
BUILD_FLAGS="$NO_CACHE"
if [ "$BUILD_MODE" = "rebuild-app" ]; then
    # pip install + modeller cache'den gelsin, sadece app katmanları yenilensin
    # Docker BuildKit bunu otomatik yapar — requirements.txt değişmemişse
    # pip install layer'ı cache'den gelir, COPY src/ sonrası yenilenir
    BUILD_FLAGS=""
    echo "   → pip install + modeller cache'den (requirements.txt değişmediyse)"
elif [ "$BUILD_MODE" = "incremental" ]; then
    # Default: cache kullan, sadece değişen layer'lar yenilensin
    BUILD_FLAGS=""
    echo "   → Sadece COPY src/ layer'ı yenilenecek (kod değişikliği)"
fi

DOCKER_BUILDKIT=1 $DOCKER_CMD build $BUILD_FLAGS \
    --build-arg APP_MAIN_FILE="$ANA_DOSYA" \
    -f $DOCKERFILE_GECICI \
    -t $IMAJ_ADI .
echo "--------------------------------------------------------"

# ══════════════════════════════════════════════════════════════════════════════
#  [4/5] GRAFIK SUNUCU KOPRULERI
# ══════════════════════════════════════════════════════════════════════════════
echo "📺 [4/5] Grafik sunucu kopruileri insa ediliyor..."
xhost +local:docker > /dev/null 2>&1 || true

XAUTHORITY_DIR="/tmp/.docker.xauth"
rm -f "$XAUTHORITY_DIR"
touch "$XAUTHORITY_DIR"
xauth nlist "$DISPLAY" | sed -e 's/^..../ffff/' | xauth -f "$XAUTHORITY_DIR" nmerge - 2>/dev/null || true
chmod 644 "$XAUTHORITY_DIR"

echo "🏃 Uygulama baslatiliyor..."
echo "--------------------------------------------------------"

# ══════════════════════════════════════════════════════════════════════════════
#  [5/5] CALISTIRMA
# ══════════════════════════════════════════════════════════════════════════════

if [ "$DOCKER_CMD" = "sudo docker" ]; then
    echo "🔑 Sudo yetkisi yenileniyor..."
    sudo -v
fi

 $DOCKER_CMD run --name $KONTEYNER_ADI --rm \
    --user "$(id -u):$(id -g)" \
    --ipc=host \
    -e DISPLAY="$DISPLAY" \
    -e HOME="/home/elma" \
    -e XAUTHORITY="$XAUTHORITY_DIR" \
    -e GDK_SCALE="$GDK_SCALE_VAL" \
    -e GDK_DPI_SCALE="$SCALE_FACTOR" \
    -e QT_AUTO_SCREEN_SCALE_FACTOR=1 \
    -e PDFCHAT_DATA_DIR="/app/data/user" \
    -e PDFCHAT_DPI_SCALE="$SCALE_FACTOR" \
    -e PDFCHAT_TK_DPI="$TK_DPI" \
    -e NLTK_DATA="/app/data/system/nltk_data" \
    -e FASTEMBED_CACHE_DIR="/app/data/system/fastembed" \
    -v "$XAUTHORITY_DIR:$XAUTHORITY_DIR" \
    -v /tmp/.X11-unix:/tmp/.X11-unix:ro \
    --security-opt apparmor=unconfined \
    -v "$VERI_DIZINI:/app/data" \
    $IMAJ_ADI || true

echo "--------------------------------------------------------"

fi  # APPIMAGE_ONLY != true — [2/5]-[5/5] arası guard bitti

# ══════════════════════════════════════════════════════════════════════════════
#  [6/6] APPIMAGE OLUSTURMA (sadece --fresh veya --appimage)
# ══════════════════════════════════════════════════════════════════════════════
#  Bu adim, Docker imajini kullanarak stand-alone bir AppImage uretir.
#  AppImage icine su bağımlılıklar gömülür:
#    - Python yorumlayıcı (/usr/local/bin/python3.12)
#    - Tüm pip paketleri (/usr/local/lib/python3.12/site-packages/)
#    - Sistem kütüphaneleri (libX11, libfreetype, fontconfig, harfbuzz, pango,
#      cairo, libxcb, libxext, libxrender, libxtst, libxi, libxft, ...)
#      → ldd ile python3.12 ve Tk .so'larından otomatik toplanır
#    - Tüm font paketleri (DejaVu, Liberation, Noto Emoji, FreeFont)
#    - Fontconfig yapılandırması (/etc/fonts/local.conf)
#    - NLTK verileri (punkt_tab, stopwords)
#    - SpaCy modeli (xx_sent_ud_sm)
#    - FastEmbed ONNX modeli
#    - Tiktoken encoding cache
#    - Reranker modeli (bge-reranker-v2-m3 ONNX)
#    - Uygulama kaynak kodu (src/)
#
#  AppImage, host'ta Docker gerektirmez. Sadece X11 (her Linux'ta var).
#  Çalışan sisteminde libX11 ve temel fontconfig olması yeterlidir.
#
#  Teknik not: AppImage SADECE Linux içindir (formatın doğası).
#  Windows/macOS için PyInstaller + her platformda ayrı build gerekir.
# ══════════════════════════════════════════════════════════════════════════════

build_appimage() {
    if [ "$APPIMAGE_ONLY" = "true" ]; then
        echo ""
        echo "═══════════════════════════════════════════════════════════════════════════"
        echo "  [6/6] APPIMAGE — DOĞRUDAN ÜRETİM (imaj hazır)"
        echo "═══════════════════════════════════════════════════════════════════════════"
    else
        echo ""
        echo "═══════════════════════════════════════════════════════════════════════════"
        echo "  [6/6] APPIMAGE OLUŞTURMA"
        echo "═══════════════════════════════════════════════════════════════════════════"
    fi

    # ── Değişkenler ──
    local APP_NAME="pdf-chat-gui"
    local APP_VERSION="3.9.7"
    local APPIMAGE_OUTPUT_DIR="$(pwd)/dist"
    local APPIMAGE_FILE="$APPIMAGE_OUTPUT_DIR/${APP_NAME}-${APP_VERSION}-x86_64.AppImage"

    # appimagetool önbellek konumu (host tarafında, tekrar indirilmesin)
    local APPIMAGETOOL_DIR="$(pwd)/.cache/appimagetool"
    local APPIMAGETOOL="$APPIMAGETOOL_DIR/appimagetool-x86_64.AppImage"
    local APPIMAGETOOL_VERSION="13"

    # AppDir geçici build konumu (host tarafında)
    local APPDIR_TMP="$(pwd)/.cache/AppDir-build-${APP_NAME}"
    local APPDIR="$APPDIR_TMP/AppDir"

    # Container adı (AppImage build için)
    local APPIMAGE_CONTAINER="${KONTEYNER_ADI}-appimage-builder"

    echo "📦 AppImage build başlıyor..."
    echo "   Uygulama       : $APP_NAME v$APP_VERSION"
    echo "   Çıktı          : $APPIMAGE_FILE"
    echo "   appimagetool   : $APPIMAGETOOL"
    echo ""

    # ── Docker imajının var olduğunu doğrula ──
    if ! $DOCKER_CMD image inspect "$IMAJ_ADI" >/dev/null 2>&1; then
        echo "❌ Hata: Docker imajı '$IMAJ_ADI' bulunamadı!"
        echo "   Önce './temiz_oda_proje.sh --fresh' ile derleyin."
        if [ "$APPIMAGE_ONLY" = "true" ]; then
            exit 1
        fi
        return 1
    fi
    echo "✅ Docker imajı doğrulandı: $IMAJ_ADI"

    # ── appimagetool'u indir (yoksa) ──
    if [ ! -f "$APPIMAGETOOL" ]; then
        echo ""
        echo "⬇️  appimagetool indiriliyor (v$APPIMAGETOOL_VERSION)..."
        mkdir -p "$APPIMAGETOOL_DIR"
        if command -v curl >/dev/null 2>&1; then
            curl -L --fail -o "$APPIMAGETOOL" \
                "https://github.com/AppImage/AppImageKit/releases/download/${APPIMAGETOOL_VERSION}/appimagetool-x86_64.AppImage"
        elif command -v wget >/dev/null 2>&1; then
            wget -O "$APPIMAGETOOL" \
                "https://github.com/AppImage/AppImageKit/releases/download/${APPIMAGETOOL_VERSION}/appimagetool-x86_64.AppImage"
        else
            echo "❌ Hata: curl veya wget gerekli ama bulunamadı."
            return 1
        fi
        chmod +x "$APPIMAGETOOL"
        echo "✅ appimagetool indirildi"
    else
        echo "✅ appimagetool önbellekte mevcut"
    fi

    # ── AppDir'i temizle (önceki build kalıntısı) ──
    echo ""
    echo "🧹 Önceki AppDir temizleniyor..."
    rm -rf "$APPDIR_TMP"
    mkdir -p "$APPDIR"

    # ── Çıktı klasörünü hazırla ──
    mkdir -p "$APPIMAGE_OUTPUT_DIR"

    # ── appimagetool'u container içinden çalıştırılabilir yap ──
    # AppImage formatı, /tmp altında mount edildiğinde çalışır (squashfs).
    # Container'a mount edip içinden çalıştıracağız.
    # Bazı AppImage'lar FUSE gerektirir — container içinde --appimage-extract-and-run
    # ile FUSE'siz çalıştırabiliriz.

    # ── İçeride çalışacak AppImage builder script ──
    # Bu script, Docker imajının /app, /usr/local, /usr/share, /etc/fonts
    # dizinlerinden AppDir yapısı kurar ve appimagetool ile sarar.
    local BUILDER_SCRIPT="$APPDIR_TMP/builder.sh"
    mkdir -p "$APPDIR_TMP"
    cat > "$BUILDER_SCRIPT" << 'BUILDER_EOF'
#!/bin/bash
# AppImage builder — Docker container içinde çalışır
# Tüm bağımlılıkları AppDir'e toplar ve appimagetool ile sarar
set -e

APPDIR="/tmp/AppDir"
APP_NAME="pdf-chat-gui"
APP_VERSION="3.9.7"
APP_MAIN_FILE="${RUN_FILE:-pdf_chat_app_v44.py}"
OUTPUT="/output/pdf-chat-gui-${APP_VERSION}-x86_64.AppImage"

echo "  → AppDir yapısı kuruluyor: $APPDIR"
mkdir -p \
    "$APPDIR/usr/bin" \
    "$APPDIR/usr/lib" \
    "$APPDIR/usr/lib/python3.12" \
    "$APPDIR/usr/share/fonts" \
    "$APPDIR/usr/share/applications" \
    "$APPDIR/usr/share/icons/hicolor/256x256/apps" \
    "$APPDIR/usr/src" \
    "$APPDIR/usr/data/system"

# ══════════════════════════════════════════════════════════════════════════
# 1) PYTHON YORUMLAYICI + PIP PAKETLERI
# ══════════════════════════════════════════════════════════════════════════
echo "  → Python yorumlayıcı kopyalanıyor..."
cp -a /usr/local/bin/python3.12 "$APPDIR/usr/bin/python3"
# python3 symlink → python3.12 zaten yukarıda. Ayrıca pip vs. gerekmez.

echo "  → Pip paketleri kopyalanıyor (site-packages)..."
cp -a /usr/local/lib/python3.12/site-packages "$APPDIR/usr/lib/python3.12/"

# Tkinter için tcl/tk kütüphaneleri
echo "  → Tcl/Tk kütüphaneleri kopyalanıyor..."
if [ -d /usr/local/lib/tcl8.6 ]; then
    cp -a /usr/local/lib/tcl8.6 "$APPDIR/usr/lib/"
fi
if [ -d /usr/local/lib/tk8.6 ]; then
    cp -a /usr/local/lib/tk8.6 "$APPDIR/usr/lib/"
fi

# ══════════════════════════════════════════════════════════════════════════
# 2) SISTEM KÜTÜPHANELERI (ldd ile otomatik topla)
# ══════════════════════════════════════════════════════════════════════════
echo "  → Sistem kütüphaneleri toplanıyor (ldd ile)..."
# Python binary'sinin bağımlılıkları
LDD_TARGETS="/usr/local/bin/python3.12"
# _tkinter.so'yu da ekle (varsa)
TK_SO=$(find /usr/local/lib/python3.12 -name "_tkinter*.so" 2>/dev/null | head -1)
[ -n "$TK_SO" ] && LDD_TARGETS="$LDD_TARGETS $TK_SO"
# pymupdf .so'su
PYMUPDF_SO=$(find /usr/local/lib/python3.12/site-packages -name "_mupdf*.so" -o -name "fitz*.so" 2>/dev/null | head -1)
[ -n "$PYMUPDF_SO" ] && LDD_TARGETS="$LDD_TARGETS $PYMUPDF_SO"
# onnxruntime .so'su
ONNX_SO=$(find /usr/local/lib/python3.12/site-packages -name "onnxruntime_pybind11_state*.so" 2>/dev/null | head -1)
[ -n "$ONNX_SO" ] && LDD_TARGETS="$LDD_TARGETS $ONNX_SO"

LIBS_SEEN=""
for target in $LDD_TARGETS; do
    [ -f "$target" ] || continue
    # ldd çıktısını parse et: "libfoo.so.1 => /usr/lib/x86_64-linux-gnu/libfoo.so.1 (0x...)"
    ldd "$target" 2>/dev/null | grep "=>" | awk '{print $3}' | while read -r lib; do
        [ -f "$lib" ] || continue
        libname=$(basename "$lib")
        # Aynı kütüphaneyi tekrar kopyalama
        if echo "$LIBS_SEEN" | grep -q ":$libname:"; then
            continue
        fi
        LIBS_SEEN="$LIBS_SEEN:$libname:"
        cp -n "$lib" "$APPDIR/usr/lib/" 2>/dev/null || true
    done
done

#ldd /usr/local/bin/python3.12 $TK_SO $PYMUPDF_SO $ONNX_SO 2>/dev/null | grep "=>" | awk '{print $3}' | while read lib; do
#    [ -f "$lib" ] && cp -n "$lib" "$APPDIR/usr/lib/" 2>/dev/null || true
#done

# Bazı kütüphaneler ldd çıktısında görünmez ama runtime'da gerekir —
# bunları da manuel ekle
EXTRA_LIBS="
    /usr/lib/x86_64-linux-gnu/libX11.so.6
    /usr/lib/x86_64-linux-gnu/libXext.so.6
    /usr/lib/x86_64-linux-gnu/libXrender.so.1
    /usr/lib/x86_64-linux-gnu/libXft.so.2
    /usr/lib/x86_64-linux-gnu/libXi.so.6
    /usr/lib/x86_64-linux-gnu/libXtst.so.6
    /usr/lib/x86_64-linux-gnu/libfreetype.so.6
    /usr/lib/x86_64-linux-gnu/libfontconfig.so.1
    /usr/lib/x86_64-linux-gnu/libharfbuzz.so.0
    /usr/lib/x86_64-linux-gnu/libpango-1.0.so.0
    /usr/lib/x86_64-linux-gnu/libpangocairo-1.0.so.0
    /usr/lib/x86_64-linux-gnu/libpangoft2-1.0.so.0
    /usr/lib/x86_64-linux-gnu/libcairo.so.2
    /usr/lib/x86_64-linux-gnu/libglib-2.0.so.0
    /usr/lib/x86_64-linux-gnu/libgobject-2.0.so.0
    /usr/lib/x86_64-linux-gnu/libxcb.so.1
    /usr/lib/x86_64-linux-gnu/libxcb-render.so.0
    /usr/lib/x86_64-linux-gnu/libxcb-shm.so.0
    /usr/lib/x86_64-linux-gnu/libpng16.so.16
    /usr/lib/x86_64-linux-gnu/librsvg-2.so.2
    /usr/lib/x86_64-linux-gnu/libgtk-3.so.0
    /usr/lib/x86_64-linux-gnu/libgdk-3.so.0
    /usr/lib/x86_64-linux-gnu/libgdk_pixbuf-2.0.so.0
    /usr/lib/x86_64-linux-gnu/libfribidi.so.0
    /usr/lib/x86_64-linux-gnu/libexpat.so.1
    /usr/lib/x86_64-linux-gnu/libssl.so.3
    /usr/lib/x86_64-linux-gnu/libcrypto.so.3
    /usr/lib/x86_64-linux-gnu/libcurl.so.4
    /usr/lib/x86_64-linux-gnu/libstdc++.so.6
    /usr/lib/x86_64-linux-gnu/libgcc_s.so.1
    /usr/lib/x86_64-linux-gnu/libc.so.6
    /usr/lib/x86_64-linux-gnu/libm.so.6
    /usr/lib/x86_64-linux-gnu/libdl.so.2
    /usr/lib/x86_64-linux-gnu/librt.so.1
    /usr/lib/x86_64-linux-gnu/libpthread.so.0
    /lib/x86_64-linux-gnu/libz.so.1
    /lib/x86_64-linux-gnu/libbz2.so.1.0
    /lib/x86_64-linux-gnu/liblzma.so.5
    /usr/lib/x86_64-linux-gnu/libffi.so.8
    /usr/lib/x86_64-linux-gnu/libgomp.so.1
"
for lib in $EXTRA_LIBS; do
    [ -f "$lib" ] && cp -n "$lib" "$APPDIR/usr/lib/" 2>/dev/null || true
done

# ld-linux (dynamic loader) — bunu da koy
LOADER=$(ls /lib/x86_64-linux-gnu/ld-linux-x86-64.so.2 /lib64/ld-linux-x86-64.so.2 2>/dev/null | head -1)
[ -n "$LOADER" ] && cp -n "$LOADER" "$APPDIR/usr/lib/" 2>/dev/null || true

echo "  → Kütüphaneler: $(ls "$APPDIR/usr/lib/"*.so* 2>/dev/null | wc -l) dosya"

# ══════════════════════════════════════════════════════════════════════════
# 3) FONTS
# ══════════════════════════════════════════════════════════════════════════
echo "  → Font paketleri kopyalanıyor..."
cp -a /usr/share/fonts/* "$APPDIR/usr/share/fonts/" 2>/dev/null || true
# Fontconfig yapılandırması
mkdir -p "$APPDIR/usr/etc/fonts/conf.d"
cp -a /etc/fonts/fonts.conf "$APPDIR/usr/etc/fonts/" 2>/dev/null || true
cp -a /etc/fonts/local.conf "$APPDIR/usr/etc/fonts/" 2>/dev/null || true
cp -a /etc/fonts/conf.d/*.conf "$APPDIR/usr/etc/fonts/conf.d/" 2>/dev/null || true
echo "  → Fontlar: $(find "$APPDIR/usr/share/fonts" -name '*.ttf' -o -name '*.otf' 2>/dev/null | wc -l) dosya"

# ══════════════════════════════════════════════════════════════════════════
# 4) MODELLER (NLTK, SpaCy, FastEmbed, Reranker, Tiktoken)
# ══════════════════════════════════════════════════════════════════════════
echo "  → ML modelleri kopyalanıyor..."
# /app/data/system/* içinde NLTK, SpaCy, FastEmbed, tiktoken, reranker var
# Bunları AppImage içine göm
if [ -d /app/data/system ]; then
    for subdir in nltk_data spacy fastembed tiktoken_cache reranker; do
        if [ -d "/app/data/system/$subdir" ]; then
            src_size=$(du -sh "/app/data/system/$subdir" 2>/dev/null | cut -f1)
            cp -a "/app/data/system/$subdir" "$APPDIR/usr/data/system/" 2>/dev/null || true
            echo "    • $subdir: $src_size"
        fi
    done
fi
# Modelleri /app/_image_* yedeğinden de dene (volume boşsa)
for sub in /app/_image_nltk_data /app/_image_spacy /app/_image_fastembed; do
    if [ -d "$sub" ]; then
        subname=$(basename "$sub" | sed 's/^_image_//')
        if [ ! -d "$APPDIR/usr/data/system/$subname" ] || [ -z "$(ls -A "$APPDIR/usr/data/system/$subname" 2>/dev/null)" ]; then
            cp -a "$sub" "$APPDIR/usr/data/system/$subname" 2>/dev/null || true
            echo "    • $subname (imaj yedeğinden)"
        fi
    fi
done

# ══════════════════════════════════════════════════════════════════════════
# 5) UYGULAMA KAYNAK KODU
# ══════════════════════════════════════════════════════════════════════════
echo "  → Uygulama kaynak kodu kopyalanıyor..."
cp -a /app/src "$APPDIR/usr/src"
# entrypoint.sh'i de kopyala (font init logic için)
cp /app/entrypoint.sh "$APPDIR/usr/" 2>/dev/null || true

# ══════════════════════════════════════════════════════════════════════════
# 6) AppRun — AppImage entrypoint
# ══════════════════════════════════════════════════════════════════════════
echo "  → AppRun yazılıyor..."
cat > "$APPDIR/AppRun" << APPRUN_EOF
#!/bin/bash
# AppImage entrypoint — PDF Chat GUI
# Tüm bağımlılıklar AppImage içinde, host'ta sadece X11 gerekir.

# AppImage mount noktası
HERE="\$(dirname "\$(readlink -f "\${0}")")"

# Kullanıcı veri dizini (~/.local/share/pdf-chat-gui)
USER_DATA_DIR="\${PDFCHAT_DATA_DIR:-\$HOME/.local/share/pdf-chat-gui}"
mkdir -p \\
    "\$USER_DATA_DIR/sessions" \\
    "\$USER_DATA_DIR/logs" \\
    "\$USER_DATA_DIR/cache" \\
    "\$USER_DATA_DIR/pdf" \\
    "\$USER_DATA_DIR/system/models" \\
    "\$USER_DATA_DIR/system/fonts"

# Sistem kütüphaneleri (AppImage içinden)
export LD_LIBRARY_PATH="\$HERE/usr/lib:\$LD_LIBRARY_PATH"

# Python ev değişkenleri (AppImage içinden)
export PYTHONHOME="\$HERE/usr"
export PYTHONPATH="\$HERE/usr/lib/python3.12:\$HERE/usr/lib/python3.12/site-packages:\$HERE/usr/src"

# Tcl/Tk (AppImage içinden)
export TCL_LIBRARY="\$HERE/usr/lib/tcl8.6"
export TK_LIBRARY="\$HERE/usr/lib/tk8.6"

# Fontconfig (AppImage içinden)
export FONTCONFIG_FILE="\$HERE/usr/etc/fonts/fonts.conf"
export FONTCONFIG_PATH="\$HERE/usr/etc/fonts"

# XDG data (icons, applications)
export XDG_DATA_DIRS="\$HERE/usr/share:\${XDG_DATA_DIRS:-/usr/local/share:/usr/share}"

# NLTK, FastEmbed, SpaCy (AppImage içinden)
export NLTK_DATA="\$HERE/usr/data/system/nltk_data"
export FASTEMBED_CACHE_DIR="\$HERE/usr/data/system/fastembed"
export TIKTOKEN_CACHE_DIR="\$HERE/usr/data/system/tiktoken_cache"
export SPACY_DATA="\$HERE/usr/data/system/spacy"

# Uygulama veri dizini
export PDFCHAT_DATA_DIR="\$USER_DATA_DIR"

# DPI (host'tan xrdb'den oku, yoksa 96)
TK_DPI="\${PDFCHAT_TK_DPI:-96}"
if command -v xrdb >/dev/null 2>&1; then
    _XRDB_DPI=\$(xrdb -query 2>/dev/null | grep -i 'Xft.dpi' | awk '{print \$2}')
    [ -n "\$_XRDB_DPI" ] && TK_DPI="\$_XRDB_DPI"
fi
export PDFCHAT_TK_DPI="\$TK_DPI"

# Fontları kullanıcı dizininden de yükle (eğer varsa)
if [ -d "\$USER_DATA_DIR/system/fonts" ] && [ "\$(ls -A "\$USER_DATA_DIR/system/fonts" 2>/dev/null)" ]; then
    # Kullanıcı fontlarını geçici bir yere kopyala, fontconfig'e ekle
    mkdir -p /tmp/pdf-chat-fonts-\$\$
    cp "\$USER_DATA_DIR/system/fonts/"*.ttf "\$USER_DATA_DIR/system/fonts/"*.otf /tmp/pdf-chat-fonts-\$\$/ 2>/dev/null || true
    # fontconfig cache yenile
    "\$HERE/usr/bin/fc-cache" -f /tmp/pdf-chat-fonts-\$\$ 2>/dev/null || true
    # Kullanıcı font dizinini ekle (local.conf override)
    cat > /tmp/pdf-chat-fonts-\$\$/local-fonts.conf << FONTS_CONF
<?xml version="1.0"?>
<!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd">
<fontconfig>
  <dir>/tmp/pdf-chat-fonts-\$\$</dir>
</fontconfig>
FONTS_CONF
    export FONTCONFIG_PATH="\$HERE/usr/etc/fonts:/tmp/pdf-chat-fonts-\$\$"
fi

# Fontconfig cache dizini (yazılabilir olmalı)
export XDG_CACHE_HOME="\$HOME/.cache/pdf-chat-gui"
mkdir -p "\$XDG_CACHE_HOME/fontconfig"

# Çalışma dizini
cd "\$HERE/usr/src"

# Python'ı çalıştır
exec "\$HERE/usr/bin/python3" "\$HERE/usr/src/${APP_MAIN_FILE}" "\$@"
APPRUN_EOF
    chmod +x "$APPDIR/AppRun"

    # ══════════════════════════════════════════════════════════════════════════
    # 7) .desktop DOSYASI
    # ══════════════════════════════════════════════════════════════════════════
    cat > "$APPDIR/${APP_NAME}.desktop" << DESKTOP_EOF
[Desktop Entry]
Name=PDF Chat
Comment=PDF Chat -- Temiz Oda
Exec=pdf-chat-gui
Icon=pdf-chat-gui
Terminal=false
Type=Application
Categories=Office;Utility;TextTools;
StartupWMClass=PDF Chat
DESKTOP_EOF

    # ══════════════════════════════════════════════════════════════════════════
    # 8) IKON
    # ══════════════════════════════════════════════════════════════════════════
    # TODO: Gerçek bir PNG ikon koy. Şimdilik placeholder.
    if command -v python3 >/dev/null 2>&1; then
        # 256x256 düz renk ikon üret (gerçek ikon yoksa)
        python3 -c "
from PIL import Image, ImageDraw
img = Image.new('RGBA', (256, 256), (124, 92, 255, 255))
d = ImageDraw.Draw(img)
d.rectangle([64, 64, 192, 192], fill=(255, 255, 255, 255))
d.text((96, 110), 'PDF', fill=(124, 92, 255, 255))
img.save('$APPDIR/pdf-chat-gui.png')
" 2>/dev/null || true
    fi
    # İkonu standart yere de kopyala
    cp "$APPDIR/pdf-chat-gui.png" "$APPDIR/usr/share/icons/hicolor/256x256/apps/" 2>/dev/null || true

    # ══════════════════════════════════════════════════════════════════════════
    # 9) BOYUT RAPORU
    # ══════════════════════════════════════════════════════════════════════════
    echo ""
    echo "  📊 AppDir boyutları:"
    du -sh "$APPDIR" 2>/dev/null
    echo "    • Python + pip paketleri: $(du -sh "$APPDIR/usr/lib/python3.12" 2>/dev/null | cut -f1)"
    echo "    • Sistem kütüphaneleri   : $(du -sh "$APPDIR/usr/lib" 2>/dev/null | cut -f1)"
    echo "    • Fontlar                : $(du -sh "$APPDIR/usr/share/fonts" 2>/dev/null | cut -f1)"
    echo "    • Modeller               : $(du -sh "$APPDIR/usr/data/system" 2>/dev/null | cut -f1)"
    echo "    • Kaynak kod             : $(du -sh "$APPDIR/usr/src" 2>/dev/null | cut -f1)"

    # ══════════════════════════════════════════════════════════════════════════
    # 10) APPIMAGE ÜRET
    # ══════════════════════════════════════════════════════════════════════════
    echo ""
    echo "  📦 appimagetool ile sarılıyor..."
    mkdir -p /output
    # --appimage-extract-and-run: FUSE gerektirmeden çalışır (container içinde)
    # appimagetool kendisi bir AppImage, önce extract-and-run ile çalıştır
    APPIMAGETOOL="/cache/appimagetool-x86_64.AppImage"
    if [ -x "$APPIMAGETOOL" ]; then
        # AppImage'ı çalıştır — squashfs oluşturur
        "$APPIMAGETOOL" --appimage-extract-and-run "$APPDIR" "$OUTPUT" 2>&1 || {
            # Fallback: doğrudan çalıştır
            "$APPIMAGETOOL" "$APPDIR" "$OUTPUT" 2>&1
        }
    else
        echo "  ❌ appimagetool bulunamadı: $APPIMAGETOOL"
        exit 1
    fi

    if [ -f "$OUTPUT" ]; then
        chmod +x "$OUTPUT"
        echo ""
        echo "  ✅ AppImage üretildi: $OUTPUT"
        echo "     Boyut: $(du -sh "$OUTPUT" | cut -f1)"
    else
        echo "  ❌ AppImage üretilemedi!"
        exit 1
    fi
BUILDER_EOF
    chmod +x "$BUILDER_SCRIPT"

    # ── Builder'ı container içinde çalıştır ──
    echo ""
    echo "🏃 Builder container başlatılıyor..."
    $DOCKER_CMD rm -f "$APPIMAGE_CONTAINER" 2>/dev/null || true

    # appimagetool'u container'a mount et
    # /output host tarafındaki dist/ klasörü
    # /cache host tarafındaki .cache/appimagetool klasörü
    # /tmp/AppDir container içinde geçici AppDir
    # builder.sh container içinde /tmp/builder.sh

    if [ "$DOCKER_CMD" = "sudo docker" ]; then
        sudo -v
    fi

    $DOCKER_CMD run --name "$APPIMAGE_CONTAINER" --rm \
        --user "$(id -u):$(id -g)" \
        -e RUN_FILE="$ANA_DOSYA" \
        -e HOME="/home/elma" \
        -v "$APPIMAGE_OUTPUT_DIR:/output" \
        -v "$APPIMAGETOOL_DIR:/cache:ro" \
        -v "$BUILDER_SCRIPT:/tmp/builder.sh:ro" \
        -v "$APPDIR_TMP:/tmp/AppDir-build" \
        $IMAJ_ADI \
        bash /tmp/builder.sh || {
            echo "❌ AppImage build başarısız oldu!"
            echo "   Hata ayıklama için: $APPDIR_TMP/ altındaki builder.sh'ı inceleyin"
            return 1
        }

    # ── Sonuç ──
    if [ -f "$APPIMAGE_FILE" ]; then
        echo ""
        echo "═══════════════════════════════════════════════════════════════════════════"
        echo "  ✅ APPIMAGE HAZIR"
        echo "═══════════════════════════════════════════════════════════════════════════"
        echo "  📦 Dosya: $APPIMAGE_FILE"
        echo "  📏 Boyut: $(du -sh "$APPIMAGE_FILE" | cut -f1)"
        echo ""
        echo "  Kullanım:"
        echo "    chmod +x \"$APPIMAGE_FILE\""
        echo "    \"$APPIMAGE_FILE\""
        echo ""
        echo "  İlk çalıştırmada ~/.local/share/pdf-chat-gui/ altında"
        echo "  veri dizini oluşturulur. GGUF modellerinizi"
        echo "  ~/.local/share/pdf-chat-gui/system/models/ altına koyun."
        echo ""
        echo "  Not: AppImage SADECE Linux'ta çalışır. Windows/macOS için"
        echo "  PyInstaller ile ayrı build gerekir."
        echo "═══════════════════════════════════════════════════════════════════════════"
    else
        echo "❌ AppImage dosyası üretilmedi: $APPIMAGE_FILE"
        return 1
    fi

    # ── Geçici dosyaları temizle ──
    echo "🧹 AppDir build geçici dosyaları temizleniyor..."
    rm -rf "$APPDIR_TMP"
}

# ── AppImage'i sadece --fresh veya --appimage modunda üret ──
if [ "$BUILD_MODE" = "fresh" ] || [ "$APPIMAGE_ONLY" = "true" ]; then
    build_appimage
fi

echo "--------------------------------------------------------"
echo "🧹 Gecici yapilar temizleniyor..."
rm -f "$XAUTHORITY_DIR"
xhost -local:docker > /dev/null 2>&1 || true
rm -f $DOCKERFILE_GECICI
echo "✅ Islem basariyla tamamlandi!"
