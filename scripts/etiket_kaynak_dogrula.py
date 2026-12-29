#!/usr/bin/env python3
"""Sürüm etiketinin ana dal geçmişinden geldiğini doğrular.

Kullanım:
    python3 scripts/etiket_kaynak_dogrula.py v3.18.0 [--repo KOK] [--ana-dal origin/main]

Etiket commit'i ana dalın atası değilse komut sıfır dışı kodla çıkar.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

_GIT = shutil.which("git") or "git"


def _git(kok: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [_GIT, "-C", str(kok), *args], capture_output=True, text=True,
        check=False,
    )


def dogrula(kok: Path, etiket: str, ana_dal: str = "origin/main") -> None:
    kok = Path(kok)
    etiket_commit = _git(kok, "rev-parse", "--verify", "--quiet",
                         f"refs/tags/{etiket}^{{commit}}")
    if etiket_commit.returncode != 0:
        raise ValueError(f"etiket bulunamadı: {etiket}")
    ana_commit = _git(kok, "rev-parse", "--verify", "--quiet", ana_dal)
    if ana_commit.returncode != 0:
        raise ValueError(f"ana dal bulunamadı: {ana_dal}")
    sonuc = _git(kok, "merge-base", "--is-ancestor",
                 etiket_commit.stdout.strip(), ana_commit.stdout.strip())
    if sonuc.returncode != 0:
        raise ValueError(
            f"etiket commit'i ({etiket_commit.stdout.strip()[:7]}) "
            f"{ana_dal} geçmişinde değil")


def main(argv: list[str] | None = None) -> int:
    ayar = argparse.ArgumentParser(description=__doc__)
    ayar.add_argument("etiket")
    ayar.add_argument("--repo", type=Path,
                      default=Path(__file__).resolve().parents[1])
    ayar.add_argument("--ana-dal", default="origin/main")
    secenek = ayar.parse_args(argv)
    try:
        dogrula(secenek.repo, secenek.etiket, secenek.ana_dal)
    except ValueError as hata:
        print(f"HATA: {hata}", file=sys.stderr)
        return 1
    print(f"Etiket kaynağı doğrulandı: {secenek.etiket}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
