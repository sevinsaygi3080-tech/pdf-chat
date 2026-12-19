"""aday-201: k1/b × idf_method ortak ızgara betiği — kapsam ve kararlılık."""
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "tests"))
sys.path.insert(0, str(KOK / "src"))


def _ciftler():
    return [
        {"kitap": kitap, "sayfa": sayfa, "soru": f"s{sayfa}"}
        for kitap in ("a", "b", "c")
        for sayfa in (1, 2)
    ]


def test_kombinasyonlar_kapsamli_ve_tekil():
    pytest.importorskip("bm25s")
    import benchmark_bm25_k1b_idf as kj

    k = kj.kombinasyonlar()
    assert len(k) == len(set(k)) == 108
    assert kj.TABAN in k
    assert {x[0] for x in k} == {0.8, 1.0, 1.2, 1.5, 1.8, 2.0}
    assert {x[1] for x in k} == {0.3, 0.4, 0.5, 0.6, 0.75, 0.9}
    assert {x[2] for x in k} == {"lucene", "robertson", "atire"}


def test_kitap_stabilitesi_her_kitapta_iyi():
    pytest.importorskip("bm25s")
    import benchmark_bm25_k1b_idf as kj

    aday = [1, 1, 1, 1, 1, 1]
    taban = [2, 2, 2, 2, 2, 2]
    stab = kj.kitap_stabilitesi(aday, taban, _ciftler())
    assert stab["pozitif_kitap"] == 3
    assert stab["negatif_kitap"] == 0
    assert stab["min_loo"] > 0
    assert stab["kararli"] is True


def test_kitap_stabilitesi_tek_kitap_tasiyorsa_kararsiz():
    pytest.importorskip("bm25s")
    import benchmark_bm25_k1b_idf as kj

    # Yalnız kitap "a" iyileşir; "a" dışarıda kalınca fark sıfırlanır.
    aday = [1, 1, 2, 2, 2, 2]
    taban = [2, 2, 2, 2, 2, 2]
    stab = kj.kitap_stabilitesi(aday, taban, _ciftler())
    assert stab["min_loo"] == 0.0
    assert stab["kararli"] is False


def test_karar_kurali_ayar_ve_test_anlamliligi():
    pytest.importorskip("bm25s")
    import benchmark_bm25_k1b_idf as kj

    iyi = {"mrr": {"fark": 0.01, "ga95": [0.001, 0.02], "p": 0.01}}
    assert kj._anlamli(iyi)
    assert not kj._anlamli({"mrr": {"fark": 0.01, "ga95": [0.0, 0.02], "p": 0.01}})
    assert not kj._anlamli({"mrr": {"fark": 0.01, "ga95": [0.001, 0.02], "p": 0.05}})
    assert not kj._anlamli({"mrr": {"fark": -0.01, "ga95": [-0.02, -0.001], "p": 0.01}})
