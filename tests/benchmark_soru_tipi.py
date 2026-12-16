"""Deterministic offline question-type routing benchmark; no model or network calls.

Run with: ``python tests/benchmark_soru_tipi.py``

Measures ``pdfchat_yerel_anlam.soru_tipi`` against a labeled Turkish query
set. The set covers the routing fixes from the offline-answer work
(nedeni nedir -> NEDEN; neresinde / kaçıncı bölümde -> NEREDE;
hangi bölümünde; ne demektir -> NEDIR) plus everyday phrasings per type.
Scores are classifier-routing metrics, not answer-quality metrics.
"""
from __future__ import annotations

import os
import sys
from collections import Counter
from pathlib import Path

os.environ["PDFCHAT_AUTO_DOWNLOAD"] = "0"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pdfchat_yerel_anlam import SoruTipi, soru_tipi  # noqa: E402

# (sorgu, beklenen tip) — etiketler 2026-12-15 ölçümünde doğrulandı.
ORNEKLER: list[tuple[str, SoruTipi]] = [
    # NEDEN — "nedeni nedir" yönlendirme düzeltmesi dahil
    ("nedeni nedir", SoruTipi.NEDEN),
    ("bunun sebebi ne", SoruTipi.NEDEN),
    ("niçin böyle oldu", SoruTipi.NEDEN),
    ("hangi nedenle", SoruTipi.NEDEN),
    ("ne sebeple", SoruTipi.NEDEN),
    ("neden böyle", SoruTipi.NEDEN),
    ("bu sonuç neden ortaya çıkmış?", SoruTipi.NEDEN),
    # NEREDE — "neresinde" ve "kaçıncı bölümde" düzeltmeleri dahil
    ("kütüphane nerede anlatılıyor?", SoruTipi.NEREDE),
    ("kavram neresinde geçiyor", SoruTipi.NEREDE),
    ("kaçıncı bölümde", SoruTipi.NEREDE),
    ("deney hangi bölümünde anlatılıyor", SoruTipi.NEREDE),
    ("hangi sayfada", SoruTipi.NEREDE),
    ("kitabın neresinde", SoruTipi.NEREDE),
    ("hangi kısımda", SoruTipi.NEREDE),
    # NE_ZAMAN — ek/dur ekli formlar dahil
    ("ne zaman", SoruTipi.NE_ZAMAN),
    ("hangi yılda", SoruTipi.NE_ZAMAN),
    ("hangi tarihte", SoruTipi.NE_ZAMAN),
    ("hangi dönemde", SoruTipi.NE_ZAMAN),
    ("hangi yıl yayınlanmış", SoruTipi.NE_ZAMAN),
    ("hangi ayda", SoruTipi.NE_ZAMAN),
    ("deney ne zaman tamamlanmış?", SoruTipi.NE_ZAMAN),
    # KAC — "kaçıncı <yer-sözcüğü-değil>" sıra sorusu dahil
    ("kaç denek var?", SoruTipi.KAC),
    ("katılımcıların yüzdesi ne kadar?", SoruTipi.KAC),
    ("kaç kişi katılmış", SoruTipi.KAC),
    ("kaçıncı deney", SoruTipi.KAC),
    # KIM
    ("Dr. Yılmaz kimdir?", SoruTipi.KIM),
    ("kim yazmış", SoruTipi.KIM),
    ("kim önermiş", SoruTipi.KIM),
    ("örgütlerde bilinçdışı süreçlerden söz eden kimdir", SoruTipi.KIM),
    # NASIL
    ("yöntem nasıl seçilmiş?", SoruTipi.NASIL),
    ("nasıl çalışır", SoruTipi.NASIL),
    ("nasıl kurulur", SoruTipi.NASIL),
    ("grup davranışı nasıl açıklanır", SoruTipi.NASIL),
    # LISTE — "sırala" ve "liste ver" kapsamı dahil
    ("anahtar kavramları listele", SoruTipi.LISTE),
    ("maddeleri sırala", SoruTipi.LISTE),
    ("bir liste ver", SoruTipi.LISTE),
    # OZET
    ("özetle", SoruTipi.OZET),
    ("genel özet çıkar", SoruTipi.OZET),
    ("belgeyi özetle", SoruTipi.OZET),
    # NEDIR — "ne demektir" düzeltmesi dahil
    ("nedir", SoruTipi.NEDIR),
    ("ne demektir", SoruTipi.NEDIR),
    ("anlamı nedir", SoruTipi.NEDIR),
    ("tanımı nedir", SoruTipi.NEDIR),
    ("homo resiliens ne demektir", SoruTipi.NEDIR),
    # GENEL
    ("bu konu hakkında ne söyleniyor?", SoruTipi.GENEL),
    ("hakkında bilgi ver", SoruTipi.GENEL),
    ("ne diyor", SoruTipi.GENEL),
    ("bu belgede ne anlatılıyor", SoruTipi.GENEL),
]


def main() -> None:
    dogru = 0
    tip_basina: dict[SoruTipi, Counter[str]] = {}
    yanlislar: list[tuple[str, SoruTipi, SoruTipi]] = []
    for sorgu, beklenen in ORNEKLER:
        gelen = soru_tipi(sorgu)
        satir = tip_basina.setdefault(beklenen, Counter())
        if gelen is beklenen:
            dogru += 1
            satir["dogru"] += 1
        else:
            satir["yanlis"] += 1
            yanlislar.append((sorgu, beklenen, gelen))

    toplam = len(ORNEKLER)
    print(f"Soru-tipi yönlendirme benchmark: {dogru}/{toplam} = {dogru / toplam:.1%}")
    for tip in SoruTipi:
        c = tip_basina.get(tip)
        if not c:
            continue
        n = c["dogru"] + c["yanlis"]
        print(f"{tip.value}: n={n}, doğruluk={c['dogru'] / n:.0%}")
    if yanlislar:
        print("Yanlış yönlendirmeler (sorgu: beklenen -> gelen):")
        for sorgu, beklenen, gelen in yanlislar:
            print(f"  {sorgu!r}: {beklenen.value} -> {gelen.value}")
    print(
        "Deterministik ve çevrimdışı; yalnız tip yönlendirmesi ölçülür, "
        "yanıt kalitesi ölçülmez."
    )
    if "--gate" in sys.argv[1:]:
        # CI kapısı: yönlendirme %100 değilse KIRMIZI (2026-12-15 kanıtı).
        if dogru != toplam:
            print(f"GATE FAIL — {dogru}/{toplam}; %100 bekleniyor.")
            raise SystemExit(1)
        print("GATE OK — yönlendirme %100.")


if __name__ == "__main__":
    main()
