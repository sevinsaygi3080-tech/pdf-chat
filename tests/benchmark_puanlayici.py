"""Öğrenen cümle puanlayıcının gerçek katkısı — 93 çiftlik altın sette.

Run with: ``python tests/benchmark_puanlayici.py`` (kapı: ``--gate``)

Model (``src/pdfchat_puanlayici.json``, lojistik, 11 özellik) bugüne dek
yalnız İKİ kitaptan kurulan sentetik çiftlerle eğitilmiş ve hiç gerçek
veriyle ölçülmemişti. Bu araç aynı gerçek altın seti (``gercek_altin_set.toml``)
iki koşumda geçirir — tek fark puanlayıcı:

  KAPALI  — ``hizala_cevap`` kurallı skor sırasıyla seçer (model yokmuş gibi)
  AÇIK    — gerçek model adayları yeniden sıralar (uygulamanın bugünkü yolu)

Aday kümesi iki koşumda birebir aynıdır (puanlayıcı yalnız sıralar;
``hizala_cevap`` adayları modelden ÖNCE kurar) — kıyas tarafsızdır.

Ölçülenler (kullanıcı-görü çıktı üzerinden):
  - kaynak-sayfa: cevabın atıf sayfa listesinde kanıt sayfanın sırası
    (hit@1 = ilk atıf kanıt sayfa; MRR). Kullanıcı önce hangi sayfayı görüyor?
  - ilk-madde-çapa: ilk maddede kanıt sayfadan alınan harfiyen çapa var mı?
  - çapa-madde-sırası: çapayı içeren ilk maddenin sırası (MRR).
    Çapa cümle sınırında bölünmüşse çift madde-metriği dışına sayılır.

Yöntem: gerçek ``hizala_cevap`` çağrılır (ayna değil); BM25 indeksi
gerçek-derlem ölçümüyle aynı kurulum. Puanlayıcı toggling in-process
``pdfchat_yerel_anlam._PUANLAYICI`` üzerinden yapılır.

Model dosyası yoksa iki koşum özdeş olur → ATLANDI raporlanır.
Puanlayıcı ölçümü semantik sinyal, vektör kanalı ve e5 rerank
kapılarından izole edilir; bu kanalların ayrı benchmark'ları vardır.
Ortam-notu: referans ortam ``.venv`` — CI ile aynı.
"""
from __future__ import annotations

from pathlib import Path
import functools
import json
import os
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import benchmark_gercek_derlem as bg  # noqa: E402  (aynı altın-set + BM25 yolu)

import benchmark_synthetic_qa as bq  # noqa: E402

app = bq.app
import pdfchat_yerel_anlam as ya  # noqa: E402


def _metin_duz(metin: str) -> str:
    return " ".join(metin.split())


def _madde_sirasi(govde: str, capa: str) -> int | None:
    """Çapayı içeren ilk maddenin sırası (1-tabanlı); yoksa None."""
    hedef = _metin_duz(capa)
    if not hedef:
        return None
    for sira, satir in enumerate(govde.split("\n\n"), start=1):
        # "• (s. 12) cümle" düzeni — madde metnini ayıkla
        metin = satir.split(") ", 1)[1] if ") " in satir else satir
        if hedef in _metin_duz(metin):
            return sira
    return None


def _metrikler(siralar: list[int | None]) -> dict:
    adet = len(siralar)
    if not adet:
        return {"count": 0}
    hit1 = sum(1 for r in siralar if r == 1)
    hit2 = sum(1 for r in siralar if r is not None and r <= 2)
    mrr = sum(1.0 / r for r in siralar if r is not None) / adet
    return {"count": adet, "hit1": hit1 / adet, "hit2": hit2 / adet, "mrr": mrr}


def _semantik_kanallari_kapat(fn):
    @functools.wraps(fn)
    def sarmal(*args, **kwargs):
        adlar = ("PDFCHAT_ANLAM_SEMANTIK", "PDFCHAT_HAVUZ_VEKTOR", "PDFCHAT_HAVUZ_RERANK")
        eski = {ad: os.environ.get(ad) for ad in adlar}
        os.environ.update({ad: "0" for ad in adlar})
        try:
            return fn(*args, **kwargs)
        finally:
            for ad, deger in eski.items():
                if deger is None:
                    os.environ.pop(ad, None)
                else:
                    os.environ[ad] = deger
    return sarmal


@_semantik_kanallari_kapat
def run_benchmark(kitap_suzgeci: set[str] | None = None) -> dict:
    import tomllib
    toml = tomllib.loads(bg.CIFT_DOSYASI.read_text(encoding="utf-8"))
    ciftler = toml["cift"]
    yollar = bg._kitap_yollari(toml.get("kaynak", {}))

    metinler: dict[str, str] = {}
    sayfa_sayilari: dict[str, int] = {}
    atlanan: list[str] = []
    for anahtar in sorted({c["kitap"] for c in ciftler}):
        if kitap_suzgeci and anahtar not in kitap_suzgeci:
            continue
        yol = yollar.get(anahtar)
        if yol is None or not yol.is_file():
            atlanan.append(anahtar)
            continue
        metin, sayfa = bq.app.read_pdf_cached(str(yol))
        metinler[anahtar] = metin
        sayfa_sayilari[anahtar] = sayfa
    if atlanan:
        for anahtar in atlanan:
            print(f"ATLANDI: {anahtar} — PDF bulunamadı: {yollar.get(anahtar)}")
    olculen = [c for c in ciftler if c["kitap"] in metinler]
    if not olculen:
        return {"atlandi": True, "atlanan": atlanan}

    model = ya._PUANLAYICI
    if model is None:
        return {"atlandi": True, "atlanan": atlanan, "neden": "model-dosyasi-yok"}

    lemmatizer = bq._DeterministicLemmatizer()
    indeksler = {k: bg._indeks_kur(m) for k, m in metinler.items()}

    siralar = {"kapali": [], "acik": []}          # kaynak-sayfa sırası
    ilk_madde = {"kapali": [], "acik": []}        # 1/0: ilk madde çapayı içeriyor mu
    capa_sira = {"kapali": [], "acik": []}        # çapa maddesinin sırası
    capa_disi = 0                                  # çapa hiçbir maddede yok
    kitap_grubu: dict[str, dict] = {}
    kayiplar: list[dict] = []
    for c in olculen:
        anahtar = c["kitap"]
        kanit = c["sayfa"]
        anlam = ya.anla(c["soru"], lemmatizer=lemmatizer)
        indeks = indeksler[anahtar]
        sonuc: dict[str, tuple[str, list[int]] | None] = {}
        for ad, puanlayici in (("kapali", None), ("acik", model)):
            ya._PUANLAYICI = puanlayici
            sonuc[ad] = ya.hizala_cevap(anlam, metinler[anahtar],
                                        sayfa_sayilari[anahtar],
                                        bm25_index=indeks, lemmatizer=lemmatizer)
        ya._PUANLAYICI = model

        govde_k, kaynak_k = sonuc["kapali"] or ("", [])
        govde_a, kaynak_a = sonuc["acik"] or ("", [])

        def _sayfa_rank(kaynak: list[int]) -> int | None:
            return kaynak.index(kanit) + 1 if kanit in kaynak else None

        sira_k, sira_a = _sayfa_rank(kaynak_k), _sayfa_rank(kaynak_a)
        siralar["kapali"].append(sira_k)
        siralar["acik"].append(sira_a)

        grup = kitap_grubu.setdefault(anahtar, {
            ad: {"sayfa": [], "ilk": [], "capa": []} for ad in ("kapali", "acik")})

        for ad, govde in (("kapali", govde_k), ("acik", govde_a)):
            maddeler = govde.split("\n\n") if govde else []
            ilk = 0
            if maddeler:
                ilk_metin = maddeler[0].split(") ", 1)[1] if ") " in maddeler[0] else maddeler[0]
                ilk = 1 if _metin_duz(c["capa"]) in _metin_duz(ilk_metin) else 0
            ilk_madde[ad].append(ilk if maddeler else None)
            msira = _madde_sirasi(govde, c["capa"]) if govde else None
            capa_sira[ad].append(msira)
            grup[ad]["sayfa"].append(sira_k if ad == "kapali" else sira_a)
            grup[ad]["ilk"].append(ilk if maddeler else None)
            grup[ad]["capa"].append(msira)
        if _madde_sirasi(govde_k, c["capa"]) is None and \
           _madde_sirasi(govde_a, c["capa"]) is None:
            capa_disi += 1
        if sira_a != sira_k:
            kayiplar.append({
                "cift": f"{anahtar} s.{kanit}",
                "soru": c["soru"],
                "kapali": sira_k, "acik": sira_a,
                "ilk_madde_degisti": ilk_madde["kapali"][-1] != ilk_madde["acik"][-1],
            })

    rapor = {
        "cift_sayisi": len(olculen),
        "atlanan": atlanan,
        "capa_disi_madde": capa_disi,
        "kaynak_sayfa": {ad: _metrikler(v) for ad, v in siralar.items()},
        "ilk_madde_capa": {
            ad: ({"count": len([x for x in v if x is not None]),
                  "oran": (sum(x or 0 for x in v) /
                           max(1, len([x for x in v if x is not None])))}
                 if any(x is not None for x in v) else {"count": 0})
            for ad, v in ilk_madde.items()},
        "capa_madde_sirasi": {ad: _metrikler(v) for ad, v in capa_sira.items()},
        "kitaplar": {k: {ad: {"sayfa": _metrikler(g[ad]["sayfa"]),
                              "capa": _metrikler(g[ad]["capa"])}
                          for ad in ("kapali", "acik")}
                     for k, g in sorted(kitap_grubu.items())},
        "farklar": kayiplar,
    }
    return rapor


def _satir(ad: str, m: dict) -> str:
    if m.get("count", 0) == 0:
        return f"{ad:8s} n=0"
    return (f"{ad:8s} n={m['count']:<3d} hit@1={m['hit1']:>6.1%}  "
            f"hit@2={m['hit2']:>6.1%}  MRR={m['mrr']:.3f}")


def main() -> None:
    args = sys.argv[1:]
    kitap_suzgeci = None
    if "--kitap" in args:
        i = args.index("--kitap")
        kitap_suzgeci = set(args[i + 1:])
    # Aynı soru/cümle gömmeleri anlam-semantik benchmarkı kasasında tutulur;
    # gecikmeli içe aktarım döngüsel bağı (o modül bu modülü içe aktarır) önler.
    gercek_vektorle = ya._vektorle
    try:
        from benchmark_anlam_semantik import _onbellekli_vektorle

        ya._vektorle = _onbellekli_vektorle
    except Exception:
        pass
    try:
        rapor = run_benchmark(kitap_suzgeci=kitap_suzgeci)
    finally:
        ya._vektorle = gercek_vektorle
    if rapor.get("atlandi"):
        print("ATLANDI:", rapor.get("neden") or "ölçülecek kitap yok")
        return

    ks = rapor["kaynak_sayfa"]
    cs = rapor["capa_madde_sirasi"]
    im = rapor["ilk_madde_capa"]
    print(f"\nPuanlayıcı gerçek-katkı ölçümü ({rapor['cift_sayisi']} çift, "
          f"gerçek altın set; {rapor['capa_disi_madde']} çiftte çapa maddeye sığmadı)")
    print("Kanıt sayfanın atıf listesindeki sırası:")
    for ad in ("kapali", "acik"):
        print("  " + _satir(ad, ks[ad]))
    print("Çapayı içeren maddenin sırası (cümle-seviyesi):")
    for ad in ("kapali", "acik"):
        print("  " + _satir(ad, cs[ad]))
    print("İlk maddede çapa:")
    for ad in ("kapali", "acik"):
        m = im[ad]
        oran = f"{m['oran']:.1%}" if m.get("count") else "—"
        print(f"  {ad:8s} n={m.get('count', 0):<3d} oran={oran}")

    k1 = ks["kapali"]["mrr"]
    a1 = ks["acik"]["mrr"]
    yon = "↑" if a1 > k1 else ("↓" if a1 < k1 else "=")
    print(f"\nPuanlayıcı etkisi (kaynak-sayfa MRR): kapalı {k1:.3f} → "
          f"açık {a1:.3f} {yon} ({(a1 - k1) * 100:+.1f} puan); "
          f"{len(rapor['farklar'])} çiftte sıra değişti")
    for f in rapor["farklar"][:12]:
        print(f"  {f['cift']}: kapalı={f['kapali']} açık={f['acik']}"
              f"{' [ilk madde değişti]' if f['ilk_madde_degisti'] else ''}"
              f" — {f['soru'][:52]}")

    if "--json" in args:
        jyol = Path(args[args.index("--json") + 1])
        jyol.write_text(json.dumps(rapor, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\nJSON rapor: {jyol}")

    if "--gate" in args:
        # Kapı: puanlayıcı AÇIK haldeyken kullanıcı-görü çıktı, KAPALI
        # halin belirgin altına düşmemeli (model köreltme koruması).
        # Eşikler ilk gerçek ölçümde (2026-12-16) sabitlenir.
        gerileme_marji = 0.05
        broken = []
        for ad, m in (("kaynak-sayfa", ks), ("capa-madde", cs)):
            kap, acik = m["kapali"], m["acik"]
            if kap.get("count") and acik.get("count"):
                if acik["mrr"] < kap["mrr"] - gerileme_marji:
                    broken.append(f"{ad} MRR gerilemesi: açık {acik['mrr']:.3f} < "
                                  f"kapalı {kap['mrr']:.3f} − {gerileme_marji}")
        if broken:
            print("GATE FAIL:")
            for b in broken:
                print(f"  {b}")
            raise SystemExit(1)
        print("GATE OK — puanlayıcı açık hali taban korumasında.")


if __name__ == "__main__":
    main()
