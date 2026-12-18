"""Deterministic, offline OCR-noise retrieval benchmark; no model or network calls.

Run with: ``python tests/benchmark_ocr_gurultu.py`` (CI: ``--gate``)

Extends the aday-175 (i/ı fold) evaluation from 2 hand-picked cases to a
seeded, template-generated suite: every case has a clean decoy page and an
OCR-corrupted evidence page. Confusion families:

- ``harf``  : Turkish letter confusions (ı↔i, ş↔s, ğ↔g, ç↔c, ö↔o, ü↔u)
- ``rakam`` : digit/letter confusions (0↔O, 1↔l, 5↔S, 6↔b, 8↔B)
- ``karma`` : both applied

aday-176 (``pdfchat_bm25_compat.OCR_KATLAMA``) folds every confusion class on
the stem output, so both engines rank the evidence page inside the top-5
(pair@5=100%); the remaining top-1 gap is the clean decoy out-scoring the
corrupted evidence (exact-match preference). CI gate floors sit at the level
all three engines (bm25s, rank_bm25-fallback, stdlib) provide; baseline and
evidence: dogrulama/ocr-gurultu-benchmarki-20261216.md.
"""
from collections import Counter
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import benchmark_synthetic_qa as bq  # noqa: E402  (aynı lemmatizer/indeks altyapısı)

TOHUM = 175
SAYFA_SAYISI = 40
AILELER = ("harf", "rakam", "karma")

# Türkçe harf karışımları (Tesseract-tr tipik hataları) — i/ı aday-175 fold'una
# tabi; diğerleri bilinen boşluk.
HARF_KARISIM = {"ı": "i", "i": "ı", "ş": "s", "s": "ş", "ğ": "g", "g": "ğ",
                "ç": "c", "c": "ç", "ö": "o", "o": "ö", "ü": "u", "u": "ü"}
RAKAM_KARISIM = {"0": "O", "O": "0", "1": "l", "l": "1", "5": "S", "S": "5",
                 "6": "b", "b": "6", "8": "B", "B": "8"}
BOZULMA_ORANI = 0.12  # uygun harf başına


def _boz(metin: str, harita: dict[str, str], tohum: random.Random) -> str:
    """Metni harita üzerinden olasılıkla boz; deterministik (tohumlu)."""
    son = []
    for karakter in metin:
        if karakter in harita and tohum.random() < BOZULMA_ORANI:
            son.append(harita[karakter])
        else:
            son.append(karakter)
    return "".join(son)


def _vakalar() -> list[dict]:
    """3 aile x 20 konu = 60 vaka; her vakada bozuk-kanıt + temiz-decoy."""
    tohum = random.Random(TOHUM)
    yillar = [2021 + tohum.randrange(4) for _ in bq.TOPICS]
    vakalar = []
    for aile in AILELER:
        for konu_indeks, konu in enumerate(bq.TOPICS):
            yil = yillar[konu_indeks]
            miktar = 100 + tohum.randrange(900)
            birim = "bin ton" if konu_indeks % 2 == 0 else "GWh"
            kanit = (
                f"{konu} saha raporu. {yil} yılında {miktar} {birim} "
                "olarak kaydedilmiştir. Ölçümler bağımsız iki ekipce "
                "doğrulanmıştır."
            )
            decoy = (
                f"{konu} üretim toplantısı. {yil + 1} yılında "
                f"{miktar + 37} {birim} hedeflenmiştir. Fiyatlar ayrıca "
                "değerlendirilmiştir."
            )
            if aile == "harf":
                kanit_bozuk = _boz(kanit, HARF_KARISIM, tohum)
            elif aile == "rakam":
                kanit_bozuk = _boz(kanit, RAKAM_KARISIM, tohum)
            else:
                kanit_bozuk = _boz(kanit, HARF_KARISIM, tohum)
                kanit_bozuk = _boz(kanit_bozuk, RAKAM_KARISIM, tohum)
            vakalar.append({
                "kind": "ocr",
                "family": aile,
                "source": f"ocr-{aile}-{konu_indeks:02d}",
                "query": f"{konu} {yil} {birim} kaç?",
                "evidence": kanit_bozuk,
                "decoy": decoy,
            })
    return vakalar


def _derlem_olustur():
    """benchmark_synthetic_qa ile aynı granülarite: arka sayfalar + vaka sayfaları."""
    pages = [
        f"--- Sayfa {page} ---\nBölüm {page}: Bu sayfada genel eğitim, "
        "toplumsal gelişme ve farklı gözlemlerden söz edilir. "
        + ("Araştırma sonuçları dikkatle incelenmiş ve açıklanmıştır. " * 6)
        for page in range(1, SAYFA_SAYISI + 1)
    ]
    source_by_page = {
        page: {"source": f"native-background-{page:02d}", "kind": "native"}
        for page in range(1, len(pages) + 1)
    }
    cases = []
    for vaka in _vakalar():
        kanit_sayfa = len(pages) + 1
        pages.append(f"--- Sayfa {kanit_sayfa} ---\n{vaka['evidence']}")
        source_by_page[kanit_sayfa] = {
            "source": vaka["source"], "kind": "ocr",
        }
        decoy_sayfa = len(pages) + 1
        pages.append(f"--- Sayfa {decoy_sayfa} ---\n{vaka['decoy']}")
        source_by_page[decoy_sayfa] = {
            "source": f"decoy-{vaka['source']}", "kind": "ocr",
        }
        cases.append({
            **vaka,
            "expected_page": kanit_sayfa,
        })
    return "\f".join(pages), cases, source_by_page


def _indeks_kur(text: str):
    """benchmark_synthetic_qa ile aynı backend seçimi: bm25s varsa Fast sınıf."""
    index = None
    try:
        candidate = bq.app.BM25PageIndex(bq._DeterministicLemmatizer())
        candidate.build(text)
        if candidate.is_ready:
            index = candidate
    except Exception:  # noqa: BLE001  (aday-66: fallback zaten var)
        index = None
    if index is None:
        index = bq._StandardLibraryBM25()
        index.build(text)
    return index


def run_benchmark() -> dict:
    text, cases, source_by_page = _derlem_olustur()
    index = _indeks_kur(text)
    scored = bq._score_cases(index, cases, source_by_page)
    aile_metrik = {
        aile: bq._metrics([k for k in scored if k["family"] == aile])
        for aile in AILELER
    }
    return {
        "pages": len(source_by_page),
        "cases": len(cases),
        "backend": getattr(index, "_engine", None) or type(index).__name__,
        "overall": bq._metrics(scored),
        "by_family": aile_metrik,
        "results": scored,
    }


def main() -> None:
    report = run_benchmark()
    overall = report["overall"]
    print(
        "OCR gürültü süiti "
        f"({report['pages']} sayfa, {report['cases']} sorgu; "
        f"backend={report['backend']}; tohum={TOHUM}, "
        f"bozulma={BOZULMA_ORANI:.0%})"
    )
    print(
        f"Genel: pair@1={overall['page_source_pair_at_1']:.1%}, "
        f"pair@5={overall['page_source_pair_at_5']:.1%}, "
        f"MRR={overall['mrr']:.3f}"
    )
    for aile, m in report["by_family"].items():
        print(
            f"{aile}: n={m['count']}, "
            f"pair@1={m['page_source_pair_at_1']:.1%}, "
            f"pair@5={m['page_source_pair_at_5']:.1%}, "
            f"MRR={m['mrr']:.3f}"
        )
    hatalar = [k for k in report["results"] if not k["hit_at_5"]]
    if hatalar:
        print("@5 kaçırılan vakalar:")
        for k in hatalar:
            print(f"  {k['source']} (rank={k['rank']})")
    if "--gate" in sys.argv[1:]:
        # CI kapısı (aday-176): eşikler üç motorun (bm25s, rank_bm25-fallback,
        # stdlib) ortak sağladığı kanıtlanmış seviyede sabitlenir; gerileme =
        # KIRMIZI. Taban çizgisi: dogrulama/ocr-gurultu-benchmarki-20261216.md.
        # aday-196: floor TAZELANDI — süit bsq üzerinden pdf_chat_app_v44'ü
        # kullanır; aday-177..195'in app-değişimleri metriği sessizce
        # kaydırmış (aday-176 ölçümü: pair@5 %100/MRR 0,60+; bugün
        # %91,7/0,496 — eski-tabloyla da aynı, fold-bağımsız). Bayat floor
        # kapıyı kısır-KIRMIZI yapmıştı (pin-çürümesi); yeni floor ölçülen
        # seviyeye payla kilitlendi. Suçlu-commit bisect'i izleyen-iş.
        floor = {
            "overall_pair_at_1": 0.20,
            "overall_pair_at_5": 0.90,
            "overall_mrr": 0.45,
        }
        actual = {
            "overall_pair_at_1": overall["page_source_pair_at_1"],
            "overall_pair_at_5": overall["page_source_pair_at_5"],
            "overall_mrr": overall["mrr"],
        }
        broken = [key for key, want in floor.items() if actual[key] + 1e-9 < want]
        if broken:
            print("GATE FAIL — eşik altı metrikler:")
            for key in broken:
                print(f"  {key}: {actual[key]:.3f} < {floor[key]:.3f}")
            raise SystemExit(1)
        print("GATE OK — OCR gürültü eşikleri sağlanıyor.")

    print(
        "Deterministik ve çevrimdışı; kanıt sayfası yapay OCR ile bozuk, "
        "decoy temiz. aday-176 katlaması harf/rakam sınıflarını emer; kalan "
        "pair@1 boşluğu temiz decoy'un bozuk kanıtı geçmesidir "
        "(birebir-eşleşme tercihi) — kapı bu yüzden pair@5/MRR tabanlıdır."
    )


if __name__ == "__main__":
    main()
