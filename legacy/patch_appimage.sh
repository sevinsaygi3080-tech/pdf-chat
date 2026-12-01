#!/usr/bin/env bash
# ══════════════════════════════════════════════════════════════════════════════
#  PATCH_APPIMAGE.SH — Mevcut (bozuk) AppImage'ı yeniden build etmeden tamir eder
#
#  Sorun: "No module named 'encodings'" — AppImage içinde Python stdlib eksik
#  Çözüm: AppImage'ı extract et, builder Docker imajından stdlib'i kopyala,
#         yeniden sar.
#
#  Kullanım:
#    ./patch_appimage.sh                         # dist/ altındaki AppImage'ı tamir et
#    ./patch_appimage.sh path/to/file.AppImage   # özel AppImage yolu
#
#  Önkoşullar:
#    - Docker (pdf-chat-appimage-builder imajı mevcut olmalı)
#    - .cache/appimagetool-x86_64.AppImage
# ══════════════════════════════════════════════════════════════════════════════

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BUILDER_IMAGE="pdf-chat-appimage-builder"

# ── AppImage yolu ──────────────────────────────────────────────────────────
if [[ -n "${1:-}" ]]; then
    APPIMAGE_PATH="$1"
else
    # dist/ altındaki AppImage'ı bul
    APPIMAGE_PATH=$(ls "${SCRIPT_DIR}"/dist/pdf-chat-gui-*-x86_64.AppImage 2>/dev/null | head -1 || true)
fi

if [[ -z "$APPIMAGE_PATH" || ! -f "$APPIMAGE_PATH" ]]; then
    echo "Hata: AppImage bulunamadi!"
    echo "   Kullanim: $0 [path/to/file.AppImage]"
    echo "   Veya dist/ altinda pdf-chat-gui-*-x86_64.AppImage olmali."
    exit 1
fi

echo "═══════════════════════════════════════════════════════════════════════════"
echo "  PDF CHAT — APPIMAGE PATCH (stdlib tamir)"
echo "═══════════════════════════════════════════════════════════════════════════"
echo "  AppImage: $APPIMAGE_PATH"
echo "  Boyut   : $(du -sh "$APPIMAGE_PATH" | cut -f1)"
echo ""

# ── Docker hazır mı? ───────────────────────────────────────────────────────
DOCKER_CMD="docker"
if ! docker ps >/dev/null 2>&1; then
    DOCKER_CMD="sudo docker"
    sudo -v
fi

# Builder imajı var mı?
if ! $DOCKER_CMD image inspect "$BUILDER_IMAGE" >/dev/null 2>&1; then
    echo "Hata: Builder imaji '$BUILDER_IMAGE' bulunamadi!"
    echo "   Once: ./build_appimage.sh --build-image"
    exit 1
fi

# appimagetool var mı?
APPIMAGETOOL="${SCRIPT_DIR}/.cache/appimagetool-x86_64.AppImage"
if [[ ! -x "$APPIMAGETOOL" ]]; then
    echo "Hata: appimagetool bulunamadi: $APPIMAGETOOL"
    echo "   Build scriptini bir kez calistir: ./build_appimage.sh"
    exit 1
fi

# ── 1) AppImage'ı extract et ───────────────────────────────────────────────
WORK_DIR=$(mktemp -d -t pdfchat-patch-XXXXXX)
APPDIR="${WORK_DIR}/squashfs-root"
PATCH_SCRIPT="${WORK_DIR}/patch.sh"
trap 'rm -rf "$WORK_DIR"' EXIT

echo "── [1/4] AppImage extract ediliyor..."
cd "$WORK_DIR"
chmod +x "$APPIMAGE_PATH"
"$APPIMAGE_PATH" --appimage-extract >/dev/null 2>&1 || {
    echo "   Extract basarisiz. AppImage bozuk olabilir."
    exit 1
}

if [[ ! -d "$APPDIR" ]]; then
    echo "   squashfs-root olusmadi!"
    exit 1
fi
echo "   ✓ Extract tamam: $(du -sh "$APPDIR" | cut -f1)"

# Mevcut durumu kontrol et
echo ""
echo "── Mevcut durum kontrolu:"
if [[ -f "$APPDIR/usr/lib/python3.12/encodings/__init__.py" ]]; then
    echo "   ⚠  encodings zaten var — sorun stdlib'te degil, baska yerde."
    echo "      (Python binary'de, libpython'da veya PYTHONHOME'da olabilir)"
else
    echo "   • encodings/__init__.py: MISSING (beklenen sorun)"
fi
LIB_DYNLOAD_COUNT=$(ls "$APPDIR/usr/lib/python3.12/lib-dynload/"*.so 2>/dev/null | wc -l || echo 0)
echo "   • lib-dynload: $LIB_DYNLOAD_COUNT .so dosyasi"
echo ""

# ── Container icinde calisacak patch scripti yaz (tekl t rnak probleminden kacin) ──
cat > "$PATCH_SCRIPT" << 'PATCH_EOF'
#!/bin/bash
set -e
echo "   • Container Python: $(python3 --version)"

# 2a) Tum stdlib — encodings, lib-dynload, *.py, *.pyc, tkinter, ...
echo "   • stdlib kopyalaniyor (cp -an: sadece eksikler)..."
cp -an /usr/local/lib/python3.12/* /appdir/usr/lib/python3.12/ 2>/dev/null || true

# 2b) python3.12.zip (varsa)
if [ -f /usr/local/lib/python3.12.zip ]; then
    cp -n /usr/local/lib/python3.12.zip /appdir/usr/lib/ 2>/dev/null || true
fi

# 2c) libpython3.12.so (C API icin)
echo "   • libpython3.12.so kopyalaniyor..."
find /usr/local/lib -maxdepth 2 -name "libpython3.12*.so*" -exec cp -n {} /appdir/usr/lib/ \; 2>/dev/null || true

# 2d) lib-dynload .so bagimliliklari (ldd ile)
echo "   • lib-dynload bagimliliklari toplaniyor (ldd)..."
for so in /usr/local/lib/python3.12/lib-dynload/*.so; do
    [ -f "$so" ] || continue
    ldd "$so" 2>/dev/null | grep "=>" | awk "{print \$3}" | while read -r lib; do
        [ -f "$lib" ] || continue
        cp -n "$lib" /appdir/usr/lib/ 2>/dev/null || true
    done
done

# Dogrulama
echo ""
echo "── Dogrulama:"
if [ -f /appdir/usr/lib/python3.12/encodings/__init__.py ]; then
    echo "   ✓ encodings/__init__.py mevcut"
else
    echo "   ✗ encodings hala yok — containerda da yok!"
    exit 1
fi
LIBCOUNT=$(ls /appdir/usr/lib/python3.12/lib-dynload/*.so 2>/dev/null | wc -l)
echo "   • lib-dynload: $LIBCOUNT .so dosyasi"
LIBS_COUNT=$(ls /appdir/usr/lib/*.so* 2>/dev/null | wc -l)
echo "   • usr/lib toplam: $LIBS_COUNT dosya"
echo "   • Python boyutu: $(du -sh /appdir/usr/lib/python3.12 | cut -f1)"
PATCH_EOF
chmod +x "$PATCH_SCRIPT"

# ── 2) Builder container'dan stdlib kopyala ────────────────────────────────
echo "── [2/4] Builder containerdan Python stdlib kopyalaniyor..."

$DOCKER_CMD run --rm \
    -v "${APPDIR}:/appdir" \
    -v "${PATCH_SCRIPT}:/patch.sh:ro" \
    "$BUILDER_IMAGE" \
    /patch.sh

echo ""

# ── 3) Yeniden sar ─────────────────────────────────────────────────────────
echo "── [3/4] Yeniden AppImage saraniyor..."

# Eski AppImage'ı yedekle
BACKUP="${APPIMAGE_PATH}.bak.$(date +%s)"
cp "$APPIMAGE_PATH" "$BACKUP"
echo "   • Eski AppImage yedek: $(basename "$BACKUP")"

# Yeni AppImage'ı sar
"$APPIMAGETOOL" "$APPDIR" "$APPIMAGE_PATH" 2>&1 | tail -5
chmod +x "$APPIMAGE_PATH"

echo "   ✓ Yeni AppImage: $(du -sh "$APPIMAGE_PATH" | cut -f1)"

# ── 4) Test ────────────────────────────────────────────────────────────────
echo ""
echo "── [4/4] Hizli test — Python boot edecek mi?"
echo ""

# Test — sadece env var'ları yazdırıp exit 0 olmalı (eğer PDFCHAT_DEBUG çalışırsa)
DEBUG_OUTPUT=$(PDFCHAT_DEBUG=1 "$APPIMAGE_PATH" 2>&1 | head -15 || true)
echo "$DEBUG_OUTPUT"
echo ""

if echo "$DEBUG_OUTPUT" | grep -q "encodings?.*=.*OK"; then
    echo "   ✅ PATCH BAŞARILI — encodings bulundu, Python boot edecek"
    echo ""
    echo "   Çalıştır:"
    echo "     \"$APPIMAGE_PATH\""
    echo ""
    echo "   Debug:"
    echo "     PDFCHAT_DEBUG=1 \"$APPIMAGE_PATH\" 2>&1 | head -20"
    echo ""
    echo "═══════════════════════════════════════════════════════════════════════════"
    echo "  ✅ APPIMAGE TAMİR EDİLDİ"
    echo "═══════════════════════════════════════════════════════════════════════════"
    exit 0
elif echo "$DEBUG_OUTPUT" | grep -q "No module named 'encodings'"; then
    echo "   ❌ Patch başarısız — hâlâ encodings yok"
    echo ""
    echo "   Kalıcı çözüm: ./build_appimage.sh --rebuild  (yeni zip ile)"
    exit 1
else
    echo "   ⚠  Belirsiz çıktı — manuel kontrol et:"
    echo "     \"$APPIMAGE_PATH\""
    exit 0
fi
