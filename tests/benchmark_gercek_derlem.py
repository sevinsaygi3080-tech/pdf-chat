"""Gerçek-derlem getirme ölçümü — kullanıcının gerçek PDF'leri üzerinde.

Run with: ``python tests/benchmark_gercek_derlem.py``

Sentetik süitlerin (benchmark_synthetic_qa, benchmark_ocr_gurultu) tersine
burada derlem, kullanıcının uygulama-veri dizinindeki gerçek PDF'leridir;
soru→kanıt-sayfa çiftleri ``tests/gercek_altin_set.toml`` dosyasındadır ve
her çiftin ``capa`` alanı kanıt sayfadan HARFİYEN alıntıdır — araç önce
çapaları doğrular (altın-set bütünlüğü), sonra BM25 sayfa-getirimini ölçer.

- Ölçüm yalnızca BM25 yoludur (fusion/öğrenen puanlayıcı ayrı aday).
- PDF'ler yoksa araç "atlandı" deyip 0 ile çıkar (CI'da kullanıcı-verisi
  olmayan makinelere serbesttir); çapa bozuksa KIRMIZI çıkar — altın set
  kendi kendini kanıtlamalıdır.
- Kapı YOK: eşik, çift sayısı 50-100'e ulaşınca yazılır (taban çizgisi
  dogrulama/gercek-derlem-altin-seti-20261216.md).
- Ortam-notu: çıkarım PyMuPDF sürümüne duyarlıdır; referans ortam
  `.venv` (pymupdf 1.28.2 — CI ile aynı). Başka ortamda çapa
  doğrulaması KIRMIZI çıkarsa çıkarım farkıdır, altın-set hatası değil.
"""
from pathlib import Path
import sys
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import benchmark_synthetic_qa as bq  # noqa: E402  (aynı indeks-yardımcıları)

KITAPLAR = {
    "kitap1": "Dirençlilikten Nefret Ediyorum.pdf",
    "kitap2": "ikideniz - Kur’an’da Geçen Gruplar_ Grup Dinamiği, Ruhsal Yapı ve Düşünme Biçimleri Üzerine Bir İnceleme.pdf",
}
CIFT_DOSYASI = Path(__file__).resolve().parent / "gercek_altin_set.toml"


def _metin_duz(metin: str) -> str:
    return " ".join(metin.split())


def _pdf_yolu(anahtar: str) -> Path | None:
    dizin = Path(bq.app.DATA_DIR) / "pdf"
    yol = dizin / KITAPLAR[anahtar]
    return yol if yol.is_file() else None


def _sayfalar(metin: str) -> list[str]:
    return metin.split("\f")


def _sayfa_siralamasi(index, soru: str, k: int = 10) -> list[int]:
    """get_top_pages mantığı (toplam + sayım bonusu) — iki backend ortak."""
    chunks = index.get_top_chunks(soru, top_k=k * 3)
    if not chunks:
        return []
    skorlar: dict[int, float] = {}
    for _cidx, page_idx, skor, _metin in chunks:
        skorlar[page_idx] = skorlar.get(page_idx, 0.0) + skor
    return [p for p, _ in sorted(skorlar.items(), key=lambda kv: (-kv[1], kv[0]))][:k]


def _indeks_kur(text: str):
    """benchmark_ocr_gurultu ile aynı backend seçimi."""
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


def _metrikler(siralamalar: list[int | None]) -> dict:
    adet = len(siralamalar)
    if not adet:
        return {"count": 0}
    hit1 = sum(1 for r in siralamalar if r == 1)
    hit5 = sum(1 for r in siralamalar if r is not None and r <= 5)
    mrr = sum(1.0 / r for r in siralamalar if r is not None) / adet
    return {
        "count": adet,
        "pair_at_1": hit1 / adet,
        "pair_at_5": hit5 / adet,
        "mrr": mrr,
    }


def run_benchmark() -> dict:
    ciftler = tomllib.loads(CIFT_DOSYASI.read_text(encoding="utf-8"))["cift"]
    metinler: dict[str, str] = {}
    sayfa_metinleri: dict[str, list[str]] = {}
    for anahtar in sorted({c["kitap"] for c in ciftler}):
        yol = _pdf_yolu(anahtar)
        if yol is None:
            print(f"ATLANDI: {anahtar} PDF'i bulunamadı: {KITAPLAR[anahtar]}")
            return {"atlandi": True}
        metin, sayfa_sayisi = bq.app.read_pdf_cached(str(yol))
        metinler[anahtar] = metin
        sayfa_metinleri[anahtar] = _sayfalar(metin)
        if len(sayfa_metinleri[anahtar]) != sayfa_sayisi:
            print(f"UYARI: {anahtar} sayfa bölmesi ({len(sayfa_metinleri[anahtar])}) "
                  f"bildirilen sayfa sayısı ({sayfa_sayisi}) ile uyuşmuyor")

    # Altın-set bütünlüğü: her çapa kanıt sayfada harfiyen geçmeli.
    bozuk = []
    for c in ciftler:
        sayfalar = sayfa_metinleri[c["kitap"]]
        if not (1 <= c["sayfa"] <= len(sayfalar)):
            bozuk.append((c, "sayfa aralık-dışı"))
            continue
        if _metin_duz(c["capa"]) not in _metin_duz(sayfalar[c["sayfa"] - 1]):
            bozuk.append((c, "çapa sayfada yok"))
    if bozuk:
        print("ALTIN-SET BOZUK — çapa doğrulaması geçemedi:")
        for c, neden in bozuk:
            print(f"  {c['kitap']} s.{c['sayfa']}: {neden} — capa: {c['capa'][:60]}…")
        raise SystemExit(1)

    indeksler = {k: _indeks_kur(m) for k, m in metinler.items()}
    siralamalar: list[int | None] = []
    kitap_grubu: dict[str, list[int | None]] = {}
    kayiplar = []
    for c in ciftler:
        sayfalar = _sayfa_siralamasi(indeksler[c["kitap"]], c["soru"])
        rank = sayfalar.index(c["sayfa"] - 1) + 1 if (c["sayfa"] - 1) in sayfalar else None
        siralamalar.append(rank)
        kitap_grubu.setdefault(c["kitap"], []).append(rank)
        if rank is None or rank > 5:
            kayiplar.append((c, rank, sayfalar[:5]))

    rapor = {
        "backend": getattr(next(iter(indeksler.values())), "_engine", None)
        or type(next(iter(indeksler.values()))).__name__,
        "cift_sayisi": len(ciftler),
        "overall": _metrikler(siralamalar),
        "by_book": {k: _metrikler(v) for k, v in sorted(kitap_grubu.items())},
        "kayiplar": kayiplar,
    }
    return rapor


def main() -> None:
    rapor = run_benchmark()
    if rapor.get("atlandi"):
        return
    genel = rapor["overall"]
    print(
        f"Gerçek-derlem ölçümü ({rapor['cift_sayisi']} çift; "
        f"backend={rapor['backend']}; yalnız BM25 yolu)"
    )
    print(
        f"Genel: pair@1={genel['pair_at_1']:.1%}, "
        f"pair@5={genel['pair_at_5']:.1%}, MRR={genel['mrr']:.3f}"
    )
    for kitap, m in rapor["by_book"].items():
        print(
            f"{kitap}: n={m['count']}, pair@1={m['pair_at_1']:.1%}, "
            f"pair@5={m['pair_at_5']:.1%}, MRR={m['mrr']:.3f}"
        )
    if rapor["kayiplar"]:
        print("@5 kaçırılan çiftler:")
        for c, rank, ilk5 in rapor["kayiplar"]:
            print(f"  {c['kitap']} s.{c['sayfa']} (rank={rank}): {c['soru'][:60]}")
            print(f"    ilk-5: {[p + 1 for p in ilk5]}")
    print(
        "Çapalar kanıt sayfadan harfiyen doğrulandı (altın-set bütünlüğü). "
        "Kapı yok: eşik 50-100 çiftte yazılır."
    )


if __name__ == "__main__":
    main()
