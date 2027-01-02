"""Yanıttaki alıntıların belirtilen sayfada yerelde doğrulanması."""
from __future__ import annotations

import pytest

app = pytest.importorskip("pdf_chat_app_v44")

KAYNAK = (
    "--- Sayfa 1 ---\n"
    "Bu cümle PDF içinde birebir bulunuyor. İkinci alıntı burada yok.\n"
    "--- Sayfa 2 ---\n"
    "Başka bir sayfadaki metin.\n"
)


def test_alinti_belirtilen_sayfada_dogrulanir():
    cevap = 'Metne göre "Bu cümle PDF içinde birebir bulunuyor." deniyor.'

    not_metni = app._alinti_dogrulama_notu(cevap, [1], KAYNAK, 2)

    assert "1/1 alıntı" in not_metni
    assert "sayfa: 1" in not_metni
    assert "Yerel alıntı doğrulaması" in not_metni
    assert "Doğrulanamayan alıntı" not in not_metni


def test_alinti_yanlis_sayfada_dogrulanmaz():
    cevap = 'Metne göre "Bu cümle PDF içinde birebir bulunuyor." deniyor.'

    not_metni = app._alinti_dogrulama_notu(cevap, [2], KAYNAK, 2)

    assert "0/1 alıntı" in not_metni
    assert "Doğrulanamayan alıntı" in not_metni
    assert "Bu cümle PDF içinde birebir bulunuyor." in not_metni


def test_bosluk_farki_esnek_eslesmeyle_dogrulanir():
    kaynak = "--- Sayfa 1 ---\nBu cümle\nPDF içinde birebir bulunuyor.\n"
    cevap = 'Alıntı: "Bu cümle PDF içinde birebir bulunuyor."'

    not_metni = app._alinti_dogrulama_notu(cevap, [1], kaynak, 1)

    assert "1/1 alıntı" in not_metni
    assert "yalnız boşluk esnek" in not_metni


def test_kod_bloklarindaki_alintilar_yok_sayilir():
    cevap = '```\n"Bu cümle PDF içinde birebir bulunuyor."\n```'

    assert app._alinti_dogrulama_notu(cevap, [1], KAYNAK, 2) == ""


def test_kaynak_yoksa_veya_alinti_kisaysa_not_eklenmez():
    assert app._alinti_dogrulama_notu('"Bu cümle PDF içinde birebir bulunuyor."', [], KAYNAK, 2) == ""
    assert app._alinti_dogrulama_notu('"kısa"', [1], KAYNAK, 2) == ""


def test_kismi_dogrulama_ikisini_birlikte_raporlar():
    cevap = (
        'Birinci: "Bu cümle PDF içinde birebir bulunuyor." '
        'İkinci: "Bu metin kaynakta hiç bulunmuyor."'
    )

    not_metni = app._alinti_dogrulama_notu(cevap, [1], KAYNAK, 2)

    assert "1/2 alıntı" in not_metni
    assert "sayfa: 1" in not_metni
    assert "Doğrulanamayan alıntı" in not_metni
    assert "Bu metin kaynakta hiç bulunmuyor." in not_metni
