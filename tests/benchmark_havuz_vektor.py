"""Aday-179: havuza vektör-kanalının ilk-madde katkısı — gerçek altın set.

Run with: ``python tests/benchmark_havuz_vektor.py`` (kapı: ``--gate``,
süpürme: ``--sweep``)

4e teşhisi (dogrulama/4e-teshis-birlestirme-derinlik-20261216.md): kalan
ilk-madde kaçıntılarının kök-nedeni sözcüksel boşluk — sorgu ile çapa-
paragrafı 0-3 ortak lemme paylaştığından BM25 o parçayı hangi derinlikte
olursa olsun sıralayamıyor (14 top-40-dışı çapa-parçasının 11'i top-100'de
bile yok). Kanal: soru ↔ parça kosinüsü (yerel MiniLM, BM25'in görmediği
parçaları aday havuzuna sokar); sırayı aday-178 cümle-sinyali taşır.

İki koşum — tek fark kanal (semantic sinyal her ikisinde de AÇIK):

  KAPALI  — bugünkü yol (PDFCHAT_HAVUZ_VEKTOR=0)
  AÇIK    — kanal açık (PDFCHAT_HAVUZ_VEKTOR=1)

Vektörler ``tests/.anlam_vektor_cache/vektorler.npz`` altında metin-SHA'sı
ile saklanır (aday-178 benchmarkıyla AYNI kasa — koşumlar arası paylaşım).
Bu dosya ayrıca süreç-içi bellek katmanı tutar: yavaş makinelerde kasa-yeniden
yükleme maliyeti koşum başına bir kez ödenir. ``--taze`` kasayı yok sayar.

Kanal sabitleri (``ya._VEKTOR_PARCA_ADEDI`` vb.) ``--sweep`` ile taranır;
``--gate`` gerileme koruması sağlar (AÇIK hâl KAPALI'nın belirgin altına
düşemez; aday-189'dan beri KAPALI bacak mutlak tabanda da tutulur — ortak-yol
gerilemeleri bacaklar-arası kıyasla görünmez). Koşum başında bacak-değişkeni
olmayan havuz-kapıları (PDFCHAT_HAVUZ_RERANK vb.) ortamdan silinir — sızan
env'in her iki bacağı birlikte kaydırması 2026-12-17'de yaşandı (aday-188).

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

# aday-178 kasası: aynı dosya-biçimi, aynı dizin (koşumlar arası paylaşım)
from benchmark_anlam_semantik import (  # noqa: E402
    VEKTOR_OZBELLEK,
    _kapsam_ozeti,
    _kutu_kaydet,
    _kutu_yukle,
    _metin_anahtari,
    _model_adi,
)


class _BellekKasa:
    """Süreç-içi vektör kasası: npz'yi bir kez yükler, yazımarişında biriktirir."""

    def __init__(self) -> None:
        self.kutu, self._model = _kutu_yukle()
        self.kirli = False

    def al(self, metin: str):
        return self.kutu.get(_metin_anahtari(metin))

    def koy(self, metin: str, vektor) -> None:
        self.kutu[_metin_anahtari(metin)] = vektor
        self.kirli = True

    def bosalt(self) -> None:
        self.kutu, self._model = {}, _model_adi()

    def kaydet(self) -> None:
        if self.kirli:
            _kutu_kaydet(self.kutu)
            self.kirli = False


_KASA: _BellekKasa | None = None


def _onbellekli_vektorle(motor, metinler: list[str]) -> list:
    """ya._vektorle dikişi: bellek-kasası + (eksikse) gerçek gömme."""
    global _KASA
    if _KASA is None or _KASA._model != _model_adi():
        _KASA = _BellekKasa()
    eksik = [m for m in metinler if _KASA.al(m) is None]
    if eksik:
        yeni = list(motor.embed(eksik))
        for metin, v in zip(eksik, yeni, strict=True):
            _KASA.koy(metin, v)
    return [_KASA.al(m) for m in metinler]


# ── koşum ────────────────────────────────────────────────────────────

def _tek_kosum(ciftler: list[dict], metinler: dict[str, str],
               sayfa_sayilari: dict[str, int], indeksler: dict,
               lemmatizer) -> dict:
    """Bir koşum: hizala_cevap yolu (kanal env'i o anki değerine göre)."""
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


def _kanal_sabitlerini_oku() -> tuple[int, float, int | None]:
    return (ya._VEKTOR_PARCA_ADEDI, ya._VEKTOR_PARCA_BENZ_TABANI,
            ya._VEKTOR_CUMLE_KESITI)


def _kanal_sabitlerini_kur(adet: int, taban: float, kesit: int) -> None:
    ya._VEKTOR_PARCA_ADEDI = adet
    ya._VEKTOR_PARCA_BENZ_TABANI = taban
    ya._VEKTOR_CUMLE_KESITI = kesit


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

    global _KASA
    _KASA = _BellekKasa()
    if taze:
        _KASA.bosalt()

    # Aday-189: shell'den sızan havuz-kapılarını koşum başında temizle.
    temizlenen = _sizinti_temizle()
    if temizlenen:
        print("UYARI: sızan env-kapıları temizlendi:", ", ".join(temizlenen),
              flush=True)

    # Vektör önbelleği: gerçek motorun dikişini bellek-kasalı sarmalayı tak.
    gercek_vektorle = ya._vektorle
    os.environ["PDFCHAT_ANLAM_SEMANTIK"] = "1"
    try:
        ya._vektorle = _onbellekli_vektorle

        os.environ["PDFCHAT_HAVUZ_VEKTOR"] = "0"
        basla = time.time()
        kapali = _tek_kosum(olculen, metinler, sayfa_sayilari, indeksler, lemmatizer)
        sure_kapali = time.time() - basla

        os.environ["PDFCHAT_HAVUZ_VEKTOR"] = "1"
        basla = time.time()
        acik = _tek_kosum(olculen, metinler, sayfa_sayilari, indeksler, lemmatizer)
        sure_acik = time.time() - basla

        # Kasayı diske yaz (aday-178 benchmarkıyla paylaşımlı kasa)
        _KASA.kaydet()
        if kitap_suzgeci is None:
            _kapsama_yaz(len(olculen), kapsam)

        supurme: list[dict] = []
        if "--sweep" in sys.argv[1:]:
            eski = _kanal_sabitlerini_oku()
            try:
                for adet, taban in ((5, 0.30), (10, 0.30), (20, 0.30),
                                    (10, 0.20), (10, 0.40), (20, 0.20)):
                    _kanal_sabitlerini_kur(adet, taban, ya._VEKTOR_CUMLE_KESITI)
                    r = _tek_kosum(olculen, metinler, sayfa_sayilari,
                                   indeksler, lemmatizer)
                    supurme.append({
                        "adet": adet, "taban": taban,
                        "kaynak_mrr": r["kaynak_sayfa"]["mrr"],
                        "hit1": r["kaynak_sayfa"]["hit1"],
                        "hit2": r["kaynak_sayfa"]["hit2"],
                        "ilk_madde": r["ilk_madde_capa"]["oran"],
                        "capa_mrr": r["capa_madde_sirasi"]["mrr"],
                    })
                    print(f"süpürme adet={adet} taban={taban}: "
                          f"MRR={r['kaynak_sayfa']['mrr']:.3f} "
                          f"hit@1={r['kaynak_sayfa']['hit1']:.1%} "
                          f"ilk-madde={r['ilk_madde_capa']['oran']:.1%}",
                          flush=True)
            finally:
                _kanal_sabitlerini_kur(*eski)
    finally:
        ya._vektorle = gercek_vektorle
        os.environ["PDFCHAT_HAVUZ_VEKTOR"] = "0"

    return {
        "cift_sayisi": len(olculen),
        "atlanan": atlanan,
        "env_temizlendi": temizlenen,
        "sure": {"kapali": round(sure_kapali, 1), "acik": round(sure_acik, 1)},
        "kapali": kapali,
        "acik": acik,
        "sweep": supurme,
    }


def _kapsama_yolu() -> Path:
    return VEKTOR_OZBELLEK / "kapsama-havuz-vektor.json"


# Aday-189: bu benchmark'ın tek bacak-değişkeni PDFCHAT_HAVUZ_VEKTOR'dur.
# Diğer havuz-kapıları shell'den sızmamalı — 2026-12-17 kanıtı: sızan
# PDFCHAT_HAVUZ_RERANK=1 her iki bacağı rerank'la koşturdu ve koşum
# "rerank-açık vs rerank-açık" ölçtü (dogrulama/aday186 EK-6).
_SIZINTI_KAPILARI = (
    "PDFCHAT_HAVUZ_RERANK",
)


def _sizinti_temizle() -> list[str]:
    """Bacak-değişkeni olmayan havuz-kapılarını ortamdan siler; sızanları döndürür."""
    temizlenen = [adi for adi in _SIZINTI_KAPILARI
                  if os.environ.pop(adi, None) is not None]
    return temizlenen


def _kapsama_yaz(cift_sayisi: int, kapsam: str) -> None:
    VEKTOR_OZBELLEK.mkdir(parents=True, exist_ok=True)
    gecici = _kapsama_yolu().with_name(
        f".{_kapsama_yolu().name}.{os.getpid()}.tmp"
    )
    try:
        gecici.write_text(json.dumps({
            "model": _model_adi(),
            "adet": ya._VEKTOR_PARCA_ADEDI,
            "taban": ya._VEKTOR_PARCA_BENZ_TABANI,
            "kesit": ya._VEKTOR_CUMLE_KESITI,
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
                and kayit.get("adet") == ya._VEKTOR_PARCA_ADEDI
                and float(kayit.get("taban", -1)) == ya._VEKTOR_PARCA_BENZ_TABANI
                and kayit.get("kesit") == ya._VEKTOR_CUMLE_KESITI
                and int(kayit.get("cift", 0)) >= cift_sayisi
                and kayit.get("kapsam") == kapsam)
    except (OSError, ValueError, TypeError):
        return False


def _satir(ad: str, m: dict) -> str:
    if m.get("count", 0) == 0:
        return f"{ad:8s} n=0"
    return (f"{ad:8s} n={m['count']:<3d} hit@1={m['hit1']:>6.1%}  "
            f"hit@2={m['hit2']:>6.1%}  MRR={m['mrr']:.3f}")


# Aday-189: kapalı bacak üretim-varsayılan yoldur (semantic AÇIK +
# vektör-kanalı KAPALI). Bacaklar-arası kıyas ortak-yol gerilemelerini
# göremez (aday-188 dersi: rerank her iki bacağı birlikte kaydırdı) —
# mutlak taban o sınıfı yakalar. Doğrulanmış taban: MRR 0,831 /
# hit@2 0,860 / ilk-madde 47,3 (aday-181; aday-188 temiz koşum birebir)
# → ~3 puan pay bırakıldı. Bilinçli bir kalite-değişimi tabanı günceller.
_TABAN_MRR = 0.80
_TABAN_HIT2 = 0.83
_TABAN_ILK_MADDE = 0.44


def _gate_kirilanlar(k: dict, a: dict) -> list[str]:
    """--gate ihlalleri: bacaklar-arası gerileme + kapalı-bacak mutlak taban."""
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
    # Mutlak taban (aday-189): ortak-yol gerilemesi bacaklar-arası kıyasa
    # görünmez; kapalı bacak (üretim-varsayılan) eşiğin altına inemez.
    if k["kaynak_sayfa"].get("count"):
        if k["kaynak_sayfa"]["mrr"] < _TABAN_MRR:
            broken.append(
                f"kapalı-bacak mutlak taban: MRR {k['kaynak_sayfa']['mrr']:.3f} "
                f"< {_TABAN_MRR:.2f}")
        if k["kaynak_sayfa"]["hit2"] < _TABAN_HIT2:
            broken.append(
                f"kapalı-bacak mutlak taban: hit@2 {k['kaynak_sayfa']['hit2']:.1%} "
                f"< {_TABAN_HIT2:.0%}")
    if k["ilk_madde_capa"]["oran"] < _TABAN_ILK_MADDE:
        broken.append(
            f"kapalı-bacak mutlak taban: ilk-madde {k['ilk_madde_capa']['oran']:.1%} "
            f"< {_TABAN_ILK_MADDE:.0%}")
    return broken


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
    print(f"\nAday-179 vektör-kanalı ölçümü ({rapor['cift_sayisi']} çift, "
          f"gerçek altın set; kanal adet={ya._VEKTOR_PARCA_ADEDI} "
          f"taban={ya._VEKTOR_PARCA_BENZ_TABANI} "
          f"kesit={ya._VEKTOR_CUMLE_KESITI}; "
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
    print(f"\nKanal etkisi: kaynak-MRR {dks * 100:+.1f} puan, "
          f"ilk-madde {dim * 100:+.1f} puan; "
          f"AÇIK {len(a['kayiplar'])} / KAPALI {len(k['kayiplar'])} çiftte ilk-atıf-kaçırma")

    if rapor.get("sweep"):
        print("\nKanal-sabitleri süpürmesi:")
        for t in rapor["sweep"]:
            print(f"  adet={t['adet']:>2} taban={t['taban']:.2f} "
                  f"kaynak-MRR={t['kaynak_mrr']:.3f} hit@1={t['hit1']:>6.1%} "
                  f"hit@2={t['hit2']:>6.1%} ilk-madde={t['ilk_madde']:.1%}")

    if "--json" in args:
        jyol = Path(args[args.index("--json") + 1])
        jyol.write_text(json.dumps(rapor, ensure_ascii=False, indent=1),
                        encoding="utf-8")
        print(f"\nJSON rapor: {jyol}")

    if "--gate" in args:
        broken = _gate_kirilanlar(k, a)
        if broken:
            print("GATE FAIL:")
            for b in broken:
                print(f"  {b}")
            raise SystemExit(1)
        print("GATE OK — açık bacak taban korumasında; kapalı bacak mutlak tabanda.")


if __name__ == "__main__":
    main()
