#!/usr/bin/env python3
"""ci_yerel kırmızı koşusundan kısa hata raporu üretir.

Kullanım:
    python3 scripts/ci_hata_raporu.py [SONUC_DIR] [OLAYLAR_DOSYASI]
Varsayılan: ci-sonuclari / ci-sonuclari/ci-olaylar.log
Çıktı: SONUC_DIR/hata-raporu.txt (ve stdout)
"""
from __future__ import annotations

import sys
from pathlib import Path

_VARSAYILAN_DIR = Path("ci-sonuclari")
_VARSAYILAN_OLAYLAR = _VARSAYILAN_DIR / "ci-olaylar.log"


def _kirmizi_adimlar(olaylar: Path) -> list[str]:
    adimlar = []
    if not olaylar.is_file():
        return adimlar
    for satir in olaylar.read_text(encoding="utf-8", errors="replace").splitlines():
        parca = satir.split("\t")
        if len(parca) < 4:
            continue
        adim, cikis = parca[1].strip(), parca[2].strip()
        if cikis != "0" and adim not in adimlar:
            adimlar.append(adim)
    return adimlar


def rapor_uret(sonuc_dir: Path, olaylar: Path) -> str:
    satirlar = ["CI HATA RAPORU", "===============", ""]
    kirmizilar = _kirmizi_adimlar(olaylar)
    if not kirmizilar:
        satirlar.append("Kırmızı adım kaydı bulunamadı.")
    else:
        satirlar.append("Kırmızı adımlar:")
        for ad in kirmizilar:
            satirlar.append(f"- {ad}")
        satirlar.append("")
    for ad in kirmizilar:
        log = sonuc_dir / f"{ad}.log"
        if not log.is_file():
            # tam/duman gibi alt adlar için olası adlar
            adaylar = list(sonuc_dir.glob(f"{ad}*.log"))
            log = adaylar[0] if adaylar else None
        if log is not None and log.is_file():
            satirlar.append(f"--- {log.name} (son 20 satır) ---")
            tail = log.read_text(encoding="utf-8", errors="replace").splitlines()[-20:]
            satirlar.extend(tail)
            satirlar.append("")
    return "\n".join(satirlar) + "\n"


def main(argv: list[str]) -> int:
    sonuc_dir = Path(argv[1]) if len(argv) > 1 else _VARSAYILAN_DIR
    olaylar = Path(argv[2]) if len(argv) > 2 else sonuc_dir / "ci-olaylar.log"
    if not sonuc_dir.is_dir():
        print(f"HATA: {sonuc_dir} yok.", file=sys.stderr)
        return 1
    rapor = rapor_uret(sonuc_dir, olaylar)
    cikti = sonuc_dir / "hata-raporu.txt"
    cikti.write_text(rapor, encoding="utf-8")
    print(rapor)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))