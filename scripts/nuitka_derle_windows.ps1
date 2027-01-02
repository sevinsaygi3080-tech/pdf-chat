# aday-97: Nuitka-Windows-EXE (yalnız-Windows'ta-çalışır; cross-compile-YOK).
# Kullanım (Windows-PC, Python-3.12-x64 + MSVC-veya-mingw64):
#   pip install -r requirements.txt -r requirements-build.txt
#   powershell -ExecutionPolicy Bypass -File scripts\nuitka_derle_windows.ps1
# Çıktı: dist\nuitka\pdf-chat.exe (+ bağımlılık-klasörü; standalone).
$ErrorActionPreference = "Stop"
$Kok = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$Giris = Join-Path $Kok "src\pdf_chat_app_v44.py"
$Cikti = Join-Path $Kok "dist\nuitka"
$Kaynaklar = Join-Path $Kok "src\resources"
Write-Host "== Nuitka Windows derlemesi basliyor =="
python -m nuitka `
  --standalone `
  --enable-plugin=tk-inter `
  --include-package-data=customtkinter `
  --include-package-data=tkinterweb `
  --include-package-data=zeyrek `
  --include-module=zeyrek_combined `
  --include-data-dir="$Kaynaklar=resources" `
  --include-package=mistune `
  --include-package=pygments `
  --include-package=huggingface_hub `
  --include-data-files="$Kok\LICENSE=LICENSE" `
  --include-data-files="$Kok\THIRD_PARTY_NOTICES.md=THIRD_PARTY_NOTICES.md" `
  --windows-console-mode=disable `
  --output-dir="$Cikti" `
  --output-filename=pdf-chat.exe `
  --jobs=$env:NUMBER_OF_PROCESSORS `
  $Giris
Write-Host "== Bitti: $Cikti =="
Write-Host "Not: PDFCHAT_DATA_ROOT ile veri-dizini verilir; tesseract OCR"
Write-Host "kullanilacaksa sistem-kurulumu ayri yapilir."
