#!/usr/bin/env python3
"""176 çiftlik gerçek altın sette ilk-madde kaçırmalarını sınıflandır.

Üretim yolunu (``ya.hizala_cevap`` + aktif puanlayıcı + anlam-semantik
önbellek) birebir çağırır; ilk maddede tam çapa olmayan çiftleri:
  - ``sirada_sonraki_madde``: tam çapa 2.+ maddede (saf sıralama),
  - ``capa_disi/<alt sınıf>``: tam çapa hiçbir maddede yok,
    * ``secim_sira``: tam çapa BM25 top-40 parça havuzunda var ama seçilmedi,
    * ``kismi_capa_govdede``: çapanın başı+sonu seçilen gövdede, tamı yok
      (cümle/parça sınırında bölünme),
    * ``sayfa_siniri``: çapa iki sayfa penceresinde var, tek sayfada yok,
    * ``top40_disi``: top-40 parçada bile yok (yapısal sözcüksel boşluk),
olarak ayırır. Ayrıca kaynak-sayfa sırasını ve kitap bazlı dağılımı raporlar.

Kullanım:
    python3 scripts/ilkmadde_kacirma_siniflandir.py [--json dogrulama/kacirma.json]
Secrete dokunmaz; yalnız yerel PDF/altın set okur.
"""
from __future__ import annotations

import json
import sys
import tomllib
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import benchmark_gercek_derlem as bg  # noqa: E402
import benchmark_puanlayici as bp  # noqa: E402
import benchmark_synthetic_qa as bq  # noqa: E402
import pdfchat_yerel_anlam as ya  # noqa: E402


def _duz(metin: str) -> str:
    return " ".join(metin.split())


def _parca(capa: str, n: int = 40) -> tuple[str, str]:
    duz = _duz(capa)
    return duz[:n], duz[-n:]


def _siniflandir(c: dict, sayfalar: list[str], govde: str,
                 satirlar: list, adaylar_sirali: list, anlam) -> tuple[str, str]:
    """(ana sınıf, alt sınıf) döndürür; alt sınıf mekanizmayı ayırt eder."""
    capa = _duz(c["capa"])
    bas, son = _parca(capa)
    govde_duz = _duz(govde)
    parcalar = [(int(s[1]), _duz(ya._parca_govdesi(str(s[3])))) for s in satirlar]
    sayfa_duz = _duz(sayfalar[c["sayfa"] - 1]) if 1 <= c["sayfa"] <= len(sayfalar) else ""
    pencere_duz = _duz(" ".join(sayfalar[max(0, c["sayfa"] - 2):c["sayfa"]]))

    # 1) Tam çapayı taşıyan sıralı aday var mı? (skor > 0 ise seçim/sıra/bütçe)
    eslesen = [(i, skor) for i, (skor, cumle, _s) in enumerate(adaylar_sirali)
               if capa in _duz(cumle)]
    if eslesen:
        i, skor = eslesen[0]
        if skor <= 0:
            return "capa_disi", "skor0"
        return "capa_disi", f"adayda_var_sira{i+1}"
    # 2) Çapa tek bir top-40 parçasının içinde mi? (cümle/pencere oluşmamış)
    if any(capa in p for _sf, p in parcalar):
        return "capa_disi", "tek_parcada_aday_yok"
    # 3) Aynı sayfada ardışık iki top-40 parçasının birleşiminde mi?
    for i, (sf1, p1) in enumerate(parcalar):
        for sf2, p2 in parcalar[i + 1:]:
            if sf1 == sf2 and capa in (p1 + " " + p2):
                return "capa_disi", "komsu_parca_siniri"
    # 4) Seçilen gövdede baş+son var ama tam çapa yok → cümle-ötesi bölme
    if bas and son and bas in govde_duz and son in govde_duz:
        return "capa_disi", "kismi_capa_govdede"
    if capa in govde_duz:
        return "capa_disi", "govdede_baska_bicim"
    # 5) Sayfa sınırı (kanıt sayfası + önceki sayfa)
    if capa not in sayfa_duz and capa in pencere_duz:
        return "capa_disi", "sayfa_siniri"
    # 6) Yapısal sözcüksel boşluk: top-40'da hiç yok
    return "capa_disi", "top40_disi"


def main() -> None:
    args = sys.argv[1:]
    gercek_vektorle = ya._vektorle
    try:
        from benchmark_anlam_semantik import _onbellekli_vektorle
        ya._vektorle = _onbellekli_vektorle
    except Exception:
        pass
    _kayit: dict = {"adaylar_sirali": []}
    _oz_sirala = ya._ayirt_edici_sirala

    def _sirala_kayit(adaylar, anlam, benzerlikler=None):
        sirali = _oz_sirala(adaylar, anlam, benzerlikler)
        _kayit["adaylar_sirali"] = sirali
        return sirali

    ya._ayirt_edici_sirala = _sirala_kayit
    try:
        tom = tomllib.loads(bg.CIFT_DOSYASI.read_text(encoding="utf-8"))
        ciftler = tom["cift"]
        yollar = bg._kitap_yollari(tom.get("kaynak", {}))
        metinler: dict[str, str] = {}
        for anahtar in sorted({c["kitap"] for c in ciftler}):
            yol = yollar.get(anahtar)
            if yol and yol.is_file():
                metinler[anahtar] = bq.app.read_pdf_cached(str(yol))[0]
        olculen = [c for c in ciftler if c["kitap"] in metinler]
        indeksler = {k: bg._indeks_kur(m) for k, m in metinler.items()}
        sayfa_sayilari = {k: bq.app.read_pdf_cached(str(yollar[k]))[1] for k in metinler}
        lemmatizer = bq._DeterministicLemmatizer()

        ana_sayac: Counter[str] = Counter()
        alt_sayac: Counter[str] = Counter()
        kitap_sayac: dict[str, Counter[str]] = defaultdict(Counter)
        ayrintilar: list[dict] = []
        capa_siralar: list[int] = []
        kaynak_siralar: list[int | None] = []
        for c in olculen:
            anahtar = c["kitap"]
            anlam = ya.anla(c["soru"], lemmatizer=lemmatizer)
            sonuc = ya.hizala_cevap(anlam, metinler[anahtar],
                                    sayfa_sayilari[anahtar],
                                    bm25_index=indeksler[anahtar],
                                    lemmatizer=lemmatizer)
            govde, kaynak = sonuc or ("", [])
            maddeler = govde.split("\n\n") if govde else []
            ilk = bool(maddeler) and _duz(c["capa"]) in _duz(
                maddeler[0].split(") ", 1)[1] if ") " in maddeler[0] else maddeler[0])
            msira = bp._madde_sirasi(govde, c["capa"])
            sira_sayfa = kaynak.index(c["sayfa"]) + 1 if c["sayfa"] in kaynak else None
            kaynak_siralar.append(sira_sayfa)
            if ilk:
                ana_sayac["ilk_madde_var"] += 1
                continue
            if msira is not None:
                ana, alt = "sirada_sonraki_madde", f"madde_{msira}"
                capa_siralar.append(msira)
            else:
                satirlar = indeksler[anahtar].get_top_chunks(anlam.sorgu, 40)
                ana, alt = _siniflandir(c, metinler[anahtar].split("\f"),
                                        govde, satirlar,
                                        _kayit["adaylar_sirali"], anlam)
            ana_sayac[ana] += 1
            alt_sayac[alt] += 1
            kitap_sayac[anahtar][ana] += 1
            ayrintilar.append({
                "kitap": anahtar, "sayfa": c["sayfa"], "soru": c["soru"],
                "sinif": ana, "alt": alt, "capa_madde_sirasi": msira,
                "kaynak_sayfa_sirasi": sira_sayfa,
                "capa": c["capa"][:100],
            })
    finally:
        ya._vektorle = gercek_vektorle
        ya._ayirt_edici_sirala = _oz_sirala

    n = len(olculen)
    print(f"İlk-madde kaçırma sınıflandırması ({n} çift, üretim yolu)")
    for ana, sayi in ana_sayac.most_common():
        print(f"  {ana:26s} {sayi:3d}  (%{100*sayi/n:.1f})")
    print("Alt sınıflar:")
    for alt, sayi in alt_sayac.most_common():
        print(f"  {alt:26s} {sayi:3d}")
    if capa_siralar:
        ort = sum(capa_siralar) / len(capa_siralar)
        print(f"Çapa madde sırası (sonraki-maddede): ort={ort:.2f}, "
              f"madde2={sum(1 for r in capa_siralar if r == 2)}, "
              f"madde3+={sum(1 for r in capa_siralar if r >= 3)}")
    hit1_kaynak = sum(1 for r in kaynak_siralar if r == 1)
    print(f"Kaynak sayfa hit@1={hit1_kaynak}/{n} (%{100*hit1_kaynak/n:.1f}), "
          f"MRR={sum(1/r for r in kaynak_siralar if r)/n:.3f}")
    print("Kitap bazlı kaçırma:")
    for kitap, sayac in sorted(kitap_sayac.items()):
        print(f"  {kitap:10s} " + ", ".join(f"{k}={v}" for k, v in sorted(sayac.items())))

    if "--json" in args:
        yol = Path(args[args.index("--json") + 1])
        yol.write_text(json.dumps({
            "cift_sayisi": n, "ana_sayac": dict(ana_sayac),
            "alt_sayac": dict(alt_sayac),
            "kitap_sayac": {k: dict(v) for k, v in sorted(kitap_sayac.items())},
            "ayrintilar": ayrintilar,
        }, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"JSON: {yol}")


if __name__ == "__main__":
    main()
