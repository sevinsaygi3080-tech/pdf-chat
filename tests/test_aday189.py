"""aday-189: getirme-kalite kapısının CI-bağlantısı — sızıntı-temizleme + mutlak taban pinleri.

2026-12-17 kanıtı (dogrulama/aday186 EK-6): shell'den sızan
PDFCHAT_HAVUZ_RERANK=1 benchmark'ın HER İKİ bacağına da sızdı; koşum
"rerank-açık vs rerank-açık" ölçtü. Onarım: benchmark koşum başında
bacak-değişkeni olmayan havuz-kapılarını siler. Kapı ayrıca kapalı bacak
(üretim-varsayılan yol: semantic AÇIK + vektör-kanalı KAPALI) için mutlak
taban içerir — ortak-yol gerilemesi bacaklar-arası kıyasla görünmez.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import benchmark_havuz_vektor as bh  # noqa: E402


def test_sizinti_temizleme(monkeypatch):
    for adi in bh._SIZINTI_KAPILARI:
        monkeypatch.setenv(adi, "1")
    temizlenen = bh._sizinti_temizle()
    assert set(temizlenen) == set(bh._SIZINTI_KAPILARI)
    for adi in bh._SIZINTI_KAPILARI:
        assert adi not in os.environ
    # idempotent: ikinci çağrı temiz döner
    assert bh._sizinti_temizle() == []


def test_sizinti_kapilari_pinli():
    assert set(bh._SIZINTI_KAPILARI) == {
        "PDFCHAT_HAVUZ_RERANK",
    }


def test_taban_sabitleri_pinli():
    assert bh._TABAN_MRR == 0.80
    assert bh._TABAN_HIT2 == 0.83
    assert bh._TABAN_ILK_MADDE == 0.44


def test_gate_dogrulanmis_taban_ihlal_yok():
    # Doğrulanmış taban (aday-181/188 temiz koşum): kapalı 0,831/0,860/47,3;
    # açık bacak kanal-gerilemesi marji içinde (0,812) → ihlal yok.
    k = {"kaynak_sayfa": {"mrr": 0.831, "hit2": 0.860, "count": 93},
         "ilk_madde_capa": {"oran": 0.473}}
    a = {"kaynak_sayfa": {"mrr": 0.812, "hit2": 0.849, "count": 93},
         "ilk_madde_capa": {"oran": 0.473}}
    assert bh._gate_kirilanlar(k, a) == []


def test_gate_ortak_yol_dususu_mutlak_taban_yakalar():
    # Ortak-yol gerilemesi: her iki bacak birlikte düşer — bacaklar-arası
    # kıyas (aday-179 kapısı) bunu göremez; mutlak taban yakalamalı.
    k = {"kaynak_sayfa": {"mrr": 0.70, "hit2": 0.80, "count": 93},
         "ilk_madde_capa": {"oran": 0.40}}
    a = {"kaynak_sayfa": {"mrr": 0.70, "hit2": 0.80, "count": 93},
         "ilk_madde_capa": {"oran": 0.40}}
    broken = bh._gate_kirilanlar(k, a)
    assert any("mutlak taban" in b and "MRR" in b for b in broken)
    assert any("hit@2" in b for b in broken)
    assert any("ilk-madde" in b for b in broken)


def test_gate_tek_bacakli_gerileme_goreli_yakalar():
    # Yalnız açık bacak düşer, kapalı tabanın üstünde: göreli ihlal.
    k = {"kaynak_sayfa": {"mrr": 0.85, "hit2": 0.88, "count": 93},
         "ilk_madde_capa": {"oran": 0.473}}
    a = {"kaynak_sayfa": {"mrr": 0.78, "hit2": 0.88, "count": 93},
         "ilk_madde_capa": {"oran": 0.473}}
    broken = bh._gate_kirilanlar(k, a)
    assert any("gerilemesi" in b for b in broken)
    # kapalı tabanın üstünde → mutlak ihlal yok
    assert not any("mutlak taban" in b for b in broken)


def test_basarili_kosum_kapsama_markerini_yazar(monkeypatch, tmp_path):
    toml_yolu = tmp_path / "altin.toml"
    toml_yolu.write_text(
        '[[cift]]\nkitap = "k"\nsoru = "s"\n', encoding="utf-8"
    )
    pdf_yolu = tmp_path / "k.pdf"
    pdf_yolu.write_text("x", encoding="utf-8")
    monkeypatch.setattr(bh.bg, "CIFT_DOSYASI", toml_yolu)
    monkeypatch.setattr(bh.bg, "_kitap_yollari", lambda _k: {"k": pdf_yolu})
    monkeypatch.setattr(bh.bq.app, "read_pdf_cached", lambda _p: ("metin", 1))
    monkeypatch.setattr(bh.bq, "_DeterministicLemmatizer", lambda: object())
    monkeypatch.setattr(bh.bg, "_indeks_kur", lambda _m: object())
    monkeypatch.setattr(bh, "_tek_kosum", lambda *a, **k: {})
    monkeypatch.setattr(bh, "VEKTOR_OZBELLEK", tmp_path / "vektor")

    class _Kasa:
        def kaydet(self):
            pass

        def bosalt(self):
            pass

    monkeypatch.setattr(bh, "_BellekKasa", _Kasa)
    rapor = bh.run_benchmark()
    kapsam = bh._kapsam_ozeti({"k": "metin"}, [{"kitap": "k", "soru": "s"}])
    assert not rapor.get("atlandi_onbellek")
    assert bh._kapsama_yolu().is_file()
    assert bh._kapsama_gecerli(1, kapsam)
    assert not bh._kapsama_gecerli(1, "baska-kapsam")
