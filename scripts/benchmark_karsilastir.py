#!/usr/bin/env python3
"""İki benchmark sonuc.json dosyasını kapı bazında karşılaştırır."""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any


def _yukle(yol: Path) -> dict[str, Any]:
    veri = json.loads(yol.read_text(encoding="utf-8"))
    if not isinstance(veri, dict):
        raise ValueError(f"{yol}: JSON nesnesi bekleniyordu")
    kapilar = veri.get("kapilar")
    if not isinstance(kapilar, dict):
        raise ValueError(f"{yol}: 'kapilar' alanı JSON nesnesi olmalı")
    for ad, kayit in kapilar.items():
        if not isinstance(ad, str) or not isinstance(kayit, dict):
            raise ValueError(f"{yol}: kapı girdisi JSON nesnesi olmalı: {ad!r}")
    return veri


def _kapilar(veri: dict[str, Any]) -> dict[str, Any]:
    kapilar = veri.get("kapilar")
    return kapilar if isinstance(kapilar, dict) else {}


def _sure(kayit: dict[str, Any], ad: str) -> float | None:
    ham = (_kapilar(kayit).get(ad) or {}).get("saniye")
    if isinstance(ham, (int, float)) and not isinstance(ham, bool):
        return float(ham)
    return None


def _durum(kayit: dict[str, Any], ad: str) -> str:
    return str((_kapilar(kayit).get(ad) or {}).get("durum") or "—")


def _fark_metni(eski: float | None, yeni: float | None) -> str:
    if eski is None or yeni is None:
        return "—"
    fark = yeni - eski
    if eski > 0:
        yuzde = fark / eski * 100
        return f"{fark:+.1f} sn ({yuzde:+.1f}%)"
    return f"{fark:+.1f} sn"


def _hucre(metin: object) -> str:
    return str(metin).replace("|", "\\|")


def karsilastir(eski: dict[str, Any], yeni: dict[str, Any]) -> list[dict[str, Any]]:
    eski_kapilar = _kapilar(eski)
    yeni_kapilar = _kapilar(yeni)
    adlar = list(eski_kapilar)
    adlar.extend(ad for ad in yeni_kapilar if ad not in eski_kapilar)

    satirlar: list[dict[str, Any]] = []
    for ad in adlar:
        eski_sure = _sure(eski, ad)
        yeni_sure = _sure(yeni, ad)
        eski_durum = _durum(eski, ad)
        yeni_durum = _durum(yeni, ad)
        durum = yeni_durum
        if yeni_durum != eski_durum:
            durum = f"{eski_durum} → {yeni_durum}"
        satirlar.append(
            {
                "ad": ad,
                "eski_sure": eski_sure,
                "yeni_sure": yeni_sure,
                "fark": _fark_metni(eski_sure, yeni_sure),
                "durum": durum,
            }
        )
    return satirlar


def _sure_metni(deger: float | None) -> str:
    return "—" if deger is None else f"{deger:.1f} sn"


def tablo_markdown(
    eski: dict[str, Any], yeni: dict[str, Any], satirlar: list[dict[str, Any]]
) -> str:
    eski_surum = _hucre(eski.get("surum") or "önceki")
    yeni_surum = _hucre(yeni.get("surum") or "güncel")
    satir_metinleri = [
        f"| {_hucre(s['ad'])} | {_sure_metni(s['eski_sure'])} | "
        f"{_sure_metni(s['yeni_sure'])} | {_hucre(s['fark'])} | {_hucre(s['durum'])} |"
        for s in satirlar
    ]
    return "\n".join(
        [
            f"| Kapı | {eski_surum} | {yeni_surum} | Fark | Durum |",
            "| --- | ---: | ---: | ---: | --- |",
            *satir_metinleri,
        ]
    )


def _calisan_kosucu_mu(yol: Path) -> bool:
    kilit = yol.parent / ".kilit"
    if not kilit.exists():
        return False
    try:
        import fcntl
    except ImportError:
        return False
    try:
        with kilit.open("r", encoding="utf-8") as dosya:
            try:
                fcntl.flock(dosya, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                return True
            finally:
                try:
                    fcntl.flock(dosya, fcntl.LOCK_UN)
                except OSError:
                    pass
    except OSError:
        return False
    return False


def _yaz_atomik(yol: Path, metin: str) -> None:
    gecici: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=yol.parent,
            prefix=f".{yol.name}.", suffix=".tmp", delete=False,
        ) as dosya:
            gecici = Path(dosya.name)
            dosya.write(metin + "\n")
        os.replace(gecici, yol)
    finally:
        if gecici is not None and gecici.exists():
            gecici.unlink()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--onceki", type=Path, required=True, help="önceki sonuc.json")
    ap.add_argument("--guncel", type=Path, required=True, help="güncel sonuc.json")
    ap.add_argument("--cikti", type=Path, help="Markdown tablosunun yazılacağı dosya")
    args = ap.parse_args(argv)

    eski_yolu = args.onceki.resolve()
    yeni_yolu = args.guncel.resolve()
    if args.cikti:
        cikti_yolu = args.cikti.resolve()
        if cikti_yolu in {eski_yolu, yeni_yolu}:
            print(
                "Hata: --cikti girdi dosyalarından biriyle aynı olamaz",
                file=sys.stderr,
            )
            return 2
    for etiket, yol in (("önceki", eski_yolu), ("güncel", yeni_yolu)):
        if _calisan_kosucu_mu(yol):
            print(
                f"Hata: {etiket} benchmark sonucu hâlâ yazılıyor ({yol}); "
                "koşum bitince tekrar deneyin.",
                file=sys.stderr,
            )
            return 2

    eski = _yukle(eski_yolu)
    yeni = _yukle(yeni_yolu)
    metin = tablo_markdown(eski, yeni, karsilastir(eski, yeni))
    if args.cikti:
        _yaz_atomik(args.cikti, metin)
    else:
        print(metin)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
