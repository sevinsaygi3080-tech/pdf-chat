"""aday-201: k1/b ızgara ölçümü — bölme ve eşleştirilmiş anlamlılık testi."""
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "tests"))
sys.path.insert(0, str(KOK / "src"))

import benchmark_bm25_k1b as kb  # noqa: E402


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


def test_ayni_siralama_farki_yok():
    sira = [1, 2, 3, None, 5, None]
    sonuc = kb.eslesmis_anlamlilik(sira, list(sira), adet=500)
    assert sonuc["mrr"]["fark"] == 0.0
    assert sonuc["pair_at_5"]["fark"] == 0.0
    assert sonuc["mrr"]["ga95"] == [0.0, 0.0]
    assert sonuc["mrr"]["p"] == 1.0


def test_belirgin_iyilesme_anlamli():
    kotu = [None, 6, 5, 4, None, 3]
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
