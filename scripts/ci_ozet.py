#!/usr/bin/env python3
"""ci-olaylar.log özeti: her adımın son sonucu ve süresi.

Kullanım:
    python3 scripts/ci_ozet.py [YOL]      # varsayılan ci-sonuclari/ci-olaylar.log
    python3 scripts/ci_ozet.py --plan [YOL]  # son koşuyu bir öncekine göre göster
    python3 scripts/ci_ozet.py --kendini-dene

Biçim (ci_yerel.sh _ci_kaydet): tarih \t adım \t exit \t süre(sn) satırları;
isteğe bağlı 5. sütun uyarı sayısıdır (ör. artefakt-tazeligi drift uyarıları).
Aynı adım iki kez yazılabilir (önce sonuç, sonra kapı); son satır kazanır.
Koşu ayrımı: bir adımın önceki satırı, son satırından önce geçen satırdır.
Bozuk satırlar atlanır, sayı en sonda basılır. Kayıt yoksa exit 1.
"""
from __future__ import annotations

import sys
from pathlib import Path

_VARSAYILAN = Path("ci-sonuclari/ci-olaylar.log")
_ADIMLAR = ("ruff", "collect", "duman", "tam", "appimage-dumani")


def _kayitlari_oku(
    yol: Path,
) -> tuple[list[tuple[str, str, str, int, int | None]], int]:
    """(tarih, adim, exit, süre, uyari) kayıtları ve bozuk satır sayısı."""
    kayitlar: list[tuple[str, str, str, int, int | None]] = []
    bozuk = 0
    for satir in yol.read_text(encoding="utf-8", errors="replace").splitlines():
        if not satir.strip():
            continue
        parca = satir.split("\t")
        if len(parca) not in (4, 5):
            bozuk += 1
            continue
        tarih, adim, cikis, sure = (p.strip() for p in parca[:4])
        try:
            sure_int = int(sure)
            int(cikis)
            uyari = int(parca[4].strip()) if len(parca) == 5 else None
        except ValueError:
            bozuk += 1
            continue
        kayitlar.append((tarih, adim, cikis, sure_int, uyari))
    return kayitlar, bozuk


def oku(yol: Path) -> tuple[dict[str, tuple[str, str, int]], int]:
    """{adim: (tarih, exit, süre)} ve bozuk satır sayısı döndürür."""
    kayitlar, bozuk = _kayitlari_oku(yol)
    son = {adim: (tarih, cikis, sure)
           for tarih, adim, cikis, sure, _ in kayitlar}
    return son, bozuk


def uyarilari_oku(yol: Path) -> dict[str, int]:
    """Uyarı sütunu yazılmış adımların son uyarı sayıları."""
    kayitlar, _ = _kayitlari_oku(yol)
    return {adim: uyari for _, adim, _, _, uyari in kayitlar
            if uyari is not None}


def _sure_metni(sn: int) -> str:
    if sn < 60:
        return f"{sn}s"
    return f"{sn // 60}dk{sn % 60:02d}s"


def oku_ayrinti(yol: Path):
    """(son, onceki, bozuk) döndürür.

    son: adım → (tarih, exit, süre) en son satır.
    onceki: adım → bir önceki satır (yoksa adım yok).
    """
    kayitlar, bozuk = _kayitlari_oku(yol)
    son: dict[str, tuple[str, str, int]] = {}
    onceki: dict[str, tuple[str, str, int]] = {}
    for tarih, adim, cikis, sure_int, _ in kayitlar:
        if adim in son and son[adim][0] != tarih:
            onceki[adim] = son[adim]
        son[adim] = (tarih, cikis, sure_int)
    return son, onceki, bozuk


def _durum(cikis: str) -> str:
    return "OK" if cikis == "0" else f"KIRMIZI ({cikis})"


def _sure_fark_metni(yeni: int, eski: int) -> str:
    fark = yeni - eski
    if fark == 0:
        return "sure ayni"
    isaret = "+" if fark > 0 else "-"
    return f"{isaret}{_sure_metni(abs(fark))}"


def karsilastir(onceki, simdi):
    """Önceki koşu → son koşu karşılaştırma satırları (plan görüntüsü)."""
    satirlar = []
    adlar = [a for a in _ADIMLAR if a in simdi or a in onceki]
    adlar += sorted((set(simdi) | set(onceki)) - set(_ADIMLAR))
    for ad in adlar:
        s = simdi.get(ad)
        o = onceki.get(ad)
        if s is None:
            satirlar.append(f"{ad:<16} {_durum(o[1])} -> yok  ({o[0]})")
        elif o is None:
            satirlar.append(f"{ad:<16} (yeni) -> {_durum(s[1]):<10} {_sure_metni(s[2]):>7}  son: {s[0]}")
        else:
            satirlar.append(
                f"{ad:<16} {_durum(o[1])}->{_durum(s[1]):<10} {_sure_fark_metni(s[2], o[2]):>7}  onceki: {o[0]} -> {s[0]}")
    return satirlar


def ozetle(son: dict[str, tuple[str, str, int]],
           uyarilar: dict[str, int] | None = None) -> list[str]:
    satirlar = []
    adlar = [a for a in _ADIMLAR if a in son]
    adlar += sorted(a for a in son if a not in _ADIMLAR)
    for ad in adlar:
        tarih, cikis, sure = son[ad]
        durum = "OK" if cikis == "0" else f"KIRMIZI ({cikis})"
        satir = f"{ad:<16} {durum:<10} {_sure_metni(sure):>7}  son: {tarih}"
        if uyarilar is not None and ad in uyarilar:
            satir += f"  uyari: {uyarilar[ad]}"
        satirlar.append(satir)
    return satirlar


def main(argv: list[str]) -> int:
    args = argv[1:]
    if "--kendini-dene" in args:
        return _kendini_dene()
    plan = "--plan" in args
    konum = [a for a in args if a != "--plan"]
    yol = Path(konum[0]) if konum else _VARSAYILAN
    if not yol.is_file():
        print(f"HATA: {yol} yok — önce CI koşun (bash scripts/ci_yerel.sh).",
              file=sys.stderr)
        return 1
    uyarilar = uyarilari_oku(yol)
    if plan:
        son, onceki, bozuk = oku_ayrinti(yol)
        if not son:
            print(f"HATA: {yol} içinde okunabilir satır yok.", file=sys.stderr)
            return 1
        for satir in ozetle(son, uyarilar):
            print(satir)
        print("--- onceki kosu ile karsilastirma ---")
        for satir in karsilastir(onceki, son):
            print(satir)
        if bozuk:
            print(f"({bozuk} bozuk satir atlandi)")
        return 0
    son, bozuk = oku(yol)
    if not son:
        print(f"HATA: {yol} içinde okunabilir satır yok.", file=sys.stderr)
        return 1
    for satir in ozetle(son, uyarilar):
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
        "2026-12-14 10:11:00\tartefakt-tazeligi\t0\t1\t2\n"
    )
    with tempfile.TemporaryDirectory() as gecici:
        yol = Path(gecici) / "ci-olaylar.log"
        yol.write_text(ornek, encoding="utf-8")
        son, bozuk = oku(yol)
        son2, onceki, bozuk2 = oku_ayrinti(yol)
        uyarilar = uyarilari_oku(yol)
    assert bozuk == 1, bozuk
    assert son["tam"] == ("2026-12-14 10:09:00", "1", 531), son["tam"]
    assert son2 == son and bozuk2 == 1, (son2, bozuk2)
    # çift satırlı tam: önceki 300sn'lik OK, son 531sn'lik KIRMIZI
    assert onceki["tam"] == ("2026-12-14 10:00:10", "0", 531), onceki
    satirlar = ozetle(son)
    assert any(s.startswith("ruff") and "OK" in s and "3s" in s for s in satirlar), satirlar
    assert any(s.startswith("tam") and "KIRMIZI (1)" in s and "8dk51s" in s
               for s in satirlar), satirlar
    assert any(s.startswith("duman") and "1dk05s" in s for s in satirlar), satirlar
    assert uyarilar["artefakt-tazeligi"] == 2, uyarilar
    uyarili = ozetle(son, uyarilar)
    assert any(s.startswith("artefakt-tazeligi") and "uyari: 2" in s
               for s in uyarili), uyarili
    kars = karsilastir(onceki, son)
    assert any(s.startswith("tam") and "OK->KIRMIZI (1)" in s and "sure ayni" in s for s in kars), kars
    assert any("ruff" in s and "yeni" in s for s in kars), kars
    print("OK: kendini-dene geçti")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
