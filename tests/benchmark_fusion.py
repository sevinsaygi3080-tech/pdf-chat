"""Fusion uçtan uca benchmark — kullanıcının gördüğü arama katmanını ölçer.

Run with: ``python tests/benchmark_fusion.py`` (kapı: ``--gate``)

Mevcut ölçümler (benchmark_gercek_derlem, benchmark_synthetic_qa) yalnız
BM25'i ölçer; kullanıcı ise BM25 + FastEmbed + ağırlıklı birleşim alır.
Bu araç aynı 93 çiftlik gerçek altın seti ÜÇ katmanda koşar:

  A ``bm25``      — yalnız BM25 sayfa-sıralaması (gerçek-derlem ölçümüyle aynı
                    yol; taban: %67,7 pair@1 / %90,3 pair@5 / MRR 0,783)
  B ``semantic``  — yalnız FastEmbed paragraf-vektörleri (sayfa-başına maks kosinüs)
  C ``fusion``    — uygulamanın ChatEngine._hybrid_smart_context skorlamasının
                    aynadaki yansıması (aşağıda sabitleri listelenir)

Katman D (cross-encoder reranker / öğrenen puanlayıcı) kapsam dışıdır:
uygulamanın retrieval fusion'ında reranker çağrısı yoktur (yalnız kullanılmayan
``SemanticSearchEngine.hybrid_search``'ta vardır) ve öğrenen puanlayıcı
cevap-üretim katmanında cümle seçer — ayrı aday.

Yansıyan fusion sabitleri (``pdf_chat_app_v44._hybrid_smart_context``):
  - get_top_chunks / search_detailed top_k=50
  - ``_hybrid_normalized_scores``: min-max + (iki kaynak varken) 0.75·değer
    + 0.25·RRF(k=60) — bu fonksiyon uygulama modülünden DOĞRUDAN import edilir
  - anahtar = (page_idx, görünür-metin); görünür metin = ``\\n[...]`` kesmesi
  - her anahtar için kaynak-başına maks skor; final = 0.5·bm25 + 0.5·semantik
  - ilk-2 sıradaki parçanın aynı-sayfa komşusu ×0.65 bonus (uygulamadaki
    ``_verified_next_chunk`` ile — benchmark BM25'i overlap-işaretli parça
    üretmezse komşu katkısı yalnız semantik tarafından gelir)
Sayfa-getirimi metriği: anahtar skorlarının sayfa-başına maksimumu (uygulamanın
``search_pages`` maks stratejisiyle uyumlu). Sayfa-numarası bonusu (sorgu içinde
"s. 42" geçmesi) ölçülmez — altın-set soruları sayfa numarası içermez.

Çevrimdışılık ve determinizm:
  - FastEmbed modeli yereldir (data/system/fastembed; MiniLM-L12 ONNX).
  - ``PDFCHAT_EMBED_ISLEM=yerel`` ile embedding havuzu süreç-içi zorlanır.
  - Vektörler ``tests/.fusion_vektor_cache/`` altında parça-metni SHA'sıyla
    saklanır; chunking sabitse (parça listesi birebir aynıysa) yeniden
    gömme yapılmaz. ``--taze`` önbelleği yok sayar.
  - FAISS benchmark'ta zorla kapatılır (``_faiss_index=None``) — önbellek-li
    ve önbellek-siz koşum aynı numpy yolunu kullansın diye.

Ortam-notu: referans ortam ``.venv`` (pymupdf 1.28.2, bm25s) — CI ile aynı.
"""
from __future__ import annotations

from pathlib import Path
import hashlib
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import benchmark_gercek_derlem as bg  # noqa: E402  (aynı altın-set + BM25 yolu)

import benchmark_synthetic_qa as bq  # noqa: E402

app = bq.app  # pdf_chat_app_v44 modülü (SemanticIndex + fusion yardımcıları)

import numpy as np  # noqa: E402  (app importundan sonra — fastembed ortamı hazır)

VEKTOR_OZBELLEK = Path(__file__).resolve().parent / ".fusion_vektor_cache"
FUSION_TOP_K = 50          # uygulama: _hybrid_smart_context top_k=50
BM25_AGIRLIK = 0.5         # uygulama sabiti
SEMANTIK_AGIRLIK = 0.5     # uygulama sabiti
KOMSU_CARPan = 0.65        # uygulama sabiti (ilk-2 parçanın komşusuna)


def _chunk_key(page_idx: int, text: str) -> tuple[int, str]:
    """Uygulamadaki chunk_key birebir kopyası (görünür-metin kimliği)."""
    import re
    visible = re.sub(r"\n\[\.\.\.\].*$", "", text, flags=re.DOTALL).strip()
    return page_idx, visible


def _semantik_sayfa_siralamasi(sem_index, soru: str, k: int = 10) -> list[int]:
    """Yalnız-semantic sayfa sıralaması: parça kosinüsü → sayfa-başına maks."""
    detay = sem_index.search_detailed(soru, top_k=FUSION_TOP_K)
    if not detay:
        return []
    sayfa_skor: dict[int, float] = {}
    for _cidx, page_idx, skor, _metin in detay:
        sayfa_skor[page_idx] = max(sayfa_skor.get(page_idx, 0.0), skor)
    return [p for p, _ in sorted(sayfa_skor.items(), key=lambda kv: (-kv[1], kv[0]))][:k]


def _fusion_sayfa_siralamasi(bm25_index, sem_index, soru: str, k: int = 10) -> list[int]:
    """ChatEngine._hybrid_smart_context skorlamasının sayfa-seviyesi yansıması.

    Uygulama birleşimden sonra bağlam-bütçesiyle parça seçer
    (``_select_ranked_evidence``); bu benchmark getirme-sıralamasını ölçtüğü
    için seçim katmanı alınmaz — birleşik parça skorları sayfa-başına toplanır.
    """
    bm25_parcalar = bm25_index.get_top_chunks(soru, top_k=FUSION_TOP_K)
    sem_parcalar = sem_index.search_detailed(soru, top_k=FUSION_TOP_K)
    if not bm25_parcalar and not sem_parcalar:
        return []

    use_rank = bool(bm25_parcalar and sem_parcalar)
    bm25_skorlar = app._hybrid_normalized_scores(
        [s for _c, _p, s, _t in bm25_parcalar], use_rank)
    sem_skorlar = app._hybrid_normalized_scores(
        [s for _c, _p, s, _t in sem_parcalar], use_rank)

    bm25_eniyi: dict[tuple[int, str], float] = {}
    sem_eniyi: dict[tuple[int, str], float] = {}
    anahtarlar: set[tuple[int, str]] = set()

    for sira, (_cidx, page_idx, _skor, metin) in enumerate(bm25_parcalar):
        anahtar = _chunk_key(page_idx, metin)
        if not anahtar[1]:
            continue
        bm25_eniyi[anahtar] = max(bm25_eniyi.get(anahtar, 0.0), bm25_skorlar[sira])
        anahtarlar.add(anahtar)
        if sira < 2:
            komsu = app._verified_next_chunk(bm25_index, _cidx, page_idx, metin)
            if komsu:
                k_anahtar = _chunk_key(page_idx, komsu[1])
                bm25_eniyi[k_anahtar] = max(bm25_eniyi.get(k_anahtar, 0.0),
                                            bm25_skorlar[sira] * KOMSU_CARPan)
                anahtarlar.add(k_anahtar)

    for sira, (_cidx, page_idx, _skor, metin) in enumerate(sem_parcalar):
        anahtar = _chunk_key(page_idx, metin)
        if not anahtar[1]:
            continue
        sem_eniyi[anahtar] = max(sem_eniyi.get(anahtar, 0.0), sem_skorlar[sira])
        anahtarlar.add(anahtar)
        if sira < 2:
            komsu = app._verified_next_chunk(sem_index, _cidx, page_idx, metin)
            if komsu:
                k_anahtar = _chunk_key(page_idx, komsu[1])
                sem_eniyi[k_anahtar] = max(sem_eniyi.get(k_anahtar, 0.0),
                                           sem_skorlar[sira] * KOMSU_CARPan)
                anahtarlar.add(k_anahtar)

    sayfa_skor: dict[int, float] = {}
    for anahtar in anahtarlar:
        skor = (BM25_AGIRLIK * bm25_eniyi.get(anahtar, 0.0)
                + SEMANTIK_AGIRLIK * sem_eniyi.get(anahtar, 0.0))
        sayfa_skor[anahtar[0]] = max(sayfa_skor.get(anahtar[0], float("-inf")), skor)
    return [p for p, _ in sorted(sayfa_skor.items(), key=lambda kv: (-kv[1], kv[0]))][:k]


def _chunk_sha(parcalar: list[str]) -> str:
    return hashlib.sha256(
        json.dumps(parcalar, ensure_ascii=False).encode("utf-8")).hexdigest()


def _bos_semantik_nesne(parcalar: list[str], page_map: list[int], meta: list[dict],
                        embeddings: np.ndarray):
    """Model yüklemeden cache'den dönen SemanticIndex eşleniği.

    search_detailed model=None görünce lazy yükler — ilk sorguda model
    açılır, sonuç uygulamanın numpy yoluyla birebir aynıdır.
    """
    idx = object.__new__(app.SemanticIndex)
    idx.model = None
    idx._cache_signature = None
    idx._cache_dimension = None
    idx.embeddings = embeddings
    idx._chunks = parcalar
    idx._page_map = page_map
    idx._chunk_metadata = meta
    idx._faiss_index = None
    idx._faiss_norm = False
    idx._pages_onbellek = None
    return idx


def _semantik_indeks_kur(anahtar: str, text: str, taze: bool = False):
    """SemanticIndex kur — parça-metni SHA'lı vektör önbelleğiyle.

    Önbellek geçerliliği: parça listesi (chunking çıktısı) birebir aynıysa
    vektörler yeniden kullanılır; farklıysa yeniden gömülür. Parça listesi
    her koşumda yeniden üretilir (ucuz) — böylece chunking değişimi
    eski vektörleri sessizce kullanamaz.
    """
    from pdfchat_chunking import split_document_with_metadata
    parcalar, page_map, meta = split_document_with_metadata(text)
    if not parcalar:
        return None, {"kaynak": "bos"}
    sha = _chunk_sha(parcalar)

    VEKTOR_OZBELLEK.mkdir(parents=True, exist_ok=True)
    onbellek_yolu = VEKTOR_OZBELLEK / f"{anahtar}_{sha[:12]}.npz"
    if not taze and onbellek_yolu.is_file():
        try:
            kayit = np.load(onbellek_yolu)
            if str(kayit["chunk_sha"]) == sha:
                idx = _bos_semantik_nesne(parcalar, page_map, meta, kayit["emb"])
                return idx, {"kaynak": "onbellek"}
        except (OSError, ValueError, KeyError) as e:
            print(f"UYARI: {anahtar} vektör önbelleği okunamadı ({e}); yeniden gömülüyor")
    elif not taze:
        # Eski-anahtarlı dosyaları temizle (parça listesi değişti).
        for eski in VEKTOR_OZBELLEK.glob(f"{anahtar}_*.npz"):
            eski.unlink(missing_ok=True)

    sem = app.SemanticIndex()
    sem._faiss_index = None  # benchmark'ta FAISS kapalı — tek numpy yolu
    sem.build(text)
    if not sem.is_ready:
        return None, {"kaynak": "hazir-degil"}
    np.savez_compressed(onbellek_yolu, emb=np.asarray(sem.embeddings),
                        chunk_sha=np.array(sha))
    return sem, {"kaynak": "yeni-gomme", "parca": len(parcalar)}


def run_benchmark(kitap_suzgeci: set[str] | None = None, taze: bool = False,
                  onbellek_ister: bool = False) -> dict:
    import tomllib
    toml = tomllib.loads(bg.CIFT_DOSYASI.read_text(encoding="utf-8"))
    ciftler = toml["cift"]
    yollar = bg._kitap_yollari(toml.get("kaynak", {}))

    metinler: dict[str, str] = {}
    atlanan: list[str] = []
    for anahtar in sorted({c["kitap"] for c in ciftler}):
        if kitap_suzgeci and anahtar not in kitap_suzgeci:
            continue
        yol = yollar.get(anahtar)
        if yol is None or not yol.is_file():
            atlanan.append(anahtar)
            continue
        metinler[anahtar] = bq.app.read_pdf_cached(str(yol))[0]
    if atlanan:
        for anahtar in atlanan:
            print(f"ATLANDI: {anahtar} — PDF bulunamadı: {yollar.get(anahtar)}")
    olculen = [c for c in ciftler if c["kitap"] in metinler]
    if not olculen:
        return {"atlandi": True, "atlanan": atlanan}
    if onbellek_ister:
        eksik = _onbellek_eksik(metinler)
        if eksik:
            return {"atlandi_onbellek": eksik, "cift_sayisi": len(olculen)}

    indeksler: dict[str, tuple[object, object]] = {}
    sem_bilgi: dict[str, dict] = {}
    for anahtar, metin in sorted(metinler.items()):
        bm25 = bg._indeks_kur(metin)
        sem, bilgi = _semantik_indeks_kur(anahtar, metin, taze=taze)
        indeksler[anahtar] = (bm25, sem)
        sem_bilgi[anahtar] = bilgi
        print(f"İndeks: {anahtar} — bm25={type(bm25).__name__}, "
              f"semantic={bilgi.get('kaynak', '?')}"
              + (f" ({bilgi['parca']} parça)" if bilgi.get("parca") else ""))

    katmanlar = ("bm25", "semantic", "fusion")
    siralamalar: dict[str, list[int | None]] = {k: [] for k in katmanlar}
    kitap_grubu: dict[str, dict[str, list[int | None]]] = {}
    farklar: list[dict] = []
    for c in olculen:
        bm25, sem = indeksler[c["kitap"]]
        kanit = c["sayfa"] - 1
        sira_a = bg._sayfa_siralamasi(bm25, c["soru"])
        sira_b = _semantik_sayfa_siralamasi(sem, c["soru"]) if sem is not None else []
        sira_c = _fusion_sayfa_siralamasi(bm25, sem, c["soru"]) if sem is not None else []
        rank_a = sira_a.index(kanit) + 1 if kanit in sira_a else None
        rank_b = sira_b.index(kanit) + 1 if kanit in sira_b else None
        rank_c = sira_c.index(kanit) + 1 if kanit in sira_c else None
        siralamalar["bm25"].append(rank_a)
        siralamalar["semantic"].append(rank_b)
        siralamalar["fusion"].append(rank_c)
        grup = kitap_grubu.setdefault(c["kitap"], {k: [] for k in katmanlar})
        grup["bm25"].append(rank_a)
        grup["semantic"].append(rank_b)
        grup["fusion"].append(rank_c)
        if (rank_c is None) != (rank_a is None) or (
                rank_a is not None and rank_c is not None and rank_c != rank_a):
            farklar.append({
                "cift": f"{c['kitap']} s.{c['sayfa']}",
                "soru": c["soru"],
                "bm25": rank_a, "semantic": rank_b, "fusion": rank_c,
            })

    rapor = {
        "cift_sayisi": len(olculen),
        "atlanan": atlanan,
        "semantic_onbellek": {k: v.get("kaynak") for k, v in sem_bilgi.items()},
        "katmanlar": {k: bg._metrikler(v) for k, v in siralamalar.items()},
        "kitaplar": {k: {kk: bg._metrikler(vv) for kk, vv in g.items()}
                     for k, g in sorted(kitap_grubu.items())},
        "farklar": farklar,
    }
    return rapor


def _satir(ad: str, m: dict) -> str:
    if m.get("count", 0) == 0:
        return f"{ad:10s} n=0"
    return (f"{ad:10s} n={m['count']:<3d} pair@1={m['pair_at_1']:>6.1%}  "
            f"pair@5={m['pair_at_5']:>6.1%}  MRR={m['mrr']:.3f}")


def _onbellek_eksik(metinler: dict[str, str]) -> list[str]:
    """Vektör önbelleği olmayan kitaplar (chunking-çıkışı SHA'sıyla kontrol).

    Kapının CI-yolunda kullanılır: soğuk önbellek = ~75 dk gömme sürprizi
    olmamalı; o durumda kapı ATLANIR (USB-yok kuralıyla aynı töre).
    """
    from pdfchat_chunking import split_document_with_metadata
    eksik = []
    for anahtar, text in sorted(metinler.items()):
        parcalar, _pm, _m = split_document_with_metadata(text)
        if not parcalar:
            continue
        sha = _chunk_sha(parcalar)
        if not (VEKTOR_OZBELLEK / f"{anahtar}_{sha[:12]}.npz").is_file():
            eksik.append(anahtar)
    return eksik


def main() -> None:
    args = sys.argv[1:]
    taze = "--taze" in args
    onbellek_ister = "--gate-onbellek-ister" in args
    kitap_suzgeci = None
    if "--kitap" in args:
        i = args.index("--kitap")
        kitap_suzgeci = set(args[i + 1:])
    rapor = run_benchmark(kitap_suzgeci=kitap_suzgeci, taze=taze,
                          onbellek_ister=onbellek_ister)
    if rapor.get("atlandi"):
        print("ATLANDI: ölçülecek kitap yok (USB takılı değil?)")
        return
    if rapor.get("atlandi_onbellek"):
        print("FUSION KAPISI ATLANDI — vektör önbelleği soğuk: "
              + ", ".join(rapor["atlandi_onbellek"]))
        print("  Isıtma (tek seferlik ~75 dk): "
              "PDFCHAT_EMBED_ISLEM=yerel .venv/bin/python tests/benchmark_fusion.py")
        return

    katman = rapor["katmanlar"]
    print(f"\nFusion uçtan uca ölçüm ({rapor['cift_sayisi']} çift, gerçek altın set)")
    for ad in ("bm25", "semantic", "fusion"):
        print("  " + _satir(ad, katman[ad]))

    a1 = katman["bm25"]["pair_at_1"]
    c1 = katman["fusion"]["pair_at_1"]
    yon = "↑" if c1 > a1 else ("↓" if c1 < a1 else "=")
    print(f"\nFusion etkisi (pair@1): BM25 {a1:.1%} → fusion {c1:.1%} {yon} "
          f"({(c1 - a1) * 100:+.1f} puan); {len(rapor['farklar'])} çiftte rank değişti")
    for f in rapor["farklar"][:12]:
        print(f"  {f['cift']}: bm25={f['bm25']} sem={f['semantic']} fusion={f['fusion']}"
              f" — {f['soru'][:56]}")

    print("\nKitap-başı (bm25 / semantic / fusion pair@1):")
    for kitap, g in rapor["kitaplar"].items():
        hucre = []
        for ad in ("bm25", "semantic", "fusion"):
            m = g[ad]
            hucre.append("—" if m.get("count", 0) == 0 else f"{m['pair_at_1']:.0%}")
        print(f"  {kitap:12s} {' / '.join(hucre)}")

    if "--json" in args:
        jyol = Path(args[args.index("--json") + 1])
        jyol.write_text(json.dumps(rapor, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\nJSON rapor: {jyol}")

    if "--gate" in args:
        # CI kapısı (2026-12-16, ilk ölçüm: 93 çift):
        #   bm25     pair@1=67.7% pair@5=90.3% MRR=0.783  (gerçek-derlem tabanıyla birebir)
        #   semantic pair@1=53.8% pair@5=80.6% MRR=0.665
        #   fusion   pair@1=77.4% pair@5=98.9% MRR=0.867  (+9.7 puan pair@1)
        # Eşikler tabanın güvenli altında sabitlenir; gerileme = KIRMIZI.
        # Ayrıca fusion, BM25'i 3 puandan fazla düşürmemeli (kullanıcı-görü
        # birleşim, tek kaynağı köreltip yerini tutmamalı).
        floor = {
            "fusion_pair_at_1": 0.70,
            "fusion_pair_at_5": 0.95,
            "fusion_mrr": 0.82,
        }
        actual = {
            "fusion_pair_at_1": katman["fusion"]["pair_at_1"],
            "fusion_pair_at_5": katman["fusion"]["pair_at_5"],
            "fusion_mrr": katman["fusion"]["mrr"],
        }
        gerileme_marji = 0.03   # fusion, BM25'ten en çok bu kadar düşebilir
        broken = [k for k, want in floor.items() if actual[k] + 1e-9 < want]
        if katman["bm25"]["count"] and katman["fusion"]["count"] and (
                katman["fusion"]["pair_at_1"] < katman["bm25"]["pair_at_1"] - gerileme_marji):
            broken.append(f"fusion gerilemesi: {katman['fusion']['pair_at_1']:.3f} < "
                          f"bm25 {katman['bm25']['pair_at_1']:.3f} − {gerileme_marji}")
        if broken:
            print("GATE FAIL:")
            for b in broken:
                print(f"  {b}")
            raise SystemExit(1)
        print("GATE OK — fusion katmanı taban korumasında.")


if __name__ == "__main__":
    main()
