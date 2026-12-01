#!/bin/bash
# ══════════════════════════════════════════════════════════════════════════════
#  APPDIR BUILDER — Container içinde çalışır, AppImage üretir
#
#  Bu script, container'ın içindeki tüm bağımlılıkları (Python, pip paketleri,
#  sistem kütüphaneleri, fontlar, ML modelleri, uygulama kaynak kodu)
#  AppDir yapısı olarak toplar ve appimagetool ile AppImage'a sarar.
#
#  Çıktı: /output/pdf-chat-gui-<version>-x86_64.AppImage
# ══════════════════════════════════════════════════════════════════════════════

set -euo pipefail

# ── Değişkenler ────────────────────────────────────────────────────────────
APP_NAME="pdf-chat-gui"
APP_VERSION="${APP_VERSION:-3.9.7}"
APP_MAIN_FILE="${APP_MAIN_FILE:-pdf_chat_app_v44.py}"
APPDIR="/tmp/AppDir"
OUTPUT="/output/${APP_NAME}-${APP_VERSION}-x86_64.AppImage"
APPIMAGETOOL="/cache/appimagetool-x86_64.AppImage"

echo "═══════════════════════════════════════════════════════════════════════════"
echo "  APPIMAGE BUILDER — Container içinde çalışıyor"
echo "═══════════════════════════════════════════════════════════════════════════"
echo "  Uygulama       : $APP_NAME v$APP_VERSION"
echo "  Ana dosya      : $APP_MAIN_FILE"
echo "  Çıktı          : $OUTPUT"
echo ""

# ── 1) AppDir yapısını kur ─────────────────────────────────────────────────
echo "── [1/8] AppDir yapısı kuruluyor..."
rm -rf "$APPDIR"
mkdir -p \
    "$APPDIR/usr/bin" \
    "$APPDIR/usr/lib" \
    "$APPDIR/usr/lib/python3.12" \
    "$APPDIR/usr/share/fonts" \
    "$APPDIR/usr/share/applications" \
    "$APPDIR/usr/share/icons/hicolor/256x256/apps" \
    "$APPDIR/usr/etc/fonts/conf.d" \
    "$APPDIR/usr/src" \
    "$APPDIR/usr/data/system"

# ── 2) Python yorumlayıcı + stdlib + pip paketleri ─────────────────────────
echo "── [2/8] Python yorumlayıcı + stdlib + pip paketleri kopyalanıyor..."

# 2a) Python binary — /usr/local/bin/python3.12 → usr/bin/python3
cp -a /usr/local/bin/python3.12 "$APPDIR/usr/bin/python3"

# 2b) python3 symlink (bazı kütüphaneler "python3" arar)
ln -sf python3 "$APPDIR/usr/bin/python3.12" 2>/dev/null || true

# 2c) TÜM Python stdlib — encodings, lib-dynload, *.py, *.pyc, tkinter, ...
#     SADECE site-packages değil! "No module named 'encodings'" hatasını önler.
#     python:3.12-slim'da stdlib /usr/local/lib/python3.12/ altında.
cp -a /usr/local/lib/python3.12/* "$APPDIR/usr/lib/python3.12/" 2>/dev/null || true

# 2d) python3.12.zip (varsa — bazı stdlib parçaları burada olur)
if [ -f /usr/local/lib/python3.12.zip ]; then
    cp -a /usr/local/lib/python3.12.zip "$APPDIR/usr/lib/"
fi

# 2e) libpython3.12.so (C API kullanan modüller için)
LIBPYTHON=$(find /usr/local/lib -maxdepth 2 -name 'libpython3.12*.so*' 2>/dev/null | head -1)
[ -n "$LIBPYTHON" ] && cp -n "$LIBPYTHON" "$APPDIR/usr/lib/" 2>/dev/null || true

# Tcl/Tk kütüphaneleri (Tkinter için)
if [ -d /usr/local/lib/tcl8.6 ]; then
    cp -a /usr/local/lib/tcl8.6 "$APPDIR/usr/lib/"
fi
if [ -d /usr/local/lib/tk8.6 ]; then
    cp -a /usr/local/lib/tk8.6 "$APPDIR/usr/lib/"
fi

# Doğrulama — encodings gerçekten kopyalandı mı?
if [ ! -f "$APPDIR/usr/lib/python3.12/encodings/__init__.py" ]; then
    echo "  ❌ KRİTİK HATA: encodings modülü kopyalanamadı!"
    echo "     /usr/local/lib/python3.12/encodings/__init__.py mevcut mu?"
    ls -la /usr/local/lib/python3.12/encodings/__init__.py 2>&1
    exit 1
fi
echo "     • encodings/__init__.py ✓"
echo "     • lib-dynload: $(ls $APPDIR/usr/lib/python3.12/lib-dynload/ 2>/dev/null | wc -l) dosya"
echo "     • Python (stdlib + site-packages): $(du -sh $APPDIR/usr/lib/python3.12 | cut -f1)"

# ── 3) Sistem kütüphaneleri (ldd ile topla) ────────────────────────────────
echo "── [3/8] Sistem kütüphaneleri toplanıyor (ldd ile)..."
LDD_TARGETS="/usr/local/bin/python3.12"

# lib-dynload/*.so dosyaları python binary'ye doğrudan bağlı DEĞİL,
# runtime'da importlib ile yüklenir. ldd bunları göremez.
# Bu yüzden lib-dynload .so'larını ldd target listesine ekliyoruz.
if [ -d /usr/local/lib/python3.12/lib-dynload ]; then
    while IFS= read -r so_file; do
        LDD_TARGETS="$LDD_TARGETS $so_file"
    done < <(find /usr/local/lib/python3.12/lib-dynload -name '*.so' 2>/dev/null)
fi

# _tkinter.so, pymupdf, onnxruntime — bu .so'ların bağımlılıkları da gerekli
TK_SO=$(find /usr/local/lib/python3.12 -name "_tkinter*.so" 2>/dev/null | head -1)
[ -n "$TK_SO" ] && LDD_TARGETS="$LDD_TARGETS $TK_SO"

PYMUPDF_SO=$(find /usr/local/lib/python3.12/site-packages -name "_mupdf*.so" -o -name "fitz*.so" 2>/dev/null | head -1)
[ -n "$PYMUPDF_SO" ] && LDD_TARGETS="$LDD_TARGETS $PYMUPDF_SO"

ONNX_SO=$(find /usr/local/lib/python3.12/site-packages -name "onnxruntime_pybind11_state*.so" 2>/dev/null | head -1)
[ -n "$ONNX_SO" ] && LDD_TARGETS="$LDD_TARGETS $ONNX_SO"

# ldd ile bağımlılıkları çıkar
LIBS_SEEN_FILE=$(mktemp)
for target in $LDD_TARGETS; do
    [ -f "$target" ] || continue
    ldd "$target" 2>/dev/null | grep "=>" | awk '{print $3}' | while read -r lib; do
        [ -f "$lib" ] || continue
        libname=$(basename "$lib")
        grep -q ":$libname:" "$LIBS_SEEN_FILE" && continue
        echo ":$libname:" >> "$LIBS_SEEN_FILE"
        cp -n "$lib" "$APPDIR/usr/lib/" 2>/dev/null || true
    done
done
rm -f "$LIBS_SEEN_FILE"

# ldd çıktısında görünmeyen ama runtime'da gerekli kütüphaneler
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
    /usr/lib/x86_64-linux-gnu/libXmu.so.6
    /usr/lib/x86_64-linux-gnu/libXss.so.1
    /usr/lib/x86_64-linux-gnu/libXxf86vm.so.1
"
for lib in $EXTRA_LIBS; do
    [ -f "$lib" ] && cp -n "$lib" "$APPDIR/usr/lib/" 2>/dev/null || true
done

# Dynamic loader
LOADER=$(ls /lib/x86_64-linux-gnu/ld-linux-x86-64.so.2 /lib64/ld-linux-x86-64.so.2 2>/dev/null | head -1)
[ -n "$LOADER" ] && cp -n "$LOADER" "$APPDIR/usr/lib/" 2>/dev/null || true

LIB_COUNT=$(ls "$APPDIR/usr/lib/"*.so* 2>/dev/null | wc -l)
echo "     • Kütüphaneler: $LIB_COUNT dosya ($(du -sh $APPDIR/usr/lib | cut -f1))"

# ── 4) Fontlar + fontconfig ────────────────────────────────────────────────
echo "── [4/8] Fontlar + fontconfig kopyalanıyor..."
cp -a /usr/share/fonts/* "$APPDIR/usr/share/fonts/" 2>/dev/null || true
cp -a /etc/fonts/fonts.conf "$APPDIR/usr/etc/fonts/" 2>/dev/null || true
cp -a /etc/fonts/local.conf "$APPDIR/usr/etc/fonts/" 2>/dev/null || true
cp -a /etc/fonts/conf.d/*.conf "$APPDIR/usr/etc/fonts/conf.d/" 2>/dev/null || true
FONT_COUNT=$(find "$APPDIR/usr/share/fonts" -name '*.ttf' -o -name '*.otf' 2>/dev/null | wc -l)
echo "     • Fontlar: $FONT_COUNT dosya ($(du -sh $APPDIR/usr/share/fonts | cut -f1))"

# ── 5) ML modelleri (varsa) ───────────────────────────────────────────────
echo "── [5/8] ML modelleri kopyalanıyor..."
for subdir in nltk_data spacy fastembed tiktoken_cache reranker; do
    if [ -d "/app/data/system/$subdir" ]; then
        src_size=$(du -sh "/app/data/system/$subdir" 2>/dev/null | cut -f1)
        cp -a "/app/data/system/$subdir" "$APPDIR/usr/data/system/" 2>/dev/null || true
        echo "     • $subdir: $src_size"
    fi
done

# ── 6) Uygulama kaynak kodu ────────────────────────────────────────────────
echo "── [6/8] Uygulama kaynak kodu kopyalanıyor..."
cp -a /app/src "$APPDIR/usr/src"
echo "     • Kaynak: $(du -sh $APPDIR/usr/src | cut -f1)"

# ── 7) AppRun wrapper ─────────────────────────────────────────────────────
echo "── [7/8] AppRun wrapper yazılıyor..."
cat > "$APPDIR/AppRun" << APPRUN_EOF
#!/bin/bash
# AppImage entrypoint — PDF Chat GUI
# Tüm bağımlılıklar AppImage içinde, host'ta sadece X11 gerekir.

# AppImage mount noktası
HERE="\$(dirname "\$(readlink -f "\${0}")")"

# Kullanıcı veri dizini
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

# Python ortamı (AppImage içinden)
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

# Fontconfig cache (yazılabilir olmalı)
export XDG_CACHE_HOME="\$HOME/.cache/pdf-chat-gui"
mkdir -p "\$XDG_CACHE_HOME/fontconfig"

# Kullanıcı fontları (varsa geçici yere kopyala)
if [ -d "\$USER_DATA_DIR/system/fonts" ] && [ "\$(ls -A "\$USER_DATA_DIR/system/fonts" 2>/dev/null)" ]; then
    FONT_TMP="/tmp/pdf-chat-fonts-\$\$"
    mkdir -p "\$FONT_TMP"
    cp "\$USER_DATA_DIR/system/fonts/"*.ttf "\$USER_DATA_DIR/system/fonts/"*.otf "\$FONT_TMP/" 2>/dev/null || true
    cat > "\$FONT_TMP/local-fonts.conf" << FONTS_CONF
<?xml version="1.0"?>
<!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd">
<fontconfig>
  <dir>\$FONT_TMP</dir>
</fontconfig>
FONTS_CONF
    export FONTCONFIG_PATH="\$HERE/usr/etc/fonts:\$FONT_TMP"
fi

# Çalışma dizini
cd "\$HERE/usr/src"

# Debug modu — env var'ları yazdır, python çalıştır
if [ -n "\${PDFCHAT_DEBUG:-}" ]; then
    echo "═══ PDFCHAT DEBUG ═══"
    echo "  HERE        = \$HERE"
    echo "  PYTHONHOME  = \$PYTHONHOME"
    echo "  PYTHONPATH  = \$PYTHONPATH"
    echo "  LD_LIBRARY_PATH = \$LD_LIBRARY_PATH"
    echo "  Tcl/Tk      = \$TCL_LIBRARY / \$TK_LIBRARY"
    echo "  Python bin  = \$HERE/usr/bin/python3"
    echo "  encodings?  = \$([ -f \$HERE/usr/lib/python3.12/encodings/__init__.py ] && echo OK || echo MISSING)"
    echo "  lib-dynload = \$(ls \$HERE/usr/lib/python3.12/lib-dynload/*.so 2>/dev/null | wc -l) dosya"
    echo "══════════════════════"
fi

# Python'ı çalıştır
exec "\$HERE/usr/bin/python3" "\$HERE/usr/src/${APP_MAIN_FILE}" "\$@"
APPRUN_EOF
chmod +x "$APPDIR/AppRun"

# .desktop dosyası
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

# Basit ikon (PIL varsa, yoksa boş dosya)
if python3 -c "from PIL import Image" 2>/dev/null; then
    python3 -c "
from PIL import Image, ImageDraw
img = Image.new('RGBA', (256, 256), (124, 92, 255, 255))
d = ImageDraw.Draw(img)
d.rectangle([64, 64, 192, 192], fill=(255, 255, 255, 255))
d.text((96, 110), 'PDF', fill=(124, 92, 255, 255))
img.save('$APPDIR/pdf-chat-gui.png')
img.save('$APPDIR/usr/share/icons/hicolor/256x256/apps/pdf-chat-gui.png')
"
else
    # Placeholder ikon — 1x1 şeffaf PNG
    printf '\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\x0d\n-\xb4\x00\x00\x00\x00IEND\xaeB\x60\x82' \
        > "$APPDIR/pdf-chat-gui.png"
    cp "$APPDIR/pdf-chat-gui.png" "$APPDIR/usr/share/icons/hicolor/256x256/apps/"
fi

# ── 8) AppDir'i host'a taşı ────────────────────────────────────────────────
echo "── [8/8] AppDir host'a taşınıyor (appimagetool host'ta çalışacak)..."
mkdir -p /output

# Önce AppDir boyutunu raporla
echo ""
echo "📊 AppDir boyutları:"
du -sh "$APPDIR" 2>/dev/null
echo "    • Python + pip paketleri: $(du -sh $APPDIR/usr/lib/python3.12 2>/dev/null | cut -f1)"
echo "    • Sistem kütüphaneleri   : $(du -sh $APPDIR/usr/lib 2>/dev/null | cut -f1)"
echo "    • Fontlar                : $(du -sh $APPDIR/usr/share/fonts 2>/dev/null | cut -f1)"
echo "    • Modeller               : $(du -sh $APPDIR/usr/data/system 2>/dev/null | cut -f1)"
echo "    • Kaynak kod             : $(du -sh $APPDIR/usr/src 2>/dev/null | cut -f1)"
echo ""

# Eski AppDir'i temizle (varsa)
rm -rf /output/AppDir

# AppDir'i /output altına taşı — host'ta volume ile görünecek
mv "$APPDIR" /output/AppDir

if [ -d /output/AppDir ] && [ -f /output/AppDir/AppRun ]; then
    echo ""
    echo "═══════════════════════════════════════════════════════════════════════════"
    echo "  ✅ APPDIR HAZIR — host'ta appimagetool ile sarılacak"
    echo "═══════════════════════════════════════════════════════════════════════════"
    echo "  📁 AppDir: /output/AppDir"
    echo "  📏 Boyut : $(du -sh /output/AppDir | cut -f1)"
    echo ""
    echo "  Host'ta şimdi appimagetool çalışacak:"
    echo "    appimagetool /output/AppDir /output/pdf-chat-gui-*.AppImage"
    echo "═══════════════════════════════════════════════════════════════════════════"
else
    echo "  ❌ AppDir taşınamadı!"
    exit 1
fi

echo ""
echo "🧹 Container görevi tamamlandı."
