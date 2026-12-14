"""atlan_denetle.py: atlama grupları + ana-modül kapısı."""
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
BETIK = KOK / "scripts" / "atlan_denetle.py"


@pytest.fixture(scope="module")
def mod():
    import importlib.util
    spec = importlib.util.spec_from_file_location("atlan_denetle", BETIK)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _xml_yaz(tmp_path, mesajlar):
    """mesajlar: [(test adı, atlama mesajı)] — JUnit benzeri XML üretir."""
    kok = ET.Element("testsuites")
    ts = ET.SubElement(kok, "testsuite")
    for ad, mesaj in mesajlar:
        tc = ET.SubElement(ts, "testcase", {"classname": "tests.x", "name": ad})
        if mesaj is not None:
            ET.SubElement(tc, "skipped", {"message": mesaj})
    yol = tmp_path / "r.xml"
    ET.ElementTree(kok).write(yol, encoding="utf-8")
    return yol


def test_gruplama_ve_sayim(mod):
    atlamalar = [("X11 gerekli", "t::a"), ("X11 gerekli", "t::b"),
                 ("could not import 'fastembed'", "t::c")]
    sayac, ornekler = mod.grupla(atlamalar)
    assert sayac["X11 gerekli"] == 2
    assert sayac["could not import 'fastembed'"] == 1
    assert ornekler["X11 gerekli"] == ["t::a", "t::b"]


def test_ana_modul_kirmizi_yapar(mod):
    sayac, ornekler = mod.grupla(
        [("could not import 'fastembed': No module named 'fastembed'", "t::a")])
    kirmizi, satirlar = mod.raporla(sayac, ornekler, ("fastembed",))
    assert kirmizi
    assert any("KIRMIZI" in s for s in satirlar)
    assert any("toplam 1" in s for s in satirlar)


def test_ana_modul_yoksa_yesil(mod):
    sayac, ornekler = mod.grupla([("X11 gerekli", "t::a")])
    kirmizi, satirlar = mod.raporla(sayac, ornekler, ("fastembed",))
    assert not kirmizi
    assert any("toplam 1" in s for s in satirlar)


def test_buyuk_grup_notu(mod):
    sayac, ornekler = mod.grupla([("X11 gerekli", f"t::{i}") for i in range(5)])
    kirmizi, satirlar = mod.raporla(sayac, ornekler, (), buyuk_esik=2)
    assert not kirmizi
    assert any("büyük grup" in s for s in satirlar)


def test_main_xml_okur_ve_kirmizi_doner(mod, tmp_path):
    yol = _xml_yaz(tmp_path, [("t1", "could not import 'bm25s'"),
                              ("t2", None)])
    assert mod.main([str(yol), "--beklenen", "bm25s"]) == 1
    yol2 = _xml_yaz(tmp_path, [("t1", "X11 gerekli")])
    assert mod.main([str(yol2), "--beklenen", "bm25s"]) == 0


def test_kendini_dene_gecer(mod):
    assert mod.kendimi_dene() == 0


def test_alt_dize_eslesmesi_kirmizi_yapmaz(mod):
    # 'pymupdf4llm' sürüm uyumsuzluğu 'pymupdf' alt dizesini taşır ama
    # pymupdf modülü kurulu; kapı yalnız gerçek import eksiliğinde kırmızı.
    mesaj = ("could not import 'pymupdf4llm': Requires PyMuPDF VERSION='2.1' "
             "VERSION_TUPLE=(2, 1), but you have pymupdf.__version__='1.28.2'")
    sayac, ornekler = mod.grupla([(mesaj, "t::a")])
    kirmizi, satirlar = mod.raporla(sayac, ornekler, ("fastembed", "pymupdf"))
    assert not kirmizi
    assert not any("KIRMIZI" in s for s in satirlar)


@pytest.mark.parametrize("mesaj", [
    "FastEmbed modeli bu ortamda çevrimdışı açılamadı",
    "Gömülü model yolu yok (PDFCHAT_TEST_FASTEMBED)",
])
def test_fastembed_model_atlamasi_kirmizi_yapmaz(mod, mesaj):
    sayac, ornekler = mod.grupla([(mesaj, "t::a")])
    kirmizi, satirlar = mod.raporla(sayac, ornekler, ("fastembed", "pymupdf"))
    assert not kirmizi
    assert not any("KIRMIZI" in s for s in satirlar)
