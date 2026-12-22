#!/usr/bin/env python3
"""Sürüm etiketi ile uygulama sürümünü karşılaştırır.

Kullanım: python3 scripts/surum_etiketi_dogrula.py v3.12.0 [--repo KOK]

Kurallar:
- Etiket `v` ile başlar ve bir sayı ile devam eder (ör. v3.12.0).
- Sürüm `src/pdf_chat_app_v44.py` içindeki `APP_VERSION` ile aynıdır.
- `pdf-chat.sh` içindeki varsayılan `VERSION` değeri de aynıdır.

Başarıda sürüm tek satır olarak yazılır (v olmadan) ve çıkış kodu 0 olur.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

VERSIYON_DOSYASI = Path("src") / "pdf_chat_app_v44.py"
BETIK = Path("pdf-chat.sh")
_ETIKET_DESENI = re.compile(r"^v[0-9][0-9A-Za-z._-]*$")
_APP_SURUM = re.compile(r'^APP_VERSION\s*=\s*"([^"]+)"', re.M)
_BETIK_SURUM = re.compile(r"VERSION=\$\{APP_VERSION:-([^}]+)\}")


def dogrula(kok: Path, etiket: str) -> str:
    """Etiketi denetler; sürümü (v olmadan) döndürür. Hata varsa ValueError."""
    kok = Path(kok)
    if not _ETIKET_DESENI.match(etiket):
        raise ValueError(f"etiket v ile başlayan bir sürüm olmalı: {etiket}")
    surum = etiket[1:]
    try:
        app_metin = (kok / VERSIYON_DOSYASI).read_text(encoding="utf-8")
    except OSError as hata:
        raise ValueError(f"{VERSIYON_DOSYASI} okunamadı: {hata}") from hata
    eslesme = _APP_SURUM.search(app_metin)
    if not eslesme:
        raise ValueError(f"{VERSIYON_DOSYASI} içinde APP_VERSION bulunamadı")
    app_surum = eslesme.group(1)
    if surum != app_surum:
        raise ValueError(
            f"etiket sürümü ({surum}) APP_VERSION ({app_surum}) ile uyuşmuyor")
    try:
        betik_metin = (kok / BETIK).read_text(encoding="utf-8")
    except OSError as hata:
        raise ValueError(f"{BETIK} okunamadı: {hata}") from hata
    betik_eslesme = _BETIK_SURUM.search(betik_metin)
    if betik_eslesme and betik_eslesme.group(1) != app_surum:
        raise ValueError(
            f"{BETIK} varsayılan VERSION ({betik_eslesme.group(1)}) "
            f"APP_VERSION ({app_surum}) ile uyuşmuyor")
    return surum


def main(argv: list[str] | None = None) -> int:
    ayar = argparse.ArgumentParser(description=__doc__)
    ayar.add_argument("etiket")
    ayar.add_argument("--repo", type=Path,
                      default=Path(__file__).resolve().parents[1])
    secenek = ayar.parse_args(argv)
    try:
        surum = dogrula(secenek.repo, secenek.etiket)
    except ValueError as hata:
        print(f"HATA: {hata}", file=sys.stderr)
        return 1
    print(surum)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
