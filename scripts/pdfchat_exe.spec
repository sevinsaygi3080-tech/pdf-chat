# -*- mode: python ; coding: utf-8 -*-
# aday-100: PyInstaller-spec — pdf-chat.exe (wine/Docker-yolu).
# Kullanım: wine 'C:\Python312\python.exe' -m PyInstaller scripts/pdfchat_exe.spec
# Çıktı: dist/pdfchat_exe/pdf-chat.exe (+ _internal klasörü).
import os
import re
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

# SPECPATH = spec'in dizini (scripts/) — proje-kökü bir üstü (2026-12-17:
# ilk gerçek-koşumda 'scripts/src/... not found' ile yakalandı; spec bu
# değişikliğe dek hiç uçtan-uca koşmamıştı).
kok = os.path.abspath(os.path.join(SPECPATH, ".."))

datas = []
datas += collect_data_files("customtkinter")      # font/tema-varlıkları
datas += collect_data_files("tkinterweb")         # HTML-izleyici-kaynakları
datas += collect_data_files("zeyrek")             # tr/phonetics kaynak-txt'leri
datas += [(os.path.join(kok, "src", "resources"), "resources")]  # zeyrek_combined sözlükleri
# MIT lisans metni ve üçüncü taraf bildirimleri EXE dağıtımıyla birlikte gelir.
datas += [(os.path.join(kok, "LICENSE"), "."),
          (os.path.join(kok, "THIRD_PARTY_NOTICES.md"), ".")]
# Gömülü commit damgası: AppImage'daki usr/src/BUILD-COMMIT gibi, EXE de
# _internal/BUILD-COMMIT taşır; _build_commit() __file__ yanından okur.
_bc = os.environ.get("PDFCHAT_BUILD_COMMIT", "").strip().lower()
if re.fullmatch(r"[0-9a-f]{7,40}", _bc):
    _bc_yol = os.path.join(kok, "build", "BUILD-COMMIT")
    os.makedirs(os.path.dirname(_bc_yol), exist_ok=True)
    with open(_bc_yol, "w", encoding="utf-8", newline="\n") as _f:
        _f.write(_bc + "\n")
    datas.append((_bc_yol, "."))
# (2026-12-17 EXE-dumanı: turkish-letter-names.txt paket-dışı kalınca
#  FileNotFoundError ile açılış ölüyordu)
hidden = []
hidden += collect_submodules("pdfchat_fitz_compat")
hidden += collect_submodules("pdfchat_pdfium_compat")
hidden += collect_submodules("pdfchat_finans_dogrulama")   # aday-98
hidden += collect_submodules("pdfchat_formul_atolyesi")    # aday-99
hidden += collect_submodules("pdfchat_table_evidence")

a = Analysis(
    [os.path.join(kok, "src", "pdf_chat_app_v44.py")],
    pathex=[os.path.join(kok, "src")],
    binaries=[],
    datas=datas,
    hiddenimports=hidden,
    hookspath=[],
    runtime_hooks=[],
    excludes=["PyMuPDF", "pymupdf", "fitz", "darkdetect._mac_detect",
              "keyring.backends.macOS"],
    # macOS-özel modüller PyInstaller 6.22 taramasında RuntimeError'a düşüyor
    # (2026-12-17 koşumları; Windows/Linux yolları etkilenmez).
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="pdf-chat",
    debug=False,
    console=False,            # GUI: konsol-penceresi-yok
    icon=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="pdfchat_exe",
)
