#!/usr/bin/env bash
# aday-97: Nuitka-derleme (Linux-standalone). Windows-EXE için:
#   scripts/nuitka_derle_windows.ps1 (Windows-PC) veya
#   .github/workflows/nuitka-windows-exe.yml (CI; windows-latest).
# NEDEN-CROSS-COMPILE-YOK: Nuitka/PyInstaller hedef-platformda derlenir
# (resmî pozisyon; Linux'tan-Windows-exe-üretilemez — dis-rapor-aday-97).
# Kullanım:
#   scripts/nuitka_derle.sh             # standalone (klasör)
#   scripts/nuitka_derle.sh --onefile   # tek-dosya (yavaş-amaçlı)
# Gereksinim: pip install -r requirements.txt -r requirements-build.txt
#             (nuitka + gcc/MSVC; Windows'ta MSVC veya mingw64)
set -euo pipefail
KOK="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GIRIS="$KOK/src/pdf_chat_app_v44.py"
CIKTI="$KOK/dist/nuitka"
EK=()
if [[ "${1:-}" == "--onefile" ]]; then
  EK+=(--onefile)
fi
echo "══ Nuitka derlemesi başlıyor (standalone) ══"
echo "Giriş: $GIRIS"
python3 -m nuitka \
  --standalone \
  --enable-plugin=tk-inter \
  --include-package-data=customtkinter \
  --include-package-data=tkinterweb \
  --include-package-data=zeyrek \
  --include-module=zeyrek_combined \
  --include-data-dir="$KOK/src/resources=resources" \
  --include-package=mistune \
  --include-package=pygments \
  --include-package=huggingface_hub \
  --include-data-files="$KOK/LICENSE=LICENSE" \
  --include-data-files="$KOK/THIRD_PARTY_NOTICES.md=THIRD_PARTY_NOTICES.md" \
  --output-dir="$CIKTI" \
  --output-filename=pdf-chat-nuitka \
  --jobs="$(nproc)" \
  "${EK[@]}" \
  "$GIRIS"
echo "══ Bitti: $CIKTI ══"
# aday-117 bayrakları: zeyrek resources + vendor-modül + uygulama resources/
# + mistune/pygments/huggingface_hub (Dockerfile.nuitka ile aynı set).
echo "Not: çalışma-verisi PDFCHAT_DATA_ROOT ile verilir (belge/OCR/oturum"
echo "dizini); Docker-/data-mount mantığı bu-ikili-için-geçerli-değildir."
