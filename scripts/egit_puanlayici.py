#!/usr/bin/env python3
"""Öğrenen puanlayıcıyı eğitir — tamamen yerel, ağsız.

Kullanım:
    .venv/bin/python scripts/egit_puanlayici.py

Veri: /tmp/pdf.txt ve /tmp/pdf2.txt içindeki iki kitaptan
soru-cevap çiftleri kurulur. Doğru cümleler soruya en yakın
cümlelerdir; yanlışlar aynı sorunun düşük puanlı cümleleridir.
Çıktı: src/pdfchat_puanlayici.json
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pdfchat_ogrenen_puanlayici import (  # noqa: E402
    egit,
    erken_sayfa_ozelligi,
    ozellikler,
)
from pdfchat_yerel_anlam import _TARIH, _YIL, _ortusme_vektor  # noqa: E402
from pdfchat_yerel_anlam import _cumle_skoru, anla, cumlelere_bol  # noqa: E402

PDFLER = ("/tmp/pdf.txt", "/tmp/pdf2.txt")
SORULAR = (
    "dirençlilerden neden nefret ediyor",
    "homo resiliens ne demektir",
    "deney ne zaman tamamlanmış",
    "katılımcıların yüzdesi kaçtır",
    "yöntem nasıl seçilmiş",
    "kitapta geçen kavram nedir",
    "psikanaliz ne demektir",
    "örgütlerde bilinçdışı süreçlerden söz eden kimdir",
    "grup davranışı nasıl açıklanır",
    "kitabın ana tezi nedir",
)


def ornekler_kur():
    X: list[list[float]] = []
    y: list[int] = []
    for pdf_yol in PDFLER:
        try:
            metin = Path(pdf_yol).read_text(encoding="utf-8")
        except OSError:
            continue
        sayfalar = metin.split("\f")
        tum_cumleler = []
        for no, sayfa in enumerate(sayfalar, start=1):
            for c in cumlelere_bol(sayfa):
                tum_cumleler.append((c, no))
        for soru in SORULAR:
            anlam = anla(soru)
            puanli = []
            for cumle, no in tum_cumleler:
                skor = _cumle_skoru(cumle, anlam)
                if skor <= 0:
                    continue
                puanli.append((skor, cumle, no))
            if not puanli:
                continue
            puanli.sort(key=lambda t: (-t[0], t[2]))
            en_iyi = puanli[:3]
            en_kotu = puanli[-3:]
            for skor, cumle, no in en_iyi:
                v = ozellikler(cumle, anlam, skor,
                               _ortusme_vektor(cumle, anlam),
                               tarih_var=bool(_TARIH.search(cumle) or _YIL.search(cumle)))
                X.append(erken_sayfa_ozelligi(v, no))
                y.append(1)
            for skor, cumle, no in en_kotu:
                v = ozellikler(cumle, anlam, skor,
                               _ortusme_vektor(cumle, anlam),
                               tarih_var=bool(_TARIH.search(cumle) or _YIL.search(cumle)))
                X.append(erken_sayfa_ozelligi(v, no))
                y.append(0)
    return X, y


def main() -> int:
    X, y = ornekler_kur()
    if len(X) < 20:
        print("Yetersiz örnek:", len(X))
        return 1
    model = egit(X, y)
    cikti = Path(__file__).resolve().parents[1] / "src" / "pdfchat_puanlayici.json"
    model.kaydet(cikti)
    dogru = sum(1 for v, t in zip(X, y, strict=True)
                if (model.puan(v) >= 0.5) == bool(t))
    print(f"örnek: {len(X)}  doğruluk: {dogru}/{len(X)} = {dogru/len(X):.2f}")
    print("model:", cikti)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
