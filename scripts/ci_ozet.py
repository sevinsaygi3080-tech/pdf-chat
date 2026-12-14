#!/usr/bin/env python3
"""ci-olaylar.log özeti: her adımın son sonucu ve süresi.

Kullanım:
    python3 scripts/ci_ozet.py [YOL]      # varsayılan ci-sonuclari/ci-olaylar.log
    python3 scripts/ci_ozet.py --kendini-dene

Biçim (ci_yerel.sh _ci_kaydet): tarih \t adım \t exit \t süre(sn) satırları.
Aynı adım iki kez yazılabilir (önce sonuç, sonra kapı); son satır kazanır.
Bozuk satırlar atlanır, sayı en sonda basılır. Kayıt yoksa exit 1.
"""
from __future__ import annotations

import sys
from pathlib import Path

_VARSAYILAN = Path("ci-sonuclari/ci-olaylar.log")
_ADIMLAR = ("ruff", "collect", "duman", "tam", "appimage-dumani")


def oku(yol: Path) -> tuple[dict[str, tuple[str, str, int]], int]:
    """{adim: (tarih, exit, süre)} ve bozuk satır sayısı döndürür."""
    son: dict[str, tuple[str, str, int]] = {}
    bozuk = 0
    for satir in yol.read_text(encoding="utf-8", errors="replace").splitlines():
        if not satir.strip():
            continue
        parca = satir.split("\t")
        if len(parca) != 4:
            bozuk += 1
            continue
        tarih, adim, cikis, sure = (p.strip() for p in parca)
        try:
            sure_int = int(sure)
            int(cikis)
        except ValueError:
            bozuk += 1
            continue
        son[adim] = (tarih, cikis, sure_int)
    return son, bozuk


def _sure_metni(sn: int) -> str:
    if sn < 60:
        return f"{sn}s"
    return f"{sn // 60}dk{sn % 60:02d}s"


def ozetle(son: dict[str, tuple[str, str, int]]) -> list[str]:
    satirlar = []
    adlar = [a for a in _ADIMLAR if a in son]
    adlar += sorted(a for a in son if a not in _ADIMLAR)
    for ad in adlar:
        tarih, cikis, sure = son[ad]
        durum = "OK" if cikis == "0" else f"KIRMIZI ({cikis})"
        satirlar.append(f"{ad:<16} {durum:<10} {_sure_metni(sure):>7}  son: {tarih}")
    return satirlar


def main(argv: list[str]) -> int:
    args = argv[1:]
    if "--kendini-dene" in args:
        return _kendini_dene()
    yol = Path(args[0]) if args else _VARSAYILAN
    if not yol.is_file():
        print(f"HATA: {yol} yok — önce CI koşun (bash scripts/ci_yerel.sh).",
              file=sys.stderr)
        return 1
    son, bozuk = oku(yol)
    if not son:
        print(f"HATA: {yol} içinde okunabilir satır yok.", file=sys.stderr)
        return 1
    for satir in ozetle(son):
        print(satir)
    if bozuk:
        print(f"({bozuk} bozuk satır atlandı)")
    return 0


def _kendini_dene() -> int:
    import tempfile

    ornek = (
        "2026-12-14 10:00:00\truff\t0\t3\n"
        "2026-12-14 10:00:10\ttam\t0\t531\n"
        "2026-12-14 10:09:00\ttam\t1\t531\n"
        "bozuk satır\n"
        "2026-12-14 10:10:00\tduman\t0\t65\n"
    )
    with tempfile.TemporaryDirectory() as gecici:
        yol = Path(gecici) / "ci-olaylar.log"
        yol.write_text(ornek, encoding="utf-8")
        son, bozuk = oku(yol)
    assert bozuk == 1, bozuk
    assert son["tam"] == ("2026-12-14 10:09:00", "1", 531), son["tam"]
    satirlar = ozetle(son)
    assert any(s.startswith("ruff") and "OK" in s and "3s" in s for s in satirlar), satirlar
    assert any(s.startswith("tam") and "KIRMIZI (1)" in s and "8dk51s" in s
               for s in satirlar), satirlar
    assert any(s.startswith("duman") and "1dk05s" in s for s in satirlar), satirlar
    print("OK: kendini-dene geçti")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
