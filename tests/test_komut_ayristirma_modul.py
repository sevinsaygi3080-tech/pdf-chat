"""aday-210 modülerleştirme: komut/istek ayrıştırıcılarının yaprak modülü.

70 ad (desen sabitleri + `_parse_*` ayrıştırıcıları) `pdf_chat_app_v44.py`'den
`pdfchat_komut_ayristirma.py`'ye birebir taşındı. Modülün bağımsız import
edilebildiğini, adların v44'te birebir ihrak edildiğini ve tek `_lemmatizer`
örneğinin enjekte edildiğini kanıtlar — davranış değişikliği yok.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def test_leaf_modul_tek_basina_import_edilir():
    """Fresh subprocess'te v44'ü import etmeden modül yüklenebilir."""
    kod = (
        "import sys; sys.path.insert(0, %r); "
        "import pdfchat_komut_ayristirma as ka; "
        "assert 'pdf_chat_app_v44' not in sys.modules; "
        "assert all(hasattr(ka, n) for n in "
        "('_parse_translation_request', '_parse_not_goster', "
        "'_parse_quiz_istegi', '_TRANSLATION_LANGUAGE_ALIASES', "
        "'_ceviri_fiili_koku')); "
        "print('OK')" % str(ROOT / "src")
    )
    son = subprocess.run([sys.executable, "-c", kod], capture_output=True, text=True)
    assert son.returncode == 0, son.stderr
    assert "OK" in son.stdout


def test_adlar_ve_lemmatizer_v44_ten_birebir_ihrak_edilir():
    import pdf_chat_app_v44 as app
    import pdfchat_komut_ayristirma as ka

    assert ka._lemmatizer is app._lemmatizer
    assert ka._TRANSLATION_LANGUAGE_ALIASES is app._TRANSLATION_LANGUAGE_ALIASES
    for ad in (
        "_parse_translation_request", "_parse_translation_request_yerel",
        "_parse_serbest_ceviri_istegi", "_parse_belge_ceviri_istegi",
        "_parse_not_goster", "_parse_kutuphane_istegi",
        "_parse_quiz_istegi", "_parse_im_ekle", "_parse_terim_sil",
    ):
        assert getattr(app, ad) is getattr(ka, ad)


def test_ayristirici_davranisi_korunur():
    import pdfchat_komut_ayristirma as ka

    assert ka._parse_translation_request("çevir 12", 61) == (12, 12, "Türkçe")
    assert ka._parse_translation_request("3-5 ingilizce çevir", 61) == (3, 5, "İngilizce")
    assert ka._parse_belge_ceviri_iptali("belge çevirisini iptal et")
    assert ka._parse_ceviri_devam("çeviriye devam et")
