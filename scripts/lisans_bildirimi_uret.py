#!/usr/bin/env python3
"""THIRD_PARTY_NOTICES.md üretir ve kurulu meta veriyle güncelliğini denetler.

Kullanım:
    python3 scripts/lisans_bildirimi_uret.py
    python3 scripts/lisans_bildirimi_uret.py --kontrol
"""
from __future__ import annotations

import argparse
import difflib
import re
import sys
from importlib import metadata
from pathlib import Path
from typing import Callable

from packaging.markers import default_environment
from packaging.requirements import Requirement

KOK = Path(__file__).resolve().parents[1]
CIKTI = KOK / "THIRD_PARTY_NOTICES.md"
_ISTEK = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)([<>=!~].*)?$")
_AD = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)")

# Kurulu meta verisi eksik veya isteğe bağlı ortamda bulunmayan paketler için
# yedek lisans bilgisi. Yeni bir paket eklendiğinde burayı güncelleyin.
_YEDEK_LISANS = {
    "pymupdf4llm": "AGPL-3.0 (PyMuPDF bağımlılığı)",
    "pymupdf": "AGPL-3.0 (veya Artifex ticari lisansı)",
    "pymupdf-layout": "AGPL-3.0 (PyMuPDF bileşeni)",
    "fpdf2": "LGPL-3.0-only",
    "pytesseract": "Apache-2.0",
    "rapidfuzz": "MIT",
    "ebooklib": "AGPLv3+",
    "py-rust-stemmers": "MIT",
    "colorama": "BSD-3-Clause",
    "pywin32-ctypes": "BSD-3-Clause",
    "win32-setctime": "MIT",
}

_ISTEGE_GECISLI = {
    "fonttools": "MIT",
    "pymupdf": "AGPL-3.0 (veya Artifex ticari lisansı)",
    "pymupdf-layout": "AGPL-3.0 (PyMuPDF bileşeni)",
}

_CEKIRDEK_BILESENLER = (
    ("python", "Python Software Foundation License (PSF-2.0)",
     "Çekirdek çalışma zamanı"),
    ("tcl-tk", "BSD benzeri (Tcl/Tk)", "Tk arayüzü"),
    ("dejavu-fonts", "Bitstream Vera / DejaVu", "Yazı tipleri"),
    ("libX11", "MIT", "AppImage paylaşımlı kitaplık"),
    ("libXext", "MIT", "AppImage paylaşımlı kitaplık"),
    ("libXrender", "MIT", "AppImage paylaşımlı kitaplık"),
    ("libXft", "MIT", "AppImage paylaşımlı kitaplık"),
    ("libfontconfig", "MIT benzeri", "AppImage paylaşımlı kitaplık"),
    ("libfreetype", "FreeType License (FTL) veya GPL-2.0", "AppImage paylaşımlı kitaplık"),
    ("libGL", "MIT", "AppImage paylaşımlı kitaplık"),
    ("libglib-2.0", "LGPL-2.1-or-later", "AppImage paylaşımlı kitaplık"),
    ("libgomp", "GPL-3.0-or-later (GCC Runtime Library Exception)",
     "AppImage paylaşımlı kitaplık"),
)

_OCR_ARACLARI = (
    ("tesseract-ocr", "Apache-2.0", "Yalnız OCR etkin derlemede paketlenir"),
    ("poppler", "GPL-2.0-or-later", "Yalnız OCR etkin derlemede paketlenir"),
)

_HUCRE_TABLOSU = str.maketrans({
    "|": r"\|",
    "\\": r"\\",
    "[": "&#91;",
    "]": "&#93;",
    "<": "&lt;",
    ">": "&gt;",
    "`": "&#96;",
    "*": "&#42;",
    "_": "&#95;",
    "~": "&#126;",
})


def _norm(ad: str) -> str:
    return re.sub(r"[-_.]+", "-", ad).lower()


def _hucre(metin: str) -> str:
    return str(metin).translate(_HUCRE_TABLOSU)


def _dogrudan(yol: Path) -> list[str]:
    if not yol.is_file():
        return []
    adlar: list[str] = []
    for ham in yol.read_text(encoding="utf-8").splitlines():
        satir = ham.split("#", 1)[0].strip()
        if not satir or satir.startswith("-"):
            continue
        eslesme = _ISTEK.match(satir)
        if eslesme:
            adlar.append(eslesme.group(1))
    return adlar


def _kisalt(metin: str) -> str:
    ilk = next((s.strip() for s in metin.splitlines() if s.strip()), "")
    if len(ilk) <= 100:
        return ilk
    return ilk[:97] + "..."


def _hedef_ortamlari() -> list[dict[str, str]]:
    linux = default_environment()
    windows = dict(linux)
    windows.update({
        "os_name": "nt",
        "sys_platform": "win32",
        "platform_system": "Windows",
        "platform_machine": "AMD64",
        "platform_release": "10",
        "platform_version": "10.0",
    })
    return [linux, windows]


def _lisans_sec(ad: str, ifade: str, metin: str,
                siniflar: list[str]) -> tuple[str, bool]:
    ifade = (ifade or "").strip()
    if ifade:
        return ifade, True
    metin = (metin or "").strip()
    if (metin and metin.upper() not in {"UNKNOWN", "NONE"}
            and not metin.startswith("Copyright") and len(metin) <= 80):
        return _kisalt(metin), False
    if siniflar:
        etiketler: list[str] = []
        for sinif in siniflar:
            etiket = sinif.split(" :: ")[-1].strip()
            if etiket and etiket not in etiketler:
                etiketler.append(etiket)
        return ", ".join(etiketler), False
    if metin and not metin.startswith("Copyright"):
        return _kisalt(metin), False
    return _YEDEK_LISANS.get(_norm(ad), "(meta-verisi-boş)"), False


def _lisans(ad: str, dist: object | None) -> str:
    if dist is None:
        return _YEDEK_LISANS.get(_norm(ad), "(meta-verisi-boş)")
    veri = dist.metadata
    siniflar = [
        c for c in (veri.get_all("Classifier") or [])
        if c.startswith("License ::")
    ]
    metin, _ = _lisans_sec(
        ad,
        veri.get("License-Expression") or "",
        veri.get("License") or "",
        siniflar,
    )
    return metin


def _kapsam(dogrudan: list[str], dist_fn: Callable[[str], object]) -> dict:
    bulunan: dict[str, dict] = {}
    kuyruk = list(dogrudan)
    ortamlar = _hedef_ortamlari()
    while kuyruk:
        ad = kuyruk.pop(0)
        anahtar = _norm(ad)
        if anahtar in bulunan:
            continue
        try:
            dist = dist_fn(ad)
        except metadata.PackageNotFoundError:
            dist = None
        if dist is None:
            bulunan[anahtar] = {"ad": ad, "dist": None}
            continue
        ad_gosterim = dist.metadata.get("Name") or ad
        bulunan[anahtar] = {"ad": ad_gosterim, "dist": dist}
        for gereksinim in dist.requires or []:
            try:
                istek = Requirement(gereksinim)
            except Exception:
                eslesme = _AD.match(gereksinim.strip())
                if eslesme:
                    kuyruk.append(eslesme.group(1))
                continue
            if istek.marker and not any(
                    istek.marker.evaluate(ortam) for ortam in ortamlar):
                continue
            kuyruk.append(istek.name)
    return bulunan


def _tablo(satirlar: list[tuple[str, str]]) -> list[str]:
    if not satirlar:
        return ["(yok)", ""]
    cikti = ["| Paket | Lisans |", "|---|---|"]
    for ad, lisans in satirlar:
        cikti.append(f"| {_hucre(ad)} | {_hucre(lisans)} |")
    return cikti + [""]


def _bilesen_tablosu(satirlar: tuple[tuple[str, str, str], ...]) -> list[str]:
    cikti = ["| Bileşen | Lisans | Not |", "|---|---|---|"]
    for ad, lisans, not_ in satirlar:
        cikti.append(f"| {_hucre(ad)} | {_hucre(lisans)} | {_hucre(not_)} |")
    return cikti + [""]


def icerik_uret(kok: Path = KOK,
                dist_fn: Callable[[str], object] = metadata.distribution) -> str:
    zorunlu_adlar = _dogrudan(kok / "requirements.txt")
    istege_adlar = _dogrudan(kok / "requirements-optional.txt")
    zorunlu = _kapsam(zorunlu_adlar, dist_fn)
    zorunlu_dogrudan = {_norm(ad) for ad in zorunlu_adlar}
    zorunlu_tablo = []
    for anahtar, kayit in sorted(zorunlu.items()):
        if anahtar in zorunlu_dogrudan:
            zorunlu_tablo.append((kayit["ad"], _lisans(kayit["ad"], kayit["dist"])))
    gecisli_tablo = []
    for anahtar, kayit in sorted(zorunlu.items()):
        if anahtar not in zorunlu_dogrudan:
            gecisli_tablo.append((kayit["ad"], _lisans(kayit["ad"], kayit["dist"])))

    istege = _kapsam(istege_adlar, dist_fn)
    istege_dogrudan = {_norm(ad) for ad in istege_adlar}
    istege_tablo = []
    for ad in sorted(istege_adlar, key=_norm):
        lisans = _YEDEK_LISANS.get(_norm(ad))
        if lisans is None:
            lisans = _lisans(ad, istege.get(_norm(ad), {}).get("dist"))
        istege_tablo.append((ad, lisans))
    istege_gecisli: dict[str, tuple[str, str]] = {}
    for anahtar, kayit in istege.items():
        if anahtar not in zorunlu and anahtar not in istege_dogrudan:
            istege_gecisli[anahtar] = (
                kayit["ad"], _lisans(kayit["ad"], kayit["dist"]))
    for ad, lisans in _ISTEGE_GECISLI.items():
        istege_gecisli[_norm(ad)] = (ad, lisans)
    istege_gecisli_tablo = [
        istege_gecisli[anahtar] for anahtar in sorted(istege_gecisli)
    ]

    satirlar = [
        "# ÜÇÜNCÜ TARAF BİLDİRİMLERİ (THIRD PARTY NOTICES)",
        "",
        "Bu dosya kurulu Python paketlerinin meta verilerinden",
        "`scripts/lisans_bildirimi_uret.py` ile üretilir. Yenilemek ve",
        "doğrulamak için:",
        "",
        "```bash",
        "python3 scripts/lisans_bildirimi_uret.py",
        "python3 scripts/lisans_bildirimi_uret.py --kontrol",
        "```",
        "",
        "## Zorunlu bağımlılıklar (requirements.txt)",
        "",
        "### Doğrudan",
        "",
        *_tablo(zorunlu_tablo),
        "### Geçişli",
        "",
        *_tablo(gecisli_tablo),
        "## Paketlenen ikili bileşenler",
        "",
        "Linux AppImage ve Windows EXE'ye giren çekirdek bileşenler aşağıdadır.",
        "Paylaşımlı kitaplıklar platforma göre değişebilir; yalnız paketlenenler",
        "dağıtılır.",
        "",
        *_bilesen_tablosu(_CEKIRDEK_BILESENLER),
        "## OCR sistem araçları",
        "",
        "Bu araçlar yalnız OCR etkinleştirilerek derlendiğinde paketlenir;",
        "varsayılan derlemede bulunmaz.",
        "",
        *_bilesen_tablosu(_OCR_ARACLARI),
        "## İsteğe bağlı bağımlılıklar (requirements-optional.txt — yalnız istekle kurulur)",
        "",
        "### Doğrudan",
        "",
        *_tablo(istege_tablo),
        "### Geçişli",
        "",
        *_tablo(istege_gecisli_tablo),
        "### AGPL NOTU",
        "",
        "İsteğe bağlı listede AGPL bileşen vardır ve bunlar yalnız kullanıcı",
        "bilinçli olarak kurarsa ortamda bulunur: `pymupdf4llm` ve bağımlılığı",
        "**PyMuPDF — AGPL-3.0** ile `EbookLib` (**AGPLv3+**).",
        "Zorunlu bağımlılık ağacında AGPL bileşen yoktur.",
        "",
    ]
    return "\n".join(satirlar)


def kontrol(kok: Path = KOK,
            dist_fn: Callable[[str], object] = metadata.distribution) -> tuple[bool, str]:
    yol = kok / "THIRD_PARTY_NOTICES.md"
    beklenen = icerik_uret(kok, dist_fn)
    if not yol.is_file():
        return False, f"{yol} bulunamadı"
    mevcut = yol.read_text(encoding="utf-8")
    if mevcut == beklenen:
        return True, ""
    fark = "".join(difflib.unified_diff(
        mevcut.splitlines(keepends=True),
        beklenen.splitlines(keepends=True),
        fromfile="THIRD_PARTY_NOTICES.md",
        tofile="üretilen",
    ))
    return False, fark


def main(argv: list[str] | None = None) -> int:
    ayar = argparse.ArgumentParser(description=__doc__)
    ayar.add_argument("--kontrol", action="store_true",
                      help="Dosyayı değiştirmeden güncel mi diye denetle")
    secenek = ayar.parse_args(argv)
    if secenek.kontrol:
        uygun, fark = kontrol()
        if uygun:
            print("THIRD_PARTY_NOTICES.md güncel.")
            return 0
        print("HATA: THIRD_PARTY_NOTICES.md güncel değil. "
              "`python3 scripts/lisans_bildirimi_uret.py` ile yenileyin.",
              file=sys.stderr)
        if fark:
            print(fark, file=sys.stderr)
        return 1
    CIKTI.write_text(icerik_uret(), encoding="utf-8")
    print("THIRD_PARTY_NOTICES.md güncellendi.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
