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

# İsteğe bağlı/lisans meta verisi eksik kalan bilinen paketler için yedek.
_YEDEK_LISANS = {
    "pymupdf4llm": "AGPL-3.0 (PyMuPDF bağımlılığı)",
    "pymupdf-layout": "AGPL-3.0 (PyMuPDF bileşeni)",
    "fpdf2": "LGPL-3.0-only",
    "pytesseract": "Apache-2.0",
    "rapidfuzz": "MIT",
    "ebooklib": "AGPLv3+",
    "py-rust-stemmers": "MIT",
}

_YEREL_BILESENLER = (
    ("python", "Python Software Foundation License (PSF-2.0)",
     "Çalışma zamanı"),
    ("tcl-tk", "BSD benzeri (Tcl/Tk)", "Tk arayüzü"),
    ("dejavu-fonts", "Bitstream Vera / DejaVu", "Yazı tipleri"),
    ("tesseract-ocr", "Apache-2.0", "İsteğe bağlı OCR"),
    ("poppler", "GPL-2.0-or-later", "İsteğe bağlı OCR araçları"),
)


def _norm(ad: str) -> str:
    return re.sub(r"[-_.]+", "-", ad).lower()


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


def _lisans(ad: str, dist: object | None) -> str:
    if dist is not None:
        veri = dist.metadata
        lexp = (veri.get("License-Expression") or "").strip()
        if lexp:
            return lexp
        deger = (veri.get("License") or "").strip()
        if (deger and deger.upper() not in {"UNKNOWN", "NONE"}
                and not deger.startswith("Copyright") and len(deger) <= 80):
            return _kisalt(deger)
        siniflar = [
            c for c in (veri.get_all("Classifier") or [])
            if c.startswith("License ::")
        ]
        if siniflar:
            return siniflar[-1].split(" :: ")[-1]
        if deger and not deger.startswith("Copyright"):
            return _kisalt(deger)
    return _YEDEK_LISANS.get(_norm(ad), "(meta-verisi-boş)")


def _kapsam(dogrudan: list[str], dist_fn: Callable[[str], object]) -> dict:
    bulunan: dict[str, dict] = {}
    kuyruk = list(dogrudan)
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
            if istek.marker and not istek.marker.evaluate(default_environment()):
                continue
            kuyruk.append(istek.name)
    return bulunan


def _tablo(satirlar: list[tuple[str, str]]) -> list[str]:
    if not satirlar:
        return ["(yok)", ""]
    cikti = ["| Paket | Lisans |", "|---|---|"]
    for ad, lisans in satirlar:
        cikti.append(f"| {ad} | {lisans.replace('|', '/')} |")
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

    istege_tablo = []
    for ad in sorted(istege_adlar, key=_norm):
        try:
            dist = dist_fn(ad)
        except metadata.PackageNotFoundError:
            dist = None
        gosterim = ad
        if dist is not None:
            gosterim = dist.metadata.get("Name") or ad
        istege_tablo.append((gosterim, _lisans(gosterim, dist)))

    yerel = [
        (ad, lisans, not_)
        for ad, lisans, not_ in _YEREL_BILESENLER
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
        "| Bileşen | Lisans | Not |",
        "|---|---|---|",
        *[f"| {ad} | {lisans} | {not_} |" for ad, lisans, not_ in yerel],
        "",
        "## İsteğe bağlı bağımlılıklar (requirements-optional.txt — yalnız istekle kurulur)",
        "",
        "### Doğrudan",
        "",
        *_tablo(istege_tablo),
        "### AGPL NOTU",
        "",
        "İsteğe bağlı listede AGPL bileşen vardır ve bunlar yalnız kullanıcı",
        "bilinçli olarak kurarsa ortamda bulunur: `pymupdf4llm` (kendi",
        "bağımlılığı **PyMuPDF — AGPL-3.0**) ve `EbookLib` (**AGPLv3+**).",
        "Zorunlu bağımlılık ağacında AGPL bileşen yoktur.",
        "",
    ]
    return "\n".join(satirlar)


def sbom_paketleri(kok: Path = KOK,
                   dist_fn: Callable[[str], object] = metadata.distribution) -> list[dict[str, str]]:
    zorunlu = _dogrudan(kok / "requirements.txt")
    istege = _dogrudan(kok / "requirements-optional.txt")
    kapsam = _kapsam(zorunlu + istege, dist_fn)
    sonuc = []
    for _, kayit in sorted(kapsam.items()):
        dist = kayit["dist"]
        surum = dist.version if dist is not None else "bilinmiyor"
        sonuc.append({
            "ad": kayit["ad"],
            "surum": surum,
            "lisans": _lisans(kayit["ad"], dist),
        })
    return sonuc


def yerel_bilesenler() -> list[dict[str, str]]:
    return [
        {"ad": ad, "lisans": lisans, "not": not_}
        for ad, lisans, not_ in _YEREL_BILESENLER
    ]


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
