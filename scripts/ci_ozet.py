#!/usr/bin/env python3
"""ci-olaylar.log özeti: her adımın son sonucu ve süresi.

Kullanım:
    python3 scripts/ci_ozet.py [YOL]      # varsayılan ci-sonuclari/ci-olaylar.log
    python3 scripts/ci_ozet.py --plan [YOL]  # son koşuyu bir öncekine göre göster
    python3 scripts/ci_ozet.py --kendini-dene

Biçim (ci_yerel.sh _ci_kaydet): tarih \t adım \t exit \t süre(sn) satırları;
isteğe bağlı 5. sütun uyarı sayısı (ör. artefakt-tazeligi drift uyarıları),
6. sütun CI kipidir (duman|surum|tam).
Aynı adım iki kez yazılabilir (önce sonuç, sonra kapı); son satır kazanır.
Koşu ayrımı: bir adımın önceki satırı, son satırından önce geçen satırdır.
Bozuk satırlar atlanır, sayı en sonda basılır. Kayıt yoksa exit 1.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

_VARSAYILAN = Path("ci-sonuclari/ci-olaylar.log")
_ADIMLAR = ("ruff", "collect", "duman", "tam", "appimage-dumani")


def _kayitlari_oku(
    yol: Path,
) -> tuple[list[tuple[str, str, str, int, int | None, str | None]], int]:
    """(tarih, adim, exit, süre, uyari, kip) kayıtları ve bozuk satır sayısı."""
    kayitlar: list[tuple[str, str, str, int, int | None, str | None]] = []
    bozuk = 0
    for satir in yol.read_text(encoding="utf-8", errors="replace").splitlines():
        if not satir.strip():
            continue
        parca = satir.split("\t")
        if not (4 <= len(parca) <= 6):
            bozuk += 1
            continue
        tarih, adim, cikis, sure = (p.strip() for p in parca[:4])
        uyari_metni = parca[4].strip() if len(parca) >= 5 else ""
        kip_metni = parca[5].strip() if len(parca) == 6 else ""
        try:
            sure_int = int(sure)
            int(cikis)
            uyari = int(uyari_metni) if uyari_metni else None
        except ValueError:
            bozuk += 1
            continue
        kayitlar.append((tarih, adim, cikis, sure_int, uyari,
                         kip_metni or None))
    return kayitlar, bozuk


def oku(yol: Path) -> tuple[dict[str, tuple[str, str, int]], int]:
    """{adim: (tarih, exit, süre)} ve bozuk satır sayısı döndürür."""
    kayitlar, bozuk = _kayitlari_oku(yol)
    son = {adim: (tarih, cikis, sure)
           for tarih, adim, cikis, sure, _, _ in kayitlar}
    return son, bozuk


def uyarilari_oku(yol: Path) -> dict[str, int]:
    """Uyarı sütunu yazılmış adımların son uyarı sayıları."""
    kayitlar, _ = _kayitlari_oku(yol)
    return {k[1]: k[4] for k in kayitlar if k[4] is not None}


def kipleri_oku(yol: Path) -> dict[str, str]:
    """Kip sütunu yazılmış adımların son kip değerleri."""
    kayitlar, _ = _kayitlari_oku(yol)
    return {k[1]: k[5] for k in kayitlar if k[5] is not None}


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
    for tarih, adim, cikis, sure_int, _, _ in kayitlar:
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
           uyarilar: dict[str, int] | None = None,
           kipler: dict[str, str] | None = None) -> list[str]:
    satirlar = []
    adlar = [a for a in _ADIMLAR if a in son]
    adlar += sorted(a for a in son if a not in _ADIMLAR)
    for ad in adlar:
        tarih, cikis, sure = son[ad]
        satir = f"{ad:<16} {_durum(cikis):<10} {_sure_metni(sure):>7}  son: {tarih}"
        if kipler is not None and ad in kipler:
            satir += f"  kip: {kipler[ad]}"
        if uyarilar is not None and ad in uyarilar:
            satir += f"  uyari: {uyarilar[ad]}"
        satirlar.append(satir)
    return satirlar


def _dizin(yol) -> Path:
    p = Path(yol)
    return p if p.is_dir() else (p.parent if str(p.parent) else Path("."))


def test_sayisini_oku(yol) -> int | None:
    """ci_yerel collect çıktısından toplanan test sayısını oku."""
    d = _dizin(yol)
    adaylar = [d / "collect.log", d / "collect2.log"]
    adaylar += sorted(d.glob("collect*.log"))
    for f in adaylar:
        if not f.is_file():
            continue
        try:
            metin = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        m = re.search(r"(\d+)\s+tests?\s+collected", metin)
        if m:
            return int(m.group(1))
    for f in sorted(d.glob("*.xml")):
        try:
            metin = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        m = re.search(r'tests="(\d+)"', metin)
        if m:
            return int(m.group(1))
    return None


def junit_ozetleri_oku(yol) -> list[dict]:
    """*.xml (junit) özetlerini oku."""
    d = _dizin(yol)
    sonuc: list[dict] = []
    for f in sorted(d.glob("*.xml")):
        try:
            metin = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        def _al(ad):
            m = re.search(ad + r'="(\d+)"', metin)
            return int(m.group(1)) if m else 0
        sonuc.append({
            "ad": f.stem,
            "tests": _al("tests"),
            "failures": _al("failures"),
            "errors": _al("errors"),
            "skipped": _al("skipped"),
        })
    return sonuc


def kapsam_oku(yol) -> dict:
    """Toplanan ve koşulan test sayıları ile kapsam oranı."""
    toplam = test_sayisini_oku(yol)
    ozetler = junit_ozetleri_oku(yol)
    kosulan = sum(o["tests"] for o in ozetler)
    oran = (kosulan / toplam * 100.0) if (toplam and toplam > 0) else None
    return {"toplam": toplam, "kosulan": kosulan, "oran": oran,
            "ozetler": ozetler}


def kisa_ozet(yol) -> list[str]:
    """Test sayısı, kapsam ve kapı sonuçlarını kısa özetle."""
    satirlar: list[str] = []
    log = Path(yol)
    if log.is_dir():
        log = log / "ci-olaylar.log"
    if log.is_file():
        try:
            son, bozuk = oku(log)
            uyarilar = uyarilari_oku(log)
            kipler = kipleri_oku(log)
        except Exception:
            son, bozuk = {}, 0
            uyarilar, kipler = {}, {}
        if kipler:
            kip_degerleri = list(kipler.values())
            satirlar.append(f"kapsam: {kip_degerleri[-1]}")
        for s in ozetle(son, uyarilar, kipler):
            satirlar.append(s)
        if bozuk:
            satirlar.append(f"({bozuk} bozuk satır atlandı)")
    ts = test_sayisini_oku(yol)
    if ts is not None:
        satirlar.append(f"test sayısı: {ts}")
    kap = kapsam_oku(yol)
    for o in kap["ozetler"]:
        satirlar.append(
            f"{o['ad']}: {o['tests']} test, {o['failures']} başarısız, "
            f"{o['errors']} hata, {o['skipped']} atlandı")
    return satirlar


ozet_kisa = kisa_ozet
ci_ozet_kisa = kisa_ozet
kisa_ozetle = kisa_ozet


_KISA_BAYRAKLAR = {
    "--kisa", "--kisa-ozet", "--ozet-kisa", "--kisa-ozetle", "--ozet",
    "--kapsam", "--test-sayisi", "--test-sayisi-ve-kapsam",
}


def main(argv: list[str]) -> int:
    args = argv[1:]
    if "--kendini-dene" in args:
        return _kendini_dene()
    plan = "--plan" in args
    kisa = bool(_KISA_BAYRAKLAR & set(args))
    konum = [a for a in args if a not in _KISA_BAYRAKLAR and a != "--plan"]
    yol = Path(konum[0]) if konum else _VARSAYILAN
    log = yol if yol.is_file() else (yol / "ci-olaylar.log" if yol.is_dir() else yol)
    if not log.is_file():
        print(f"HATA: {yol} yok — önce CI koşun (bash scripts/ci_yerel.sh).",
              file=sys.stderr)
        return 1
    uyarilar = uyarilari_oku(log)
    kipler = kipleri_oku(log)
    if kisa:
        for satir in kisa_ozet(yol):
            print(satir)
        return 0
    if plan:
        son, onceki, bozuk = oku_ayrinti(log)
        if not son:
            print(f"HATA: {log} içinde okunabilir satır yok.", file=sys.stderr)
            return 1
        for satir in ozetle(son, uyarilar, kipler):
            print(satir)
        print("--- onceki kosu ile karsilastirma ---")
        for satir in karsilastir(onceki, son):
            print(satir)
        if bozuk:
            print(f"({bozuk} bozuk satir atlandi)")
        return 0
    son, bozuk = oku(log)
    if not son and test_sayisini_oku(yol) is None:
        print(f"HATA: {log} içinde okunabilir satır yok.", file=sys.stderr)
        return 1
    for satir in kisa_ozet(yol):
        print(satir)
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
        "2026-12-14 10:12:00\tartefakt-tazeligi\t1\t1\t2\tsurum\n"
    )
    with tempfile.TemporaryDirectory() as gecici:
        yol = Path(gecici) / "ci-olaylar.log"
        yol.write_text(ornek, encoding="utf-8")
        son, bozuk = oku(yol)
        son2, onceki, bozuk2 = oku_ayrinti(yol)
        uyarilar = uyarilari_oku(yol)
        kipler = kipleri_oku(yol)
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
    assert kipler["artefakt-tazeligi"] == "surum", kipler
    uyarili = ozetle(son, uyarilar, kipler)
    assert any(s.startswith("artefakt-tazeligi") and "uyari: 2" in s
               and "kip: surum" in s for s in uyarili), uyarili
    kars = karsilastir(onceki, son)
    assert any(s.startswith("tam") and "OK->KIRMIZI (1)" in s and "sure ayni" in s for s in kars), kars
    assert any("ruff" in s and "yeni" in s for s in kars), kars
    print("OK: kendini-dene geçti")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
