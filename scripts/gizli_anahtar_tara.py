#!/usr/bin/env python3
"""Repo'da açığa çıkmış gizli anahtarları tarar.

Kullanım:
    python3 scripts/gizli_anahtar_tara.py           # tara, bulursa exit 1
    python3 scripts/gizli_anahtar_tara.py .         # başka kök
"""
from __future__ import annotations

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
    re.compile(r"sk-proj-[A-Za-z0-9_-]{30,}"),
    re.compile(r"sk-or-v1-[A-Za-z0-9]{25,}"),       # OpenRouter
    re.compile(r"gsk_[A-Za-z0-9]{25,}"),            # Groq
    re.compile(r"nvapi-[A-Za-z0-9_-]{25,}"),        # NVIDIA
    re.compile(r"AIza[0-9A-Za-z_-]{35}"),
    # Genel atama biçimi (sağlayıcı öneki olmayan anahtarlar için)
    re.compile(r"(?i)(api[_-]?key|secret|token)\s*[:=]\s*['\"][A-Za-z0-9_-]{28,}['\"]"),
)

_IZINLI_ANAHTARLAR = {
    "ghp_AAAAAAAAAAAAAAAAAAAA",
}

_ATLANAN_DIZINLER = {
    ".git", ".venv", "dist", "build", "ci-sonuclari", "node_modules",
    "__pycache__",
}


def tara(kok: Path) -> list[str]:
    bulgular: list[str] = []
    for dosya in kok.rglob("*"):
        if not dosya.is_file():
            continue
        try:
            goreceli = dosya.relative_to(kok)
        except ValueError:
            continue
        if any(parca in _ATLANAN_DIZINLER for parca in goreceli.parts):
            continue
        if dosya.name == "settings.toml" or dosya.name.startswith(".pdfchat-settings-"):
            bulgular.append(f"GİZLİ DOSYA: {goreceli}")
            continue
        # Test dosyaları örnek anahtar içerebilir; token taraması orada atlanır.
        if goreceli.parts[:1] == ("tests",):
            continue
        try:
            metin = dosya.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for desen in _DESENLER:
            for eslesme in desen.finditer(metin):
                if eslesme.group(0) in _IZINLI_ANAHTARLAR:
                    continue
                satir = metin.count("\n", 0, eslesme.start()) + 1
                bulgular.append(
                    f"ANAHTAR: {goreceli}:{satir} ({desen.pattern})")
    return bulgular


def main(argv: list[str]) -> int:
    kok = Path(argv[1]).resolve() if len(argv) > 1 else Path(".").resolve()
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