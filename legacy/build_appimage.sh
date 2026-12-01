#!/usr/bin/env bash
# ══════════════════════════════════════════════════════════════════════════════
#  BUILD_APPIMAGE.SH — Host'ta çalışır, Docker container içinde AppImage üretir
#
#  Kullanım:
#    ./build_appimage.sh                # AppImage üret (imaj hazır olmalı)
#    ./build_appimage.sh --build-image  # Builder imajı oluştur (ilk sefer)
#    ./build_appimage.sh --rebuild      # İmajı yeniden oluştur + AppImage üret
#    ./build_appimage.sh --clean        # Önbellek temizle
#
#  Önkoşullar:
#    - Docker (sudo gerekmeden çalışabilmeli, veya sudo kullanın)
#    - src/ altında uygulama kaynak kodu (pdf_chat_app_v44.py + merged_auxiliary_modules.py)
#    - requirements.txt (pip bağımlılıkları)
#    - ~2GB boş disk
#
#  Çıktı:
#    dist/pdf-chat-gui-<version>-x86_64.AppImage
# ══════════════════════════════════════════════════════════════════════════════

set -euo pipefail

# ── Değişkenler ────────────────────────────────────────────────────────────
BUILDER_IMAGE="pdf-chat-appimage-builder"
APP_VERSION="${APP_VERSION:-3.9.7}"
APP_MAIN_FILE="${APP_MAIN_FILE:-pdf_chat_app_v44.py}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUTPUT_DIR="${SCRIPT_DIR}/dist"

# ── Komut satırı argümanları ───────────────────────────────────────────────
ACTION="build"  # varsayılan: sadece build
if [[ "${1:-}" == "--build-image" ]]; then
    ACTION="build-image"
elif [[ "${1:-}" == "--rebuild" ]]; then
    ACTION="rebuild"
elif [[ "${1:-}" == "--clean" ]]; then
    ACTION="clean"
elif [[ "${1:-}" == "--help" || "${1:-}" == "-h" ]]; then
    echo "Kullanım: $0 [--build-image|--rebuild|--clean|--help]"
    echo ""
    echo "  (varsayılan)     AppImage üret (imaj hazır olmalı)"
    echo "  --build-image    Builder imajı oluştur (ilk sefer)"
    echo "  --rebuild        İmajı yeniden oluştur + AppImage üret"
    echo "  --clean          Önbellek temizle"
    echo "  --help           Bu yardım"
    exit 0
fi

# ── Docker komutunu hazırla ────────────────────────────────────────────────
DOCKER_CMD="docker"
if ! docker ps >/dev/null 2>&1; then
    echo "⚠️  Docker soketine erişilemedi. Sudo moduna geçiliyor..."
    DOCKER_CMD="sudo docker"
    sudo -v
fi

echo "═══════════════════════════════════════════════════════════════════════════"
echo "  PDF CHAT — DOCKER APPIMAGE BUILDER"
echo "═══════════════════════════════════════════════════════════════════════════"
echo "  İşlem        : $ACTION"
echo "  Builder imaj : $BUILDER_IMAGE"
echo "  App sürüm    : $APP_VERSION"
echo "  Ana dosya    : $APP_MAIN_FILE"
echo "  Çıktı dizini : $OUTPUT_DIR"
echo ""

# ── clean ──────────────────────────────────────────────────────────────────
if [ "$ACTION" = "clean" ]; then
    echo "🧹 Önbellek temizleniyor..."
    $DOCKER_CMD rmi "$BUILDER_IMAGE" 2>/dev/null || true
    rm -rf "$OUTPUT_DIR"
    rm -rf "${SCRIPT_DIR}/.cache"
    echo "✅ Temizlendi."
    exit 0
fi

# ── Önkoşul kontrolü ───────────────────────────────────────────────────────
if [ ! -d "${SCRIPT_DIR}/src" ]; then
    echo "❌ Hata: src/ dizini bulunamadı!"
    echo "   Uygulama kaynak kodunu src/ altına koy:"
    echo "     mkdir -p src"
    echo "     cp /path/to/pdf_chat_app_v44.py src/"
    echo "     cp /path/to/merged_auxiliary_modules.py src/"
    exit 1
fi

if [ ! -f "${SCRIPT_DIR}/requirements.txt" ]; then
    echo "❌ Hata: requirements.txt bulunamadı!"
    echo "   Pip bağımlılıklarını requirements.txt olarak kaydet:"
    echo "     pip freeze > requirements.txt  # veya manuel düzenle"
    exit 1
fi

if [ ! -f "${SCRIPT_DIR}/Dockerfile.appimage" ]; then
    echo "❌ Hata: Dockerfile.appimage bulunamadı!"
    exit 1
fi

if [ ! -f "${SCRIPT_DIR}/appdir_builder.sh" ]; then
    echo "❌ Hata: appdir_builder.sh bulunamadı!"
    exit 1
fi

# Kaynak kodu kontrol et
if [ ! -f "${SCRIPT_DIR}/src/${APP_MAIN_FILE}" ]; then
    echo "❌ Hata: src/${APP_MAIN_FILE} bulunamadı!"
    echo "   src/ altında pdf_chat_app_v44.py olduğundan emin ol."
    exit 1
fi

echo "✅ Önkoşullar tamam"
echo ""

# ── build-image: builder imajı oluştur ─────────────────────────────────────
build_image() {
    echo "🏗️  Builder Docker imajı oluşturuluyor..."
    echo "   Bu adım ilk seferde ~5-10 dk sürebilir (pip + modeller indirme)."
    echo ""

    # Dockerfile.appimage'ı kullan
    # Build context: script dizini (src/, requirements.txt, appdir_builder.sh burada)
    cd "$SCRIPT_DIR"

    $DOCKER_CMD build \
        -t "$BUILDER_IMAGE" \
        -f Dockerfile.appimage \
        --build-arg APP_VERSION="$APP_VERSION" \
        --build-arg APP_MAIN_FILE="$APP_MAIN_FILE" \
        .

    echo ""
    echo "✅ Builder imajı hazır: $BUILDER_IMAGE"
    echo ""
}

# ── build: AppImage üret ───────────────────────────────────────────────────
build_appimage() {
    # İmaj var mı kontrol
    if ! $DOCKER_CMD image inspect "$BUILDER_IMAGE" >/dev/null 2>&1; then
        echo "❌ Hata: Builder imajı '$BUILDER_IMAGE' bulunamadı!"
        echo "   Önce ./build_appimage.sh --build-image çalıştır."
        exit 1
    fi

    mkdir -p "$OUTPUT_DIR"

    # ── Adım 1: Container'da AppDir üret ──
    echo "── [1/2] Container'da AppDir üretiliyor..."
    echo "   Container, AppDir'i /output altına yazacak."
    echo ""

    $DOCKER_CMD run --rm \
        -e APP_VERSION="$APP_VERSION" \
        -e APP_MAIN_FILE="$APP_MAIN_FILE" \
        -v "${OUTPUT_DIR}:/output" \
        "$BUILDER_IMAGE"

    # AppDir oluştu mu kontrol et
    APPDIR_PATH="${OUTPUT_DIR}/AppDir"
    if [ ! -d "$APPDIR_PATH" ] || [ ! -f "${APPDIR_PATH}/AppRun" ]; then
        echo ""
        echo "❌ Hata: AppDir üretilmedi!"
        echo "   Beklenen: ${APPDIR_PATH}"
        echo ""
        echo "   Build log'unu kontrol edin."
        exit 1
    fi

    echo ""
    echo "  ✅ AppDir hazır: $(du -sh "$APPDIR_PATH" | cut -f1)"
    echo ""

    # ── Adım 2: Host'ta appimagetool ile sar ──
    echo "── [2/2] Host'ta AppImage saranılıyor (appimagetool)..."

    APPIMAGE_FILE="${OUTPUT_DIR}/pdf-chat-gui-${APP_VERSION}-x86_64.AppImage"

    # Host'ta appimagetool var mı kontrol et
    HOST_APPIMAGETOOL="${SCRIPT_DIR}/.cache/appimagetool-x86_64.AppImage"
    if [ ! -x "$HOST_APPIMAGETOOL" ]; then
        echo "   appimagetool bulunamadı, indiriliyor..."
        mkdir -p "${SCRIPT_DIR}/.cache"
        # DİKKAT: Eski URL AppImageKit/releases/download/13/ artık 404 veriyor.
        # AppImageKit repo'su OBSOLETE, yeni repo: AppImage/appimagetool
        # Doğru URL: github.com/AppImage/appimagetool/releases/download/continuous/
        APPIMAGETOOL_URL="https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage"
        if command -v curl >/dev/null 2>&1; then
            curl -L --fail -o "$HOST_APPIMAGETOOL" "$APPIMAGETOOL_URL"
        elif command -v wget >/dev/null 2>&1; then
            wget -O "$HOST_APPIMAGETOOL" "$APPIMAGETOOL_URL"
        else
            echo "❌ curl veya wget gerekli ama bulunamadı."
            exit 1
        fi
        chmod +x "$HOST_APPIMAGETOOL"
        echo "   ✅ appimagetool indirildi"
    else
        echo "   ✅ appimagetool önbellekte mevcut"
    fi

    # appimagetool çalıştır — host'ta FUSE sorunsuz çalışır
    echo ""
    echo "   appimagetool çalışıyor..."
    "$HOST_APPIMAGETOOL" "$APPDIR_PATH" "$APPIMAGE_FILE"

    # Sonuç kontrol
    if [ -f "$APPIMAGE_FILE" ]; then
        chmod +x "$APPIMAGE_FILE"
        echo ""
        echo "═══════════════════════════════════════════════════════════════════════════"
        echo "  ✅ APPIMAGE ÜRETİLDİ"
        echo "═══════════════════════════════════════════════════════════════════════════"
        echo "  📦 Dosya: $APPIMAGE_FILE"
        echo "  📏 Boyut: $(du -sh "$APPIMAGE_FILE" | cut -f1)"
        echo ""
        echo "  Kullanım:"
        echo "    chmod +x \"$APPIMAGE_FILE\""
        echo "    \"$APPIMAGE_FILE\""
        echo ""
        echo "  GGUF modelleri kopyalamak için:"
        echo "    mkdir -p ~/.local/share/pdf-chat-gui/system/models"
        echo "    cp /path/to/your/model.gguf ~/.local/share/pdf-chat-gui/system/models/"
        echo "═══════════════════════════════════════════════════════════════════════════"

        # AppDir'i temizle (artık AppImage'a sarıldı)
        echo ""
        echo "🧹 AppDir temizleniyor..."
        rm -rf "$APPDIR_PATH"
    else
        echo ""
        echo "❌ Hata: AppImage dosyası üretilmedi!"
        echo "   Beklenen: $APPIMAGE_FILE"
        echo ""
        echo "   AppDir korundu: $APPDIR_PATH"
        echo "   Manuel denemek için:"
        echo "     $HOST_APPIMAGETOOL \"$APPDIR_PATH\" \"$APPIMAGE_FILE\""
        exit 1
    fi
}

# ── Ana akış ───────────────────────────────────────────────────────────────
case "$ACTION" in
    build-image)
        build_image
        ;;
    rebuild)
        build_image
        build_appimage
        ;;
    build)
        build_appimage
        ;;
    *)
        echo "❌ Bilinmeyen işlem: $ACTION"
        exit 1
        ;;
esac

echo ""
echo "✅ İşlem tamamlandı."
