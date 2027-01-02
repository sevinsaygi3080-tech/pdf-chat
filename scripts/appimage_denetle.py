#!/usr/bin/env python3
"""Release öncesi AppImage içerik ve boyut kapısı.

Paketi geçici bir dizine açar; zorunlu çalışma zamanı dosyalarını, bayt-kod
önbelleği bulunmamasını ve üst boyut sınırını denetler.

Kullanım: python3 scripts/appimage_denetle.py <AppImage> [--max-mb 256]
"""
from __future__ import annotations

import argparse
import mmap
import shutil
import subprocess
import sys
import tempfile
from defusedxml import ElementTree as ET
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
VARSAYILAN_MAX_MB = 256
ZORUNLU_YOLLAR = (
    "AppRun",
    "pdf-chat.desktop",
    "usr/bin/python3.12",
    "usr/src/pdf_chat_app_v44.py",
    "usr/src/pdfchat_version.py",
    "usr/src/pdfchat_models.py",
    "usr/src/merged_auxiliary_modules.py",
    "usr/lib/python3.12/site-packages/customtkinter",
    "usr/lib/python3.12/site-packages/fastembed",
    "usr/lib/python3.12/site-packages/pypdfium2",
    "usr/lib/python3.12/site-packages/scipy",
    "usr/lib/python3.12/site-packages/ctranslate2",
    "usr/lib/python3.12/site-packages/nltk",
    "usr/share/pdfchat/nltk-data/tokenizers/punkt_tab/turkish/ortho_context.tab",
    "usr/share/pdfchat/nltk-data/corpora/stopwords/turkish",
    "usr/share/tiktoken/9b5ad71b2ce5302211f9c61530b329a4922fc6a4",
    "usr/share/pdfchat/migrate-data-dirs",
    "usr/share/doc/pdf-chat/LICENSE",
    "usr/share/doc/pdf-chat/THIRD_PARTY_NOTICES.md",
    "usr/share/metainfo/pdf-chat.appdata.xml",
)


class DenetimHatasi(RuntimeError):
    """AppImage denetiminde kullanıcıya gösterilecek hata."""


def boyut_denetle(boyut: int, max_bytes: int) -> None:
    if boyut > max_bytes:
        raise DenetimHatasi(
            f"AppImage boyut sınırını aşıyor: {boyut / (1024 * 1024):.1f} MiB "
            f"> {max_bytes / (1024 * 1024):.0f} MiB")


def icerik_denetle(kok: Path) -> None:
    kok = Path(kok)
    eksik = [yol for yol in ZORUNLU_YOLLAR if not (kok / yol).exists()]
    if eksik:
        raise DenetimHatasi("AppImage zorunlu dosyaları eksik: " + ", ".join(eksik))
    for yol, kaynak in (
        ("usr/share/doc/pdf-chat/LICENSE", "LICENSE"),
        ("usr/share/doc/pdf-chat/THIRD_PARTY_NOTICES.md", "THIRD_PARTY_NOTICES.md"),
    ):
        icerik = (kok / yol).read_text(encoding="utf-8", errors="replace")
        beklenen = (KOK / kaynak).read_text(encoding="utf-8", errors="replace")
        if icerik != beklenen:
            raise DenetimHatasi(
                f"AppImage {Path(yol).name} kaynak {kaynak} ile eşleşmiyor")
    try:
        agac = ET.parse(kok / "usr/share/metainfo/pdf-chat.appdata.xml")
    except ET.ParseError as exc:
        raise DenetimHatasi("AppImage AppStream meta verisi geçersiz XML") from exc
    lisans_elemani = agac.getroot().find("project_license")
    if lisans_elemani is None or (lisans_elemani.text or "").strip() != "MIT":
        raise DenetimHatasi("AppImage AppStream lisansı MIT değil")
    pycache = sorted(
        str(yol.relative_to(kok)) for yol in kok.rglob("__pycache__")
        if yol.is_dir())
    if pycache:
        raise DenetimHatasi(
            "AppImage içinde __pycache__ var: " + ", ".join(pycache[:5]))
    pyc = sorted(
        str(yol.relative_to(kok)) for yol in kok.rglob("*.pyc"))
    if pyc:
        raise DenetimHatasi("AppImage içinde .pyc dosyası var: " + ", ".join(pyc[:5]))


def _squashfs_offslari(yol: Path):
    if yol.stat().st_size < 4:
        return
    with yol.open("rb") as dosya, mmap.mmap(
            dosya.fileno(), 0, access=mmap.ACCESS_READ) as bellek:
        konum = bellek.find(b"hsqs")
        while konum != -1:
            yield konum
            konum = bellek.find(b"hsqs", konum + 4)


def _appimage_cikar(yol: Path, gecici: Path) -> Path:
    arac = shutil.which("unsquashfs")
    if not arac:
        raise DenetimHatasi(
            "unsquashfs bulunamadı; AppImage doğrulaması için squashfs-tools kurun")
    son_hata = ""
    for ofset in _squashfs_offslari(yol):
        kok = gecici / "squashfs-root"
        if kok.exists():
            shutil.rmtree(kok)
        r = subprocess.run(
            [arac, "-no-progress", "-o", str(ofset), "-d", str(kok), str(yol)],
            capture_output=True, text=True, timeout=300,
        )
        if r.returncode == 0 and kok.is_dir():
            return kok
        son_hata = (r.stderr or r.stdout).strip()
    raise DenetimHatasi(
        "AppImage açılamadı: " + (son_hata or "geçerli SquashFS bulunamadı")[:300])


def appimage_denetle(yol: Path, max_mb: int = VARSAYILAN_MAX_MB) -> None:
    yol = Path(yol).resolve()
    if not yol.is_file():
        raise DenetimHatasi(f"AppImage dosyası yok: {yol}")
    boyut_denetle(yol.stat().st_size, int(max_mb) * 1024 * 1024)
    with tempfile.TemporaryDirectory(prefix="pdfchat-appimage-denetim-") as gecici:
        kok = _appimage_cikar(yol, Path(gecici))
        icerik_denetle(kok)
    print(f"AppImage denetimi OK: {yol.name} ({yol.stat().st_size / (1024 * 1024):.1f} MiB)")


def main(argv: list[str] | None = None) -> int:
    ayar = argparse.ArgumentParser(description=__doc__)
    ayar.add_argument("appimage", type=Path)
    ayar.add_argument("--max-mb", type=int, default=VARSAYILAN_MAX_MB)
    secenek = ayar.parse_args(argv)
    try:
        appimage_denetle(secenek.appimage, secenek.max_mb)
    except (DenetimHatasi, OSError, subprocess.SubprocessError) as hata:
        print(f"HATA: {hata}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
