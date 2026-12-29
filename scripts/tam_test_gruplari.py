#!/usr/bin/env python3
"""Tam test dosyalarını süre bütçeli matrix gruplarına böler."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


def gruplari_bol(kok: Path, toplam: int) -> list[list[str]]:
    if toplam < 1:
        raise ValueError("toplam grup sayısı en az 1 olmalı")
    kok = Path(kok).resolve()
    dosyalar = sorted(
        (kok / "tests").rglob("test_*.py"),
        key=lambda yol: (-yol.stat().st_size, yol.as_posix()))
    if not dosyalar:
        raise ValueError("tests altında test dosyası bulunamadı")
    gruplar: list[list[str]] = [[] for _ in range(toplam)]
    yukler = [0] * toplam
    for dosya in dosyalar:
        indeks = min(range(toplam), key=lambda i: (yukler[i], i))
        gruplar[indeks].append(dosya.relative_to(kok).as_posix())
        yukler[indeks] += dosya.stat().st_size
    return [sorted(grup) for grup in gruplar]


def main(argv: list[str] | None = None) -> int:
    ayar = argparse.ArgumentParser(description=__doc__)
    ayar.add_argument("--grup", type=int, required=True)
    ayar.add_argument("--toplam", type=int, default=4)
    ayar.add_argument("--kok", type=Path,
                      default=Path(__file__).resolve().parents[1])
    secenek = ayar.parse_args(argv)
    try:
        gruplar = gruplari_bol(secenek.kok, secenek.toplam)
    except ValueError as hata:
        print(f"HATA: {hata}", file=sys.stderr)
        return 1
    if not 1 <= secenek.grup <= secenek.toplam:
        print(f"HATA: grup 1-{secenek.toplam} arasında olmalı", file=sys.stderr)
        return 1
    for dosya in gruplar[secenek.grup - 1]:
        print(dosya)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
