"""Gerçek-derlem getirme ölçümü — kullanıcının gerçek PDF'leri üzerinde.

Run with: ``python tests/benchmark_gercek_derlem.py`` (kapı: ``--gate``)

Sentetik süitlerin (benchmark_synthetic_qa, benchmark_ocr_gurultu) tersine
burada derlem, kullanıcının gerçek PDF'leridir; soru→kanıt-sayfa çiftleri
``tests/gercek_altin_set.toml`` dosyasındadır ve her çiftin ``capa`` alanı
kanıt sayfadan HARFİYEN alıntıdır — araç önce çapaları doğrular (altın-set
bütünlüğü), sonra BM25 sayfa-getirimini ölçer.

- PDF konumları TOML'un ``[kaynak.*]`` tablosundan gelir: ``dir =
  "uygulama"`` → uygulama-veri dizini (DATA_DIR/pdf), ``dir = "usb"``
  → ``[kaynak] usb_dir`` kökü (Ventoy bağlantısı; takılı değilse o
  kitabın çiftleri ATLANDI — CI-serbest, kapı yalnız ölçülen kitaplar
  üzerinden değerlenir).
- Ölçüm yalnızca BM25 yoludur (fusion/öğrenen puanlayıcı ayrı aday).
- Çapa bozuksa KIRMIZI çıkar — altın set kendi kendini kanıtlamalıdır.
- Ortam-notu: çıkarım PyMuPDF sürümüne duyarlıdır; referans ortam
  ``.venv`` (pymupdf 1.28.2 — CI ile aynı). Başka ortamda çapa
  doğrulaması KIRMIZI çıkarsa çıkarım farkıdır, altın-set hatası değil.
"""
from pathlib import Path
import sys
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import benchmark_synthetic_qa as bq  # noqa: E402  (aynı indeks-yardımcıları)

CIFT_DOSYASI = Path(__file__).resolve().parent / "gercek_altin_set.toml"


def _metin_duz(metin: str) -> str:
    # PyMuPDF çıkarımı ligature kullanır (ﬁ/ﬂ/ﬀ/ﬃ/ﬄ); altın-set çapaları
    # düz metin yazılır. Karşılaştırmayı çıkarım farkına duyarsız kılmak için
    # ligature'ları ASCII karşılıklarına indirge, sonra boşlukları normalize et.
    for ligature, duz in (("ﬃ", "ffi"), ("ﬄ", "ffl"), ("ﬁ", "fi"),
                          ("ﬂ", "fl"), ("ﬀ", "ff")):
        metin = metin.replace(ligature, duz)
    return " ".join(metin.split())


def _kanit_penceresi(sayfalar: list[str], sayfa_no: int) -> str:
    """Kayıtlı kanıt sayfası + hemen önceki sayfayı normalleştirilmiş birleştirir.

    Bazı çapalar sayfa sınırını aşar (ör. kitap1 s.15: '1992 ile 2014...' s.14
    sonu, '...72 kez yer almıştır' s.15 başı). Her sayfanın başındaki
    '--- Sayfa N ---' işareti ve SONUNDAKI footer numarası ayıklanır; metin
    içindeki numaralar (ör. bölüm başlığındaki '63') korunur. Veri değiştirilmez;
    yalnızca doğrulama çıkarım farklarına (ligature + sayfa sonu) dayanıklı olur.
    """
    import re

    def temiz(sayfa: str) -> str:
        sayfa = re.sub(r"--- Sayfa \d+ ---\s*", "", sayfa)
        sayfa = re.sub(r"\s*\d{1,3}\s*$", "", sayfa)  # yalnızca sayfa footer'ı
        return sayfa

    baslangic = max(0, sayfa_no - 2)  # sayfa_no 1-tabanlı; önceki sayfa dahil
    bitis = min(len(sayfalar), sayfa_no)
    return _metin_duz(" ".join(temiz(s) for s in sayfalar[baslangic:bitis]))


def _kitap_yollari(kaynak: dict) -> dict[str, Path | None]:
    usb_dir = kaynak.get("usb_dir")
    yollar: dict[str, Path | None] = {}
    for anahtar, bilgi in kaynak.items():
        if not isinstance(bilgi, dict):
            continue
        if bilgi.get("dir") == "uygulama":
            kok = Path(bq.app.DATA_DIR) / "pdf"
        elif bilgi.get("dir") == "usb":
            kok = Path(usb_dir) if usb_dir else None
        else:
            kok = None
        yollar[anahtar] = kok / bilgi["dosya"] if kok else None
    return yollar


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
    toml = tomllib.loads(CIFT_DOSYASI.read_text(encoding="utf-8"))
    ciftler = toml["cift"]
    yollar = _kitap_yollari(toml.get("kaynak", {}))

    metinler: dict[str, str] = {}
    sayfa_metinleri: dict[str, list[str]] = {}
    atlanan: list[str] = []
    for anahtar in sorted({c["kitap"] for c in ciftler}):
        yol = yollar.get(anahtar)
        if yol is None or not yol.is_file():
            atlanan.append(anahtar)
            continue
        metin, sayfa_sayisi = bq.app.read_pdf_cached(str(yol))
        metinler[anahtar] = metin
        sayfa_metinleri[anahtar] = metin.split("\f")
        if len(sayfa_metinleri[anahtar]) != sayfa_sayisi:
            print(f"UYARI: {anahtar} sayfa bölmesi ({len(sayfa_metinleri[anahtar])}) "
                  f"bildirilen sayfa sayısı ({sayfa_sayisi}) ile uyuşmuyor")
    if atlanan:
        for anahtar in atlanan:
            print(f"ATLANDI: {anahtar} — PDF bulunamadı: {yollar.get(anahtar)}")
    olculen = [c for c in ciftler if c["kitap"] in metinler]
    if not olculen:
        return {"atlandi": True, "atlanan": atlanan}

    # Altın-set bütünlüğü: her çapa kanıt sayfada harfiyen geçmeli.
    bozuk = []
    for c in olculen:
        sayfalar = sayfa_metinleri[c["kitap"]]
        if not (1 <= c["sayfa"] <= len(sayfalar)):
            bozuk.append((c, "sayfa aralık-dışı"))
            continue
        if _metin_duz(c["capa"]) not in _kanit_penceresi(sayfalar, c["sayfa"]):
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
    for c in olculen:
        sayfa_sirasi = _sayfa_siralamasi(indeksler[c["kitap"]], c["soru"])
        rank = (sayfa_sirasi.index(c["sayfa"] - 1) + 1
                if (c["sayfa"] - 1) in sayfa_sirasi else None)
        siralamalar.append(rank)
        kitap_grubu.setdefault(c["kitap"], []).append(rank)
        if rank is None or rank > 5:
            kayiplar.append((c, rank, sayfa_sirasi[:5]))

    ilk = next(iter(indeksler.values()))
    return {
        "backend": getattr(ilk, "_engine", None) or type(ilk).__name__,
        "cift_sayisi": len(olculen),
        "atlanan": atlanan,
        "overall": _metrikler(siralamalar),
        "by_book": {k: _metrikler(v) for k, v in sorted(kitap_grubu.items())},
        "kayiplar": kayiplar,
    }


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
    if "--gate" in sys.argv[1:]:
        # CI kapısı (2026-12-16): taban kanıtlanmış seviyede sabitlenir;
        # gerileme = KIRMIZI, iyileşme eşiği yükseltmeyi gerektirir.
        # Taban (93 çift, bm25s): %67,7 / %90,3 / 0,783 — eşikler tabanın
        # güvenli altında (tek-kaçak kırılganlığı olmasın). USB takılı
        # değilse ölçülen kitap kalmaz → ATLANDI (serbest).
        floor = {
            "overall_pair_at_1": 0.60,
            "overall_pair_at_5": 0.85,
            "overall_mrr": 0.70,
        }
        actual = {
            "overall_pair_at_1": genel["pair_at_1"],
            "overall_pair_at_5": genel["pair_at_5"],
            "overall_mrr": genel["mrr"],
        }
        broken = [key for key, want in floor.items() if actual[key] + 1e-9 < want]
        if broken:
            print("GATE FAIL — eşik altı metrikler:")
            for key in broken:
                print(f"  {key}: {actual[key]:.3f} < {floor[key]:.3f}")
            raise SystemExit(1)
        print("GATE OK — gerçek-derlem eşikleri sağlanıyor.")
    print(
        "Çapalar kanıt sayfadan harfiyen doğrulandı (altın-set bütünlüğü). "
        "USB'deki kitaplar takılı değilse ATLANDI."
    )


if __name__ == "__main__":
    main()
