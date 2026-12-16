"""Aday-180: skor-0 tamamlama (kural-A) — gerçek altın set.

Run with: ``python tests/benchmark_skor0_tamamla.py`` (kapı: ``--gate``)

4e teşhisinin ``kosu-tumu-elisti`` sınıfı (7 çift): çapa-parçası BM25
top-40'ta ama çapayı oluşturan cümlelerin tamamı ``_cumle_skoru == 0`` —
``skor > 0`` şartı onları havuza hiç sokmuyor. Kural-A: parçada ≥1 pozitif
cümle varsa (sorgu o parçayı sözcüksel olarak buldu), parçanın skor-0
cümleleri de aday olur; sırayı aday-178 sinyali taşır. Aday-179 dersi burada
sınır olarak işler: yalnız sorguya sözcüksel olarak yakın parçaların
içeriği tamamlanır; ilgisiz parçalardan gelen skor-0 adaylar yok.

İki koşum — tek fark tamamlama (semantic sinyal her ikisinde de AÇIK):

  KAPALI  — bugünkü yol (PDFCHAT_HAVUZ_SKOR0=0)
  AÇIK    — kural-A açık (PDFCHAT_HAVUZ_SKOR0=1)

Vektör kasası aday-178/179 benchmarklarıyla paylaşımlı (tests/.anlam_vektor_cache/);
bu dosya süreç-içi bellek katmanını benchmark_havuz_vektor'den alır.

Ortam-notu: referans ortam ``.venv`` — CI ile aynı; USB derlem takılı olmalı.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import benchmark_gercek_derlem as bg  # noqa: E402
import benchmark_puanlayici as bp  # noqa: E402  (metrik yardımcıları)
import benchmark_synthetic_qa as bq  # noqa: E402

app = bq.app
import pdfchat_yerel_anlam as ya  # noqa: E402

from benchmark_havuz_vektor import (  # noqa: E402
    VEKTOR_OZBELLEK,
    _onbellekli_vektorle,
    _model_adi,
)


def _tek_kosum(ciftler: list[dict], metinler: dict[str, str],
               sayfa_sayilari: dict[str, int], indeksler: dict,
               lemmatizer) -> dict:
    """Bir koşum: hizala_cevap yolu (tamamlama env'i o anki değerine göre)."""
    siralar: list[int | None] = []
    ilk_madde: list[int | None] = []
    capa_sira: list[int | None] = []
    kitap_grubu: dict[str, dict] = {}
    kayiplar: list[dict] = []
    for c in ciftler:
        anahtar, kanit = c["kitap"], c["sayfa"]
        if anahtar not in metinler:
            continue
        anlam = ya.anla(c["soru"], lemmatizer=lemmatizer)
        sonuc = ya.hizala_cevap(anlam, metinler[anahtar],
                                sayfa_sayilari[anahtar],
                                bm25_index=indeksler[anahtar],
                                lemmatizer=lemmatizer)
        govde, kaynak = sonuc or ("", [])
        sira = kaynak.index(kanit) + 1 if kanit in kaynak else None
        siralar.append(sira)
        maddeler = govde.split("\n\n") if govde else []
        ilk = 0
        if maddeler:
            ilk_metin = maddeler[0].split(") ", 1)[1] if ") " in maddeler[0] else maddeler[0]
            ilk = 1 if bp._metin_duz(c["capa"]) in bp._metin_duz(ilk_metin) else 0
        ilk_madde.append(ilk if maddeler else None)
        msira = bp._madde_sirasi(govde, c["capa"]) if govde else None
        capa_sira.append(msira)
        grup = kitap_grubu.setdefault(anahtar, {"sayfa": [], "ilk": [], "capa": []})
        grup["sayfa"].append(sira)
        grup["ilk"].append(ilk if maddeler else None)
        grup["capa"].append(msira)
        if sira is not None and sira > 1 or (sira is None and ilk == 0 and maddeler):
            kayiplar.append({"cift": f"{anahtar} s.{kanit}",
                             "soru": c["soru"], "sira": sira, "ilk": ilk,
                             "capa_sira": msira})
    return {
        "cift_sayisi": len(siralar),
        "kaynak_sayfa": bp._metrikler(siralar),
        "ilk_madde_capa": {
            "count": len([x for x in ilk_madde if x is not None]),
            "oran": (sum(x or 0 for x in ilk_madde) /
                     max(1, len([x for x in ilk_madde if x is not None])))
            if any(x is not None for x in ilk_madde) else 0.0,
        },
        "capa_madde_sirasi": bp._metrikler(capa_sira),
        "kitaplar": {k: {"sayfa": bp._metrikler(g["sayfa"]),
                         "ilk_oran": (sum(x or 0 for x in g["ilk"]) /
                                      max(1, len([x for x in g["ilk"] if x is not None])))
                         if any(x is not None for x in g["ilk"]) else 0.0,
                         "capa": bp._metrikler(g["capa"])}
                     for k, g in sorted(kitap_grubu.items())},
        "kayiplar": kayiplar,
    }


def run_benchmark(kitap_suzgeci: set[str] | None = None,
                  onbellek_ister: bool = False) -> dict:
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

    lemmatizer = bq._DeterministicLemmatizer()
    indeksler = {k: bg._indeks_kur(m) for k, m in metinler.items()}

    if onbellek_ister and not _kapsama_gecerli(len(olculen)):
        return {"atlandi_onbellek": ["kapsama-marker-yok"], "cift_sayisi": len(olculen)}

    gercek_vektorle = ya._vektorle
    os.environ["PDFCHAT_ANLAM_SEMANTIK"] = "1"
    os.environ["PDFCHAT_HAVUZ_VEKTOR"] = "0"  # aday-179 ölçüm-negatif: kapalı
    try:
        ya._vektorle = _onbellekli_vektorle

        os.environ["PDFCHAT_HAVUZ_SKOR0"] = "0"
        basla = time.time()
        kapali = _tek_kosum(olculen, metinler, sayfa_sayilari, indeksler, lemmatizer)
        sure_kapali = time.time() - basla

        os.environ["PDFCHAT_HAVUZ_SKOR0"] = "1"
        basla = time.time()
        acik = _tek_kosum(olculen, metinler, sayfa_sayilari, indeksler, lemmatizer)
        sure_acik = time.time() - basla

        from benchmark_havuz_vektor import _KASA
        if _KASA is not None:
            _KASA.kaydet()
        _kapsama_yaz(len(olculen))
    finally:
        ya._vektorle = gercek_vektorle
        os.environ["PDFCHAT_HAVUZ_SKOR0"] = "0"

    return {
        "cift_sayisi": len(olculen),
        "atlanan": atlanan,
        "sure": {"kapali": round(sure_kapali, 1), "acik": round(sure_acik, 1)},
        "kapali": kapali,
        "acik": acik,
    }


def _kapsama_yolu() -> Path:
    return VEKTOR_OZBELLEK / "kapsama-skor0.json"


def _kapsama_yaz(cift_sayisi: int) -> None:
    VEKTOR_OZBELLEK.mkdir(parents=True, exist_ok=True)
    _kapsama_yolu().write_text(json.dumps({
        "model": _model_adi(),
        "kesit": ya._SKOR0_CUMLE_KESITI,
        "cift": cift_sayisi,
    }, ensure_ascii=False), encoding="utf-8")


def _kapsama_gecerli(cift_sayisi: int) -> bool:
    try:
        kayit = json.loads(_kapsama_yolu().read_text(encoding="utf-8"))
        return (kayit.get("model") == _model_adi()
                and kayit.get("kesit") == ya._SKOR0_CUMLE_KESITI
                and int(kayit.get("cift", 0)) >= cift_sayisi)
    except (OSError, ValueError, TypeError):
        return False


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
    rapor = run_benchmark(kitap_suzgeci=kitap_suzgeci,
                          onbellek_ister="--gate-onbellek-ister" in args)
    if rapor.get("atlandi"):
        print("ATLANDI:", rapor.get("atlanan") or "ölçülecek kitap yok")
        return
    if rapor.get("atlandi_onbellek"):
        print("ATLANDI (gate-onbellek-ister): vektör önbelleği soğuk — "
              + ", ".join(rapor["atlandi_onbellek"]))
        return

    k, a = rapor["kapali"], rapor["acik"]
    print(f"\nAday-180 skor-0 tamamlama ölçümü ({rapor['cift_sayisi']} çift, "
          f"gerçek altın set; kesit={ya._SKOR0_CUMLE_KESITI}; "
          f"süre {rapor['sure']['kapali']}s/{rapor['sure']['acik']}s)")
    print("Kanıt sayfanın atıf listesindeki sırası:")
    for ad, m in (("kapalı", k["kaynak_sayfa"]), ("açık", a["kaynak_sayfa"])):
        print("  " + _satir(ad, m))
    print("Çapayı içeren maddenin sırası (cümle-seviyesi):")
    for ad, m in (("kapalı", k["capa_madde_sirasi"]),
                  ("açık", a["capa_madde_sirasi"])):
        print("  " + _satir(ad, m))
    print("İlk maddede çapa:")
    for ad, m in (("kapalı", k["ilk_madde_capa"]), ("açık", a["ilk_madde_capa"])):
        print(f"  {ad:8s} n={m.get('count', 0):<3d} oran={m['oran']:.1%}")

    dks = a["kaynak_sayfa"]["mrr"] - k["kaynak_sayfa"]["mrr"]
    dim = a["ilk_madde_capa"]["oran"] - k["ilk_madde_capa"]["oran"]
    print(f"\nTamamlama etkisi: kaynak-MRR {dks * 100:+.1f} puan, "
          f"ilk-madde {dim * 100:+.1f} puan; "
          f"AÇIK {len(a['kayiplar'])} / KAPALI {len(k['kayiplar'])} çiftte ilk-atıf-kaçırma")

    kap = {x["cift"]: x for x in k["kayiplar"]}
    aci = {x["cift"]: x for x in a["kayiplar"]}
    bozulan = sorted(set(aci) - set(kap))
    duzelten = sorted(set(kap) - set(aci))
    if bozulan:
        print("Bozulan çiftler (kapalı-düzgün → açık-kaçak):")
        for c in bozulan:
            k_sira = kap[c]["sira"] if c in kap else 1
            print(f"  {c:18s} {k_sira} → {aci[c]['sira']}")
    if duzelten:
        print("Düzelten çiftler (kapalı-kaçak → açık-düzgün):")
        for c in duzelten:
            a_sira = aci[c]["sira"] if c in aci else 1
            print(f"  {c:18s} {kap[c]['sira']} → {a_sira}")

    if "--json" in args:
        jyol = Path(args[args.index("--json") + 1])
        jyol.write_text(json.dumps(rapor, ensure_ascii=False, indent=1),
                        encoding="utf-8")
        print(f"\nJSON rapor: {jyol}")

    if "--gate" in args:
        gerileme_marji = 0.05
        broken = []
        if k["kaynak_sayfa"].get("count") and a["kaynak_sayfa"].get("count"):
            if a["kaynak_sayfa"]["mrr"] < k["kaynak_sayfa"]["mrr"] - gerileme_marji:
                broken.append(
                    f"kaynak-sayfa MRR gerilemesi: açık {a['kaynak_sayfa']['mrr']:.3f} < "
                    f"kapalı {k['kaynak_sayfa']['mrr']:.3f} − {gerileme_marji}")
            if a["kaynak_sayfa"]["hit2"] < k["kaynak_sayfa"]["hit2"] - gerileme_marji:
                broken.append(
                    f"hit@2 gerilemesi: açık {a['kaynak_sayfa']['hit2']:.1%} < "
                    f"kapalı {k['kaynak_sayfa']['hit2']:.1%} − {gerileme_marji}")
        if a["ilk_madde_capa"]["oran"] < k["ilk_madde_capa"]["oran"] - gerileme_marji:
            broken.append(
                f"ilk-madde gerilemesi: açık {a['ilk_madde_capa']['oran']:.1%} < "
                f"kapalı {k['ilk_madde_capa']['oran']:.1%} − {gerileme_marji}")
        if broken:
            print("GATE FAIL:")
            for b in broken:
                print(f"  {b}")
            raise SystemExit(1)
        print("GATE OK — skor-0 tamamlama açık hali taban korumasında.")


if __name__ == "__main__":
    main()
