#!/usr/bin/env bash
# ══════════════════════════════════════════════════════════════════════════════
#  PRE-BUILD CHECK — build yapmadan önce ortamı doğrula
#
#  Bu script, build_appimage.sh'ı çalıştırmadan önce sistemin hazır
#  olduğunu kontrol eder. Hataları önceden yakalayıp zaman kaybını önler.
#
#  Kullanım:
#    ./pre_build_check.sh
# ══════════════════════════════════════════════════════════════════════════════

set -uo pipefail

PASS=0
FAIL=0
WARN=0

check() {
    local desc="$1"
    local cmd="$2"
    local expected="$3"
    
    if eval "$cmd" >/dev/null 2>&1; then
        echo "  ✅ $desc"
        PASS=$((PASS + 1))
    else
        if [ "$expected" = "warn" ]; then
            echo "  ⚠  $desc (opsiyonel)"
            WARN=$((WARN + 1))
        else
            echo "  ❌ $desc"
            FAIL=$((FAIL + 1))
        fi
    fi
}

echo "═══════════════════════════════════════════════════════════════════════════"
echo "  PRE-BUILD CHECK — Build öncesi ortam doğrulaması"
echo "═══════════════════════════════════════════════════════════════════════════"
echo ""

# ── Sistem ──────────────────────────────────────────────────────────────────
echo "── Sistem ──"
check "Docker kurulu" "command -v docker" "required"
check "Docker daemon çalışıyor" "docker ps" "required"
check "Kullanıcı docker grubunda" 'id -nG | grep -qw docker' "warn"
check "curl kurulu" "command -v curl" "required"
check "unzip kurulu" "command -v unzip" "required"
check "stat komutu çalışıyor" "stat /tmp" "required"
echo ""

# ── Disk alanı ──────────────────────────────────────────────────────────────
echo "── Disk alanı ──"
FREE_GB=$(df -BG "${HOME:-/tmp}" 2>/dev/null | tail -1 | awk '{print $4}' | tr -d 'G')
if [ -n "$FREE_GB" ] && [ "$FREE_GB" -gt 3 ]; then
    echo "  ✅ Disk alanı: ${FREE_GB}GB boş (min 3GB gerekli)"
    PASS=$((PASS + 1))
elif [ -n "$FREE_GB" ]; then
    echo "  ❌ Disk alanı: ${FREE_GB}GB boş (min 3GB gerekli)"
    FAIL=$((FAIL + 1))
else
    echo "  ⚠  Disk alanı kontrol edilemedi"
    WARN=$((WARN + 1))
fi
echo ""

# ── Dosya yapısı ────────────────────────────────────────────────────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "── Dosya yapısı ──"
check "Dockerfile.appimage mevcut" "[ -f ${SCRIPT_DIR}/Dockerfile.appimage ]" "required"
check "appdir_builder.sh mevcut" "[ -f ${SCRIPT_DIR}/appdir_builder.sh ]" "required"
check "build_appimage.sh mevcut" "[ -f ${SCRIPT_DIR}/build_appimage.sh ]" "required"
check "requirements.txt mevcut" "[ -f ${SCRIPT_DIR}/requirements.txt ]" "required"
check "src/ dizini mevcut" "[ -d ${SCRIPT_DIR}/src ]" "required"

# src/ altında uygulama dosyaları
APP_FILES=$(find "${SCRIPT_DIR}/src" -maxdepth 1 -name "pdf_chat_app*.py" 2>/dev/null | wc -l)
if [ "$APP_FILES" -gt 0 ]; then
    echo "  ✅ src/ altında uygulama dosyası bulundu ($APP_FILES adet)"
    PASS=$((PASS + 1))
else
    echo "  ❌ src/ altında pdf_chat_app*.py bulunamadı"
    FAIL=$((FAIL + 1))
fi

# merged_auxiliary_modules.py
check "merged_auxiliary_modules.py mevcut" \
    "[ -f ${SCRIPT_DIR}/src/merged_auxiliary_modules.py ]" "required"
echo ""

# ── İnternet erişimi ────────────────────────────────────────────────────────
echo "── İnternet erişimi ──"
check "GitHub erişimi (appimagetool indirme)" \
    "curl -sI --max-time 5 https://github.com | head -1 | grep -q 'HTTP'" "warn"
check "PyPI erişimi (pip paketleri)" \
    "curl -sI --max-time 5 https://pypi.org | head -1 | grep -q 'HTTP'" "required"
echo ""

# ── requirements.txt kontrolü ───────────────────────────────────────────────
echo "── requirements.txt ──"
if [ -f "${SCRIPT_DIR}/requirements.txt" ]; then
    PKG_COUNT=$(grep -vE "^#|^$" "${SCRIPT_DIR}/requirements.txt" 2>/dev/null | wc -l)
    echo "  ✅ requirements.txt: $PKG_COUNT paket tanımlı"
    PASS=$((PASS + 1))
else
    echo "  ❌ requirements.txt bulunamadı"
    FAIL=$((FAIL + 1))
fi
echo ""

# ── Önceki build artıkları ──────────────────────────────────────────────────
echo "── Önceki build artıkları ──"
if [ -d "${SCRIPT_DIR}/dist" ]; then
    OLD_APPIMAGE=$(find "${SCRIPT_DIR}/dist" -name "*.AppImage" 2>/dev/null | head -1)
    if [ -n "$OLD_APPIMAGE" ]; then
        OLD_SIZE=$(du -sh "$OLD_APPIMAGE" | cut -f1)
        echo "  ⚠  Eski AppImage bulundu: $OLD_SIZE"
        echo "     Silmek için: rm -rf ${SCRIPT_DIR}/dist"
        WARN=$((WARN + 1))
    else
        echo "  ✅ dist/ boş"
        PASS=$((PASS + 1))
    fi
else
    echo "  ✅ dist/ yok (ilk build)"
    PASS=$((PASS + 1))
fi

if [ -d "${SCRIPT_DIR}/.cache" ]; then
    CACHE_SIZE=$(du -sh "${SCRIPT_DIR}/.cache" 2>/dev/null | cut -f1)
    echo "  ⚠  .cache mevcut: $CACHE_SIZE"
    WARN=$((WARN + 1))
fi
echo ""

# ── Özet ────────────────────────────────────────────────────────────────────
echo "═══════════════════════════════════════════════════════════════════════════"
echo "  ÖZET"
echo "═══════════════════════════════════════════════════════════════════════════"
echo "  ✅ Geçti: $PASS"
echo "  ⚠  Uyarı: $WARN (opsiyonel)"
echo "  ❌ Başarısız: $FAIL"
echo ""

if [ $FAIL -gt 0 ]; then
    echo "  ❌ Build'e BAŞLAMAYIN — önce hataları düzeltin!"
    echo ""
    echo "  Yaygın çözümler:"
    echo "    • Docker yok: sudo apt-get install -y docker.io"
    echo "    • Docker daemon: sudo systemctl start docker"
    echo "    • Yetki: sudo usermod -aG docker \$USER (çıkış/giriş gerekir)"
    echo "    • src/ eksik: cp /path/to/pdf_chat_app_v44.py src/"
    exit 1
elif [ $WARN -gt 0 ]; then
    echo "  ⚠  Uyarılar var ama build başlayabilir."
    echo ""
    echo "  Build'i başlat:"
    echo "    ./build_appimage.sh --build-image"
    exit 0
else
    echo "  ✅ Her şey hazır!"
    echo ""
    echo "  Build'i başlat:"
    echo "    ./build_appimage.sh --build-image"
    exit 0
fi
