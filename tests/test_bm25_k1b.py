"""aday-201: k1/b ızgara ölçümü — bölme, anlamlılık ve önbellek imzası."""
import hashlib
import sys
import tomllib
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "tests"))
sys.path.insert(0, str(KOK / "src"))

import benchmark_bm25_k1b as kb  # noqa: E402


def test_k1b_degisince_pipeline_imzasi_ve_onbellek_tazelenir(bm25_paylasilan_lemma, monkeypatch):
    pytest.importorskip("bm25s")
    pytest.importorskip("rank_bm25")
    import pdf_chat_app_v44 as app
    from pdfchat_bm25_compat import pipeline_signature

    lemma = bm25_paylasilan_lemma
    metin = ("--- Sayfa 1 ---\nKitaplar farklı konularda araştırma sunar. " * 4 + "\f"
             "--- Sayfa 2 ---\nDenizde balıklar ve mercanlar bulunur. " * 4)
    monkeypatch.delenv("PDFCHAT_BM25_K1", raising=False)
    monkeypatch.delenv("PDFCHAT_BM25_B", raising=False)
    eski = app.BM25PageIndex(lemma)
    eski.build(metin)
    eski_imza = pipeline_signature(eski, lemma)
    assert eski_imza
    eski_kayit = app._serialize_index(eski, "bm25")
    assert app._deserialize_index(eski_kayit, "bm25", lemma)

    monkeypatch.setenv("PDFCHAT_BM25_K1", "1.8")
    monkeypatch.setenv("PDFCHAT_BM25_B", "0.4")
    assert pipeline_signature(eski, lemma) != eski_imza
    # Eski ayarla yazılmış kayıt yeni env altında kabul edilmez → yeniden kurulum.
    assert app._deserialize_index(eski_kayit, "bm25", lemma) is None

    yeni = app.BM25PageIndex(lemma)
    yeni.build(metin)
    assert (yeni._bm25.k1, yeni._bm25.b) == (1.8, 0.4)
    yeni_kayit = app._serialize_index(yeni, "bm25")
    assert app._deserialize_index(yeni_kayit, "bm25", lemma)

    monkeypatch.delenv("PDFCHAT_BM25_K1")
    monkeypatch.delenv("PDFCHAT_BM25_B")
    assert app._deserialize_index(yeni_kayit, "bm25", lemma) is None


def _ciftler():
    return [
        {"kitap": kitap, "sayfa": sayfa, "soru": f"soru {sayfa}"}
        for kitap in ("a", "b")
        for sayfa in range(1, 7)
    ]


def test_bolme_deterministik_ve_tabakali():
    ciftler = _ciftler()
    ayar, test = kb.egitim_test_bol(ciftler)
    assert kb.egitim_test_bol(ciftler) == (ayar, test)
    assert len(ayar) + len(test) == len(ciftler)
    assert not {id(c) for c in ayar} & {id(c) for c in test}
    for kitap in ("a", "b"):
        assert sum(c["kitap"] == kitap for c in ayar) == 3
        assert sum(c["kitap"] == kitap for c in test) == 3


ESKI_KITAP_BOLME_OZETLERI = {
    "deprem": "ce7675299c3a6ce4",
    "egilmez": "c56fee16293082b0",
    "goswami": "c0c9ab85540cd6c8",
    "kahneman": "59cc4464a3b9c693",
    "kitap1": "51fdaeee4b1a7b13",
    "kitap2": "6639d84fc790bd74",
    "orgut": "4d46330b62ac2b7f",
    "sengor": "8eb5d4ba97dc74ea",
    "sinirlar": "f9ffc79463aad9af",
}


def test_eski_kitaplarin_bolmesi_pinli():
    """Mevcut 9 kitabın ayar/test ataması sabit kalmalı.

    Yeni kitap eklemek bu özetleri değiştirmez; eski bir kitaba çift
    eklemek/çıkarmak veya bölme tohumunu değiştirmek testi kırmızı yapar.
    """
    toml = tomllib.loads(
        (KOK / "tests" / "gercek_altin_set.toml").read_text(encoding="utf-8"))
    ayar, test = kb.egitim_test_bol(toml["cift"])
    gruplar: dict[str, list[str]] = {k: [] for k in ESKI_KITAP_BOLME_OZETLERI}
    for rol, ciftler in (("ayar", ayar), ("test", test)):
        for c in ciftler:
            if c["kitap"] in gruplar:
                gruplar[c["kitap"]].append(
                    f"{rol}|{c['sayfa']}|{c['soru']}")
    ozetler = {
        k: hashlib.sha256("\n".join(sorted(v)).encode()).hexdigest()[:16]
        for k, v in gruplar.items()
    }
    assert ozetler == ESKI_KITAP_BOLME_OZETLERI


def test_ayni_siralama_farki_yok():
    sira = [1, 2, 3, None, 5, None]
    sonuc = kb.eslesmis_anlamlilik(sira, list(sira), adet=500)
    assert sonuc["mrr"]["fark"] == 0.0
    assert sonuc["pair_at_5"]["fark"] == 0.0
    assert sonuc["mrr"]["ga95"] == [0.0, 0.0]
    assert sonuc["mrr"]["p"] == 1.0


def test_belirgin_iyilesme_anlamli():
    # Altı sorgunun hepsi iyileşince iki yönlü işaret-değiştirme p'si ~1/2^6.
    kotu = [6, 6, 6, 6, 6, 6]
    iyi = [1, 1, 1, 1, 1, 1]
    sonuc = kb.eslesmis_anlamlilik(iyi, kotu, adet=1000)
    assert sonuc["mrr"]["fark"] > 0
    assert sonuc["mrr"]["ga95"][0] > 0
    assert sonuc["mrr"]["p"] < 0.05
    assert sonuc["pair_at_5"]["p"] < 0.05


def test_ters_yon_simetrik():
    kotu = [None, 6, 5, 4, None, 3]
    iyi = [1, 1, 1, 1, 1, 1]
    ileri = kb.eslesmis_anlamlilik(iyi, kotu, adet=500)
    geri = kb.eslesmis_anlamlilik(kotu, iyi, adet=500)
    assert ileri["mrr"]["fark"] == -geri["mrr"]["fark"]
    assert ileri["mrr"]["p"] == geri["mrr"]["p"]


def test_varyant_listesi_kapsamli_ve_tekil():
    pytest.importorskip("bm25s")
    import benchmark_bm25_varyant as bv

    v = bv.varyantlar()
    assert len(v) == len(set(v)) == 21
    assert bv.TABAN in v
    assert {x[0] for x in v} == {"lucene", "robertson", "atire", "bm25l", "bm25+"}
    assert {x[1] for x in v} == {"lucene", "robertson", "atire"}
    assert all(x[2] == 0.5 for x in v if x[0] in ("lucene", "robertson", "atire"))
    assert {(x[0], x[2]) for x in v if x[0] in ("bm25l", "bm25+")} == {
        ("bm25l", 0.5), ("bm25l", 1.0), ("bm25+", 0.5), ("bm25+", 1.0)}


def test_tek_sorgu_farki_anlamli_degil():
    # Yalnız tek sorgu farklıysa işaret her iki yönde de aynı büyüklükte
    # olduğundan iki yönlü permütasyon p'si 1'dir: kanıt yok.
    a = [1, 2, 2, 2, 2, 2]
    b = [2, 2, 2, 2, 2, 2]
    sonuc = kb.eslesmis_anlamlilik(a, b, adet=500)
    assert sonuc["mrr"]["fark"] > 0
    assert sonuc["mrr"]["p"] > 0.9
