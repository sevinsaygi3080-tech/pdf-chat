"""aday-195: OCR rakam-karışım süiti — şablon-üretimli vaka ailesi (v2).

aday-175 iki ELLE seçilmiş vakadan (Karadeniz 6B4, İzmir 275 bın) türetilmişti;
bu süit aynı sınıfı şablonlarla genişletir: rakam→harf karışmaları (0↔O, 1↔l,
5↔S, 6↔b, 8↔B, 9↔g — Tesseract gerçek tablosu), çift-hane bozulmaları ve
harf→rakam ters karışmaları (ton→t0n). Uygulamanın soruları çoğunlukla sayısal
("kaç ton?", "hangi yıl?") olduğundan odak rakamlardır.

Deterministik: rastgelelik yok; vaka-i seçimi indeks-aritmetiğiyle.
Çevrimdışı: ağ/model çağrısı yok; mini-BM25 (benchmark_synthetic_qa ile aynı
katlamalı uzay — OCR_KATLAMA) üzerinden ölçer. Bu skorlar getirme kalitesini
ölçer; üretilen-cevap kalitesini değil.

Koşum: python tests/benchmark_ocr_rakam.py [--json]
"""
from collections import Counter
import importlib.util
import json
import math
import os
import re
import sys
from pathlib import Path

os.environ["PDFCHAT_AUTO_DOWNLOAD"] = "0"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

_BSQ_YOLU = Path(__file__).resolve().parent / "benchmark_synthetic_qa.py"
_spec = importlib.util.spec_from_file_location("bsq", _BSQ_YOLU)
bsq = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bsq)

app = bsq.app

# ── Tesseract-real rakam karışım tablosu (kanıt-tarafı: rakam→harf) ──
RAKAM_KARISIM: dict[str, tuple[str, ...]] = {
    "0": ("O", "o"),
    "1": ("l", "L"),   # 1↔I bilinen-sınır: i çekirdek-harf, fold-edilemez (aday-195 kaydı)
    "5": ("S", "s"),
    "6": ("b", "G"),
    "8": ("B", "b"),
    "9": ("g", "q"),
    "2": ("B", "Z"),   # aday-175 Karadeniz vakası: 624 → 6B4 (katlamasız sınıf)
    "3": ("B", "b"),
    "7": ("T", "l"),
    "4": ("A", "h"),
}
HARF_RAKAM: dict[str, str] = {"o": "0", "l": "1", "s": "5", "b": "6", "g": "9"}

BOLGELER = [
    "Karadeniz", "İzmir", "Ege", "Marmara", "Akdeniz", "İç Anadolu",
    "Trakya", "Samsun", "Ordu",
]
URUNLER = [
    "fındık", "zeytin", "çay", "buğday", "mısır", "patates",
    "elma", "ceviz", "armut", "kiraz", "şeftali", "nar",
]
# Tümü ≥3 hane (BM25 min-token-3); her karışım-sınıfından hane içerir.
NUMARALAR = [
    "624", "250", "860", "940", "310", "505", "108", "275",
    "910", "560", "819", "960", "508", "106", "906", "515",
]


def _rakami_boz(sayi: str, konum: int) -> str:
    """Sayının `konum`. hanesini Tesseract-tarzı harfle değiştir."""
    for i, ch in enumerate(sayi):
        if i == konum and ch in RAKAM_KARISIM:
            return sayi[:i] + RAKAM_KARISIM[ch][i % 2] + sayi[i + 1:]
    return sayi


def _kelimeyi_boz(kelime: str) -> str:
    """Harf→rakam ters karışma (taramada 'o'→'0' klasik)."""
    for ch, rakam in HARF_RAKAM.items():
        if ch in kelime:
            return kelime.replace(ch, rakam, 1)
    return kelime


PATTERNS = [
    "baglam-tek",    # decoy'lar bölge+ürün+yıl paylaşır; 1 katlanabilir hane bozuk (0/1/5/6/8)
    "baglam-cift",   # aynısı; 2 hane bozuk
    "katlanmaz9",    # 9→g: OCR_KATLAMA'da 9-yok (baseline'da eşleşmez beklenir)
    "katlanmaz2",    # 2→B / 2→Z: katlamasız (aday-175 Karadeniz sınıfı)
    "yil-tek",       # yıl bozuk (2O21), sayı temiz; decoy aynı yıl-değeri temiz
    "ters",          # kelime-içi harf→rakam (bin→b0n), decoy'lar bağlam paylaşır
]


def _vaka_uret(adet: int = 60):
    """Deterministik vaka listesi (v2: bağlam-paylaşan decoy'lar)."""
    vakalar = []
    for i in range(adet):
        bolge = BOLGELER[i % len(BOLGELER)]
        urun = URUNLER[(i * 5) % len(URUNLER)]
        yil = 2015 + (i % 10)
        ton = NUMARALAR[i % len(NUMARALAR)]
        desen = PATTERNS[i % len(PATTERNS)]
        yil_metin, bozuk = str(yil), ton

        if desen == "baglam-tek":
            hedef = ton[i % len(ton)]
            if hedef not in RAKAM_KARISIM or hedef in ("2", "3", "7", "4", "9"):
                # katlanabilir sınıfa zorla (rakam havuzu bu sınıflardan içerir)
                konum = next(k for k, ch in enumerate(ton) if ch in "01568")
                hedef = ton[konum]
            konum = ton.index(hedef)
            bozuk = _rakami_boz(ton, konum)
        elif desen == "baglam-cift":
            bozuk = ton
            konumlar = [k for k, ch in enumerate(ton) if ch in "01568"][:2]
            if len(konumlar) < 2:
                konumlar = (konumlar + [ton.index(next(c for c in ton if c in "01568"))])[:2]
            for konum in konumlar:
                bozuk = _rakami_boz(bozuk, konum)
        elif desen == "katlanmaz9":
            dokuzlular = [n for n in NUMARALAR if "9" in n]
            ton = dokuzlular[i % len(dokuzlular)]
            bozuk = _rakami_boz(ton, ton.index("9"))  # 9→g (katlamasız sınıf)
        elif desen == "katlanmaz2":
            if "2" not in ton:
                ton = next(n for n in NUMARALAR if "2" in n and n != ton)
            konum = ton.index("2")
            bozuk = _rakami_boz(ton, konum)  # 2→B (RAKAM_KARISIM sırası)
        elif desen == "yil-tek":
            yil_metin = _rakami_boz(str(yil), 2)  # 2021 → 20O1 (0→O)
            bozuk = ton
        else:  # ters
            bozuk = ton
            yil_metin = str(yil)

        birim = _kelimeyi_boz("bin") if desen == "ters" else "bin"
        kanit = (
            f"{bolge} {urun} üretimi saha raporu. {yil_metin} yılında "
            f"{bozuk} {birim} ton {urun} toplanmıştır. OCR taramasında "
            "bazı rakamlar hatalı tanınmıştır."
        )
        # v2 decoy'ları BAĞLAMI PAYLAŞIR: ayırt-edici kanal = sayı/yıl
        komsu = NUMARALAR[(i + 3) % len(NUMARALAR)]
        if komsu == ton:
            komsu = NUMARALAR[(i + 4) % len(NUMARALAR)]
        if desen == "yil-tek":
            decoy1 = (
                f"{bolge} {urun} üretimi saha raporu. {yil} yılında "
                f"{komsu} bin ton {urun} toplanmıştır."
            )
        else:
            decoy1 = (
                f"{bolge} {urun} üretimi saha raporu. {yil} yılında "
                f"{komsu} bin ton {urun} toplanmıştır."
            )
        decoy2 = (
            f"{bolge} {urun} üretimi saha raporu. {yil} yılında "
            f"{ton[::-1] if ton[::-1] != ton else komsu} bin ton "
            f"{urun} toplanmıştır. Önceki sayfa verilerle karşılaştırın."
        )
        # Sorgu GERÇEK sayıyı taşır (kullanıcı doğruladığı sayıyı yazar);
        # decoy'lar bağlamı paylaştığından ayırt-edici kanal = sayı.
        sorgu = f"{bolge} {yil} {urun} üretimi {ton} bin ton — hangi sayfada?"
        vakalar.append({
            "desen": desen,
            "source": f"rakam-{i:02d}",
            "query": sorgu,
            "evidence": kanit,
            "decoy1": decoy1,
            "decoy2": decoy2,
            "gercek_ton": ton,
            "bozuk_ton": bozuk,
        })
    return vakalar


def _build_dataset(vakalar):
    """bsq düzeninde sayfa-seti: 61 dolgu + vaka-başına kanıt + 2 decoy sayfası."""
    pages = [
        f"--- Sayfa {page} ---\nBölüm {page}: Bu sayfada genel eğitim, "
        "toplumsal gelişme ve farklı gözlemlerden söz edilir. "
        + ("Araştırma sonuçları dikkatle incelenmiş ve açıklanmıştır. " * 6)
        for page in range(1, 62)
    ]
    source_by_page = {
        page: {"source": f"dolgu-{page:02d}", "kind": "native"}
        for page in range(1, len(pages) + 1)
    }
    cases = []
    for vaka in vakalar:
        pn = len(pages) + 1
        pages.append(f"--- Sayfa {pn} ---\n{vaka['evidence']}")
        source_by_page[pn] = {"source": vaka["source"], "kind": "ocr"}
        cases.append({
            "desen": vaka["desen"],
            "source": vaka["source"],
            "query": vaka["query"],
            "expected_page": pn,
        })
        for anahtar, onek in (("decoy1", "decoy"), ("decoy2", "decoy2")):
            dn = len(pages) + 1
            pages.append(f"--- Sayfa {dn} ---\n{vaka[anahtar]}")
            source_by_page[dn] = {"source": f"{onek}-{vaka['source']}", "kind": "ocr"}
    return "\f".join(pages), cases, source_by_page


# ── aday-195 aday-onarımı: ÇOKLU-GÖSTERİM (belge-tarafı ters-genişletme) ──
# Kanıt-tarafı token'a, tek-basamak harf→rakam ikameleri eklenir (katlama
# uzayında); sorgu-sabiti YOK (kullanıcı temiz rakam yazar). Katlamasız
# sınıflar (9→g, 2→B) ve katlama-çakışmaları bu yolla kapanır; kayıp-yönü
# (hasarlı-kanıt → temiz-sorgu) tek-yönlü olduğundan sorgu-genişlemesi gerekmez.
# Katlama-uzayında harf → olası gerçek rakamlar (çok-değerli: katlama
# büyük/küçük-harf ve 6/8'i aynı harfe çökerttiği için geriye-matematik
# belirsizdir; tüm adaylar üretilip YENİDEN katlanır).
TERS_KARISIM: dict[str, tuple[str, ...]] = {
    "o": ("0",), "l": ("1", "7"), "s": ("5",), "b": ("2", "3", "6", "8"),
    "g": ("6", "9"), "q": ("9",), "t": ("7",), "z": ("2",),
    "a": ("4",), "h": ("4",),
}


def _coklu_tokenle(text: str) -> list[str]:
    """bsq tokenize + sayısal-şüpheli token'lara ters-genişletme varyantları.

    Her katlanmış-harf konumu, olası gerçek rakamlarla ikame edilip sonuç
    YENİDEN katlanır (derinlik-1: tek konum; çift-hane bozulmayı katlama
    zaten doğrudan karşılar). Sorgu-sabiti: kullanıcı temiz rakam yazar.
    """
    taban = bsq._StandardLibraryBM25._tokenize(text)
    katla = bsq.OCR_KATLAMA
    cikti: list[str] = []
    for tok in taban:
        cikti.append(tok)
        if not any(ch.isdigit() for ch in tok) and not any(ch in TERS_KARISIM for ch in tok):
            continue
        for i, ch in enumerate(tok):
            adaylar = TERS_KARISIM.get(ch)
            if not adaylar:
                continue
            for rakam in adaylar:
                varyant = (tok[:i] + rakam + tok[i + 1:]).translate(katla)
                if varyant not in cikti:
                    cikti.append(varyant)
    return cikti


class _CokluBM25(bsq._StandardLibraryBM25):
    """Aynı skorlama; yalnız INDEX-tarafı tokenize çoklu-gösterim."""

    @staticmethod
    def _tokenize(text):
        return _coklu_tokenle(text)


# ── aday-195 aday-onarımı-2: KATLAMA-TABLOSU GENİŞLETMESİ ──
# OCR_KATLAMA'ya eksik karışım-sınıfları eklenir (9→g, 2→b, 7→t, 3→b):
# sorgu ve kanıt AYNI sıkıştırma-uzayına düşer; bedeli 2/3/6/8'in tek harfe
# birleşmesi (çakışma artar) — ölçüm bunu karar-lı kılar.
KATLAMA_GENIS = dict(bsq.OCR_KATLAMA)
KATLAMA_GENIS.update({"9": "g", "2": "b", "7": "t", "3": "b", "z": "b"})
KATLAMA_GENIS = str.maketrans(KATLAMA_GENIS)


class _KatlamaGenisBM25(bsq._StandardLibraryBM25):
    """Index+query aynı genişletilmiş tabloyla katlanır (simetrik)."""

    @staticmethod
    def _tokenize(text):
        return [
            app._lemmatizer._suffix_fallback(word).translate(KATLAMA_GENIS)
            for word in re.findall(r"\b\w+\b", app.tr_lower(text))
            if len(word) >= 3
        ]


def run_benchmark(coklu: bool = True):
    vakalar = _vaka_uret()
    corpus, cases, source_by_page = _build_dataset(vakalar)

    def _kos(sinif):
        index = sinif()
        index.build(corpus)
        scored = bsq._score_cases(index, cases, source_by_page)
        overall = bsq._metrics(scored)
        desenlere_gore: dict[str, list] = {}
        for item in scored:
            desenlere_gore.setdefault(item["desen"], []).append(item)
        desen_metrikleri = {
            desen: bsq._metrics(items) for desen, items in sorted(desenlere_gore.items())
        }
        return {"overall": overall, "desenler": desen_metrikleri, "scored": scored}

    taban = _kos(bsq._StandardLibraryBM25)
    sonuc = {"taban": taban}
    if coklu:
        sonuc["coklu"] = _kos(_CokluBM25)
        sonuc["katlama2"] = _kos(_KatlamaGenisBM25)
    return sonuc


def _rapor_yaz(etiket: str, report: dict) -> None:
    o = report["overall"]
    print(
        f"{etiket}: "
        f"hit@1={o['page_source_pair_at_1']:.1%}, "
        f"hit@5={o['page_source_pair_at_5']:.1%}, "
        f"MRR={o['mrr']:.3f} (n={o['count']})"
    )
    for desen, m in report["desenler"].items():
        print(
            f"  {desen:>12}: hit@1={m['page_source_pair_at_1']:.0%} "
            f"hit@5={m['page_source_pair_at_5']:.0%} "
            f"MRR={m['mrr']:.2f} (n={m['count']})"
        )


# ── aday-196 kapı-eşikleri: 2026-12-18 benimsenme-ölçümüne kilitli ──
# aday-195 kararının uygulanmasıyla TABAN, KATLAMA-GENİŞ tablosunu taşır:
# ölçüm hit@1=%93,3 / MRR=0,958 — eşikler bunu pinler.
# aday-198: 3→b çıkarıldı → TABAN %95,0 / MRR 0,969 / katlanmaz2 %100.
# baglam-cift: katlama-çakışması (2/6/8→b birleşmesi, 106≡108) — tek-kanonik-
# katlamanın doğal sınırı; daha fazlası vektör-kanalı/puanlayıcı işi.
# ÇOKLU-GÖSTERİM adayı reddedildi (%73) — artık yalnız A/B raporunda.
ESIKLER = {
    "overall_hit1": 0.90,
    "overall_hit5": 0.95,
    "overall_mrr": 0.90,
    "baglam-tek": 0.90,
    "baglam-cift": 0.60,
    "katlanmaz2": 0.80,
    "katlanmaz9": 0.90,
    "ters": 0.90,
    "yil-tek": 0.90,
}


def gate() -> int:
    """--gate: benimsenen katlama-tablosunun sütununu eşiklerle kıyasla."""
    # coklu=False: gate yalnız uygulama-tablosunu koşar (ÇOKLU adayı
    # aday-195'te reddedildi; A/B raporu varsayılan-kipte koşmaya devam).
    raporlar = run_benchmark(coklu=False)
    kirilan = []
    # taban = uygulamanın bugünkü OCR_KATLAMA'sı (aday-196: KATLAMA-GENİŞ)
    tb = raporlar["taban"]["overall"]
    o = tb
    if tb["page_source_pair_at_1"] < ESIKLER["overall_hit1"]:
        kirilan.append(f"taban hit@1 {tb['page_source_pair_at_1']:.0%} < {ESIKLER['overall_hit1']:.0%}")
    if tb["page_source_pair_at_5"] < ESIKLER["overall_hit5"]:
        kirilan.append(f"taban hit@5 {tb['page_source_pair_at_5']:.0%} < {ESIKLER['overall_hit5']:.0%}")
    if tb["mrr"] < ESIKLER["overall_mrr"]:
        kirilan.append(f"taban MRR {tb['mrr']:.2f} < {ESIKLER['overall_mrr']:.2f}")
    for desen, m in raporlar["taban"]["desenler"].items():
        esik = ESIKLER.get(desen)
        if esik and m["page_source_pair_at_1"] < esik:
            kirilan.append(f"{desen} hit@1 {m['page_source_pair_at_1']:.0%} < {esik:.0%}")
    if kirilan:
        print("GATE KIRMIZI — rakam-karışım süiti geriledi: " + "; ".join(kirilan))
        return 1
    print(
        "GATE OK — rakam-karışım süiti eşiklerde "
        f"(hit@1={o['page_source_pair_at_1']:.0%}, MRR={o['mrr']:.2f})"
    )
    return 0


def main():
    if "--gate" in sys.argv:
        raise SystemExit(gate())
    raporlar = run_benchmark(coklu="--taban" not in sys.argv)
    _rapor_yaz("TABAN (katlama)" if len(raporlar) > 1 else "OCR rakam süiti", raporlar["taban"])
    if "coklu" in raporlar:
        _rapor_yaz("ÇOKLU-GÖSTERİM", raporlar["coklu"])
        _rapor_yaz("KATLAMA-GENİŞ", raporlar["katlama2"])
        for k in ("coklu", "katlama2"):
            t = raporlar["taban"]["overall"]
            c = raporlar[k]["overall"]
            print(
                f"Kazanç[{k}]: hit@1 "
                f"{t['page_source_pair_at_1']:.0%} → {c['page_source_pair_at_1']:.0%}, "
                f"MRR {t['mrr']:.2f} → {c['mrr']:.2f}"
            )
    if "--json" in sys.argv:
        print(json.dumps(raporlar, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
