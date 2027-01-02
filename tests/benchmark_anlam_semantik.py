"""Aday-178: cümle-seviyesi semantic sinyalin ilk-madde katkısı — gerçek altın set.

Run with: ``python tests/benchmark_anlam_semantik.py`` (kapı: ``--gate``,
ağırlık-taraması: ``--tarama``)

aday-177 teşhisi (dogrulama/ilk-madde-aday177-20261216.md) kalan sıralama-
kaçıntılarının sözcüksel-boşluk sınıfı olduğunu gösterdi: çapanın
ayırt-edici içeriği soruda geçmiyor; kök-örtüşmesi onu öne alamıyor.
aday-178 bu sınıfa **soru ↔ aday-cümle kosinüsü** sinyali ekler (yerel
MiniLM, embedding havuzundan paylaşılır) ve yalnız SIRAYI değiştirir.

İki koşum — tek fark semantic sinyal:

  KAPALI  — bugünkü yol (PDFCHAT_ANLAM_SEMANTIK=0)
  AÇIK    — sinyal açık (PDFCHAT_ANLAM_SEMANTIK=1)

Puanlayıcı her iki koşumda doğal durumundadır (uygulamanın bugünkü yolu);
aday kümesi sinyalden önce kurulduğu için kıyas tarafsızdır.

Vektörler ``tests/.anlam_vektor_cache/`` altında metin-SHA'sıyla saklanır;
parça-metni değişirse anahtar değişir (bayat vektör kullanılamaz).
``--taze`` önbelleği yok sayar. Ağırlık ``ya._SEMANTIK_AGIRLIK``;
``--tarama`` birkaç W değerini aynı vektörlerle hızla ölçer.

Ortam-notu: referans ortam ``.venv`` — CI ile aynı; USB derlem takılı olmalı.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import zipfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402

import benchmark_gercek_derlem as bg  # noqa: E402
import benchmark_puanlayici as bp  # noqa: E402  (metrik yardımcıları)
import benchmark_synthetic_qa as bq  # noqa: E402

app = bq.app
import pdfchat_yerel_anlam as ya  # noqa: E402

VEKTOR_OZBELLEK = Path(__file__).resolve().parent / ".anlam_vektor_cache"


# ── disk vektör-önbelleği: ya._vektorle dikişini sarar ──────────────

def _metin_anahtari(metin: str) -> str:
    from pdfchat_models import MODEL_NAME
    ham = MODEL_NAME + "\x00" + metin
    return hashlib.sha256(ham.encode("utf-8")).hexdigest()


def _kutu_yukle() -> tuple[dict[str, np.ndarray], str]:
    dosya = VEKTOR_OZBELLEK / "vektorler.npz"
    if not dosya.is_file():
        return {}, ""
    try:
        with np.load(dosya) as kayit:
            if str(kayit["model"]) != _model_adi():
                return {}, ""  # model değişti: bayat önbellek yok sayılır
            anahtarlar = [str(a) for a in kayit["anahtarlar"]]
            matris = kayit["matris"]
            return {a: matris[i] for i, a in enumerate(anahtarlar)}, str(kayit["model"])
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as e:
        print(f"UYARI: anlam vektör önbelleği okunamadı ({e}); yeniden gömülüyor")
        return {}, ""


def _model_adi() -> str:
    from pdfchat_models import MODEL_NAME
    return MODEL_NAME


def _kutu_kaydet(kutu: dict[str, np.ndarray]) -> None:
    VEKTOR_OZBELLEK.mkdir(parents=True, exist_ok=True)
    dosya = VEKTOR_OZBELLEK / "vektorler.npz"
    anahtarlar = sorted(kutu)
    matris = np.stack([np.asarray(kutu[a], dtype=np.float32) for a in anahtarlar])
    # atomik yazım: eşzamanlı koşumlar aynı npz'yi bozmasın (tmp + replace)
    import os
    tmp = dosya.with_name(f"vektorler.{os.getpid()}.tmp.npz")
    try:
        with open(tmp, "wb") as akis:  # np.savez dosya-uzantısı ekleyebilir
            np.savez_compressed(akis, anahtarlar=np.array(anahtarlar),
                                matris=matris, model=np.array(_model_adi()))
        os.replace(tmp, dosya)
    finally:
        if tmp.exists():
            tmp.unlink()


def _onbellekli_vektorle(motor, metinler: list[str]) -> list:
    kutu, _model = _kutu_yukle()
    eksik: list[str] = []
    for metin in metinler:
        if _metin_anahtari(metin) not in kutu:
            eksik.append(metin)
    if eksik:
        yeni = list(motor.embed(eksik))
        for metin, v in zip(eksik, yeni, strict=True):
            kutu[_metin_anahtari(metin)] = np.asarray(v, dtype=np.float32)
        _kutu_kaydet(kutu)
    return [kutu[_metin_anahtari(m)] for m in metinler]


# ── koşum ────────────────────────────────────────────────────────────

def _tek_kosum(ciftler: list[dict], metinler: dict[str, str],
               sayfa_sayilari: dict[str, int], indeksler: dict,
               lemmatizer) -> dict:
    """Bir koşum: bugünkü hizala_cevap yolu (env o anki değerine göre)."""
    siralar: list[int | None] = []
    ilk_madde: list[int | None] = []
    capa_sira: list[int | None] = []
    capa_disi = 0
    kayiplar: list[dict] = []
    kitap_grubu: dict[str, dict] = {}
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
        if msira is None:
            capa_disi += 1
        grup = kitap_grubu.setdefault(anahtar, {"sayfa": [], "ilk": [], "capa": []})
        grup["sayfa"].append(sira)
        grup["ilk"].append(ilk if maddeler else None)
        grup["capa"].append(msira)
        if sira is not None and sira > 1 or (sira is None and ilk == 0 and maddeler):
            kayiplar.append({"cift": f"{anahtar} s.{kanit}",
                             "soru": c["soru"], "sira": sira,
                             "ilk": ilk, "capa_sira": msira})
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
        "capa_disi_madde": capa_disi,
        "kitaplar": {k: {"sayfa": bp._metrikler(g["sayfa"]),
                         "ilk_oran": (sum(x or 0 for x in g["ilk"]) /
                                      max(1, len([x for x in g["ilk"] if x is not None])))
                         if any(x is not None for x in g["ilk"]) else 0.0,
                         "capa": bp._metrikler(g["capa"])}
                     for k, g in sorted(kitap_grubu.items())},
        "kayiplar": kayiplar,
    }


def _kapsam_ozeti(metinler: dict[str, str], ciftler: list[dict]) -> str:
    ozet = hashlib.sha256()
    for anahtar in sorted(metinler):
        ozet.update(anahtar.encode("utf-8"))
        ozet.update(b"\0")
        ozet.update(metinler[anahtar].encode("utf-8"))
        ozet.update(b"\0")
    for cift in ciftler:
        ozet.update(json.dumps(cift, ensure_ascii=False, sort_keys=True).encode("utf-8"))
        ozet.update(b"\0")
    return ozet.hexdigest()


def _kapsama_yolu() -> Path:
    return VEKTOR_OZBELLEK / "kapsama.json"


def _kapsama_yaz(cift_sayisi: int, kapsam: str) -> None:
    """Koşum-bitişi kapsama marker'ı: bu yapılandırmanın gömme ihtiyacı
    önbellektedir (model + M-kesiti + çift-kapsamı). W değişimi gömme
    kümesini değiştirmez (sinyal, gömme-listesinden SONRA harmanlanır)."""
    VEKTOR_OZBELLEK.mkdir(parents=True, exist_ok=True)
    gecici = _kapsama_yolu().with_name(
        f".{_kapsama_yolu().name}.{os.getpid()}.tmp"
    )
    try:
        gecici.write_text(json.dumps({
            "model": _model_adi(),
            "M": ya._SEMANTIK_EN_COK,
            "cift": cift_sayisi,
            "kapsam": kapsam,
        }, ensure_ascii=False), encoding="utf-8")
        os.replace(gecici, _kapsama_yolu())
    finally:
        if gecici.exists():
            gecici.unlink()


def _kapsama_gecerli(cift_sayisi: int, kapsam: str) -> bool:
    try:
        kayit = json.loads(_kapsama_yolu().read_text(encoding="utf-8"))
        return (kayit.get("model") == _model_adi()
                and kayit.get("M") == ya._SEMANTIK_EN_COK
                and int(kayit.get("cift", 0)) >= cift_sayisi
                and kayit.get("kapsam") == kapsam)
    except (OSError, ValueError, TypeError):
        return False


def run_benchmark(kitap_suzgeci: set[str] | None = None,
                  taze: bool = False,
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

    kapsam = _kapsam_ozeti(metinler, olculen)
    if onbellek_ister and not _kapsama_gecerli(len(olculen), kapsam):
        return {"atlandi_onbellek": ["kapsama-marker-yok"], "cift_sayisi": len(olculen)}

    if taze:
        for eski in VEKTOR_OZBELLEK.glob("*.npz"):
            eski.unlink(missing_ok=True)

    # Vektör önbelleği: gerçek motorun dikişini sarmalı sarmalayı tak.
    gercek_vektorle = ya._vektorle
    ya._vektorle = _onbellekli_vektorle
    try:
        basla = time.time()
        os.environ["PDFCHAT_ANLAM_SEMANTIK"] = "0"
        kapali = _tek_kosum(olculen, metinler, sayfa_sayilari, indeksler, lemmatizer)
        sure_kapali = time.time() - basla

        basla = time.time()
        os.environ["PDFCHAT_ANLAM_SEMANTIK"] = "1"
        acik = _tek_kosum(olculen, metinler, sayfa_sayilari, indeksler, lemmatizer)
        sure_acik = time.time() - basla
        if kitap_suzgeci is None:
            _kapsama_yaz(len(olculen), kapsam)

        tarama: list[dict] = []
        if "--tarama" in sys.argv[1:]:
            eski_w = ya._SEMANTIK_AGIRLIK
            try:
                for w in (4.0, 6.0, 8.0, 10.0):
                    ya._SEMANTIK_AGIRLIK = w
                    r = _tek_kosum(olculen, metinler, sayfa_sayilari,
                                   indeksler, lemmatizer)
                    tarama.append({
                        "W": w,
                        "kaynak_mrr": r["kaynak_sayfa"]["mrr"],
                        "hit1": r["kaynak_sayfa"]["hit1"],
                        "ilk_madde": r["ilk_madde_capa"]["oran"],
                    })
            finally:
                ya._SEMANTIK_AGIRLIK = eski_w
    finally:
        ya._vektorle = gercek_vektorle
        os.environ["PDFCHAT_ANLAM_SEMANTIK"] = "0"

    return {
        "cift_sayisi": len(olculen),
        "atlanan": atlanan,
        "sure": {"kapali": round(sure_kapali, 1), "acik": round(sure_acik, 1)},
        "kapali": kapali,
        "acik": acik,
        "tarama": tarama,
    }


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
                          taze="--taze" in args,
                          onbellek_ister="--gate-onbellek-ister" in args)
    if rapor.get("atlandi"):
        print("ATLANDI:", rapor.get("atlanan") or "ölçülecek kitap yok")
        return
    if rapor.get("atlandi_onbellek"):
        print("ATLANDI (gate-onbellek-ister): vektör önbelleği soğuk — "
              + ", ".join(rapor["atlandi_onbellek"]))
        return

    k, a = rapor["kapali"], rapor["acik"]
    print(f"\nAday-178 semantic-sinyal ölçümü ({rapor['cift_sayisi']} çift, "
          f"gerçek altın set; W={ya._SEMANTIK_AGIRLIK}; "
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
    print(f"\nSinyal etkisi: kaynak-MRR {(dks) * 100:+.1f} puan, "
          f"ilk-madde {(dim) * 100:+.1f} puan; "
          f"{len(a['kayiplar'])} çiftte hâlâ ilk-atıf-kaçırma")

    if rapor.get("tarama"):
        print("\nAğırlık taraması (W·kosinüs, M=12 kesiti):")
        for t in rapor["tarama"]:
            print(f"  W={t['W']:>4.1f}  kaynak-MRR={t['kaynak_mrr']:.3f} "
                  f"hit@1={t['hit1']:>6.1%}  ilk-madde={t['ilk_madde']:.1%}")

    if "--json" in args:
        jyol = Path(args[args.index("--json") + 1])
        jyol.write_text(json.dumps(rapor, ensure_ascii=False, indent=1),
                        encoding="utf-8")
        print(f"\nJSON rapor: {jyol}")

    if "--gate" in args:
        # Kapı: sinyal AÇIK hâlde kullanıcı-görü çıktı, KAPALI hâlin belirgin
        # altına düşmemeli (köreltme koruması; puanlayıcı kapısıyla aynı marj).
        gerileme_marji = 0.05
        broken = []
        if k["kaynak_sayfa"].get("count") and a["kaynak_sayfa"].get("count"):
            if a["kaynak_sayfa"]["mrr"] < k["kaynak_sayfa"]["mrr"] - gerileme_marji:
                broken.append(
                    f"kaynak-sayfa MRR gerilemesi: açık {a['kaynak_sayfa']['mrr']:.3f} < "
                    f"kapalı {k['kaynak_sayfa']['mrr']:.3f} − {gerileme_marji}")
        if a["ilk_madde_capa"]["oran"] < k["ilk_madde_capa"]["oran"] - gerileme_marji:
            broken.append(
                f"ilk-madde gerilemesi: açık {a['ilk_madde_capa']['oran']:.1%} < "
                f"kapalı {k['ilk_madde_capa']['oran']:.1%} − {gerileme_marji}")
        if broken:
            print("GATE FAIL:")
            for b in broken:
                print(f"  {b}")
            raise SystemExit(1)
        print("GATE OK — semantic-sinyal açık hali taban korumasında.")


if __name__ == "__main__":
    main()
