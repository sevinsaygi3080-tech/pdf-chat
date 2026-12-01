# -*- mode: python ; coding: utf-8 -*-
# aday-100: PyInstaller-spec — pdf-chat.exe (wine/Docker-yolu).
# Kullanım: wine 'C:\Python312\python.exe' -m PyInstaller scripts/pdfchat_exe.spec
# Çıktı: dist/pdfchat_exe/pdf-chat.exe (+ _internal klasörü).
import os
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

kok = os.path.abspath(SPECPATH)

datas = []
datas += collect_data_files("customtkinter")      # font/tema-varlıkları
datas += collect_data_files("tkinterweb")         # HTML-izleyici-kaynakları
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
    excludes=["PyMuPDF", "pymupdf", "fitz"],   # F6/F7: exe-ana-ağacı AGPL-sız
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
