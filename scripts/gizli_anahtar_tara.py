#!/usr/bin/env python3
"""Repo'da açığa çıkmış gizli anahtarları tarar.

Kullanım:
    python3 scripts/gizli_anahtar_tara.py           # tara, bulursa exit 1
    python3 scripts/gizli_anahtar_tara.py --yol .   # başka kök
"""
from __future__ import annotations

import argparse
import fnmatch
import re
import sys
from pathlib import Path

_DESENLER = (
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"gho_[A-Za-z0-9]{20,}"),
    re.compile(r"ghu_[A-Za-z0-9]{20,}"),
    re.compile(r"ghs_[A-Za-z0-9]{20,}"),
    re.compile(r"ghr_[A-Za-z0-9]{20,}"),
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"AIza[0-9A-Za-z_-]{35}"),
)

_GIZLI_DOSYALAR = ("settings.toml",)
_GIZLI_DESENLER = (".pdfchat-settings-*",)

_ATLANAN_DIZINLER = {
    ".git", ".venv", "dist", "build", "ci-sonuclari", "node_modules",
    "__pycache__",
}


def _atla_yol(yol: Path, kok: Path) -> bool:
    try:
        parcalar = yol.relative_to(kok).parts
    except ValueError:
        return False
    return any(p in _ATLANAN_DIZINLER for p in parcalar)


def tara(kok: Path) -> list[str]:
    bulgular: list[str] = []
    for dosya in kok.rglob("*"):
        if not dosya.is_file():
            continue
        if _atla_yol(dosya, kok):
            continue
        if dosya.name in _GIZLI_DOSYALAR:
            bulgular.append(f"GİZLİ DOSYA: {dosya.relative_to(kok)}")
            continue
        for desen in _GIZLI_DESENLER:
            if fnmatch.fnmatch(dosya.name, desen):
                bulgular.append(f"GİZLİ DOSYA: {dosya.relative_to(kok)}")
                break
        else:
            try:
                metin = dosya.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for desen in _DESENLER:
                if desen.search(metin):
                    bulgular.append(
                        f"ANAHTAR: {dosya.relative_to(kok)} ({desen.pattern})")
                    break
    return bulgular


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--yol", default=".")
    args = parser.parse_args(argv[1:])
    kok = Path(args.yol).resolve()
    bulgular = tara(kok)
    if bulgular:
        for b in bulgular:
            print(b, file=sys.stderr)
        print(f"HATA: {len(bulgular)} gizli anahtar/dosya bulundu.", file=sys.stderr)
        return 1
    print("OK: gizli anahtar bulunamadı.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))