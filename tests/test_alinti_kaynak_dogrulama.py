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


def test_tilde_ve_kapatilmamis_kod_citleri_alinti_sayilmaz():
    cevap = '~~~\n"Bu cümle PDF içinde birebir bulunuyor."\n~~~\n```\n"Bu metin kaynakta yok."'
    assert app._cevap_alintilarini_cikar(cevap) == []


def test_cok_satirli_alinti_dogrulanir():
    kaynak = "--- Sayfa 1 ---\nBu cümle\nPDF içinde birebir\nbulunuyor.\n"
    cevap = 'Alıntı: "Bu cümle\nPDF içinde birebir bulunuyor."'

    not_metni = app._alinti_dogrulama_notu(cevap, [1], kaynak, 1)

    assert "1/1 alıntı" in not_metni
    assert "sayfa: 1" in not_metni


def test_uzun_ve_altidan_fazla_alintilar_dogrulanir():
    uzun = "Uzun alıntı " + ("metin " * 90) + "son."
    parcalar = [f"Alıntı {i}: \"Bu kaynak cümlesi {i} numaralıdır.\"" for i in range(7)]
    kaynak = "--- Sayfa 1 ---\n" + uzun + "\n" + "\n".join(
        f"Bu kaynak cümlesi {i} numaralıdır." for i in range(7)
    )
    cevap = " ".join(parcalar) + f' "{uzun}"'

    not_metni = app._alinti_dogrulama_notu(cevap, [1], kaynak, 1)

    assert "8/8 alıntı" in not_metni


def test_ic_ice_ve_karisik_tirnaklar_tek_alinti_sayilir():
    cevap = '“Dışarıda "iç alıntı" bulunuyor.”'
    kaynak = '--- Sayfa 1 ---\nDışarıda "iç alıntı" bulunuyor.'

    alintilar = app._cevap_alintilarini_cikar(cevap)

    assert alintilar == ['Dışarıda "iç alıntı" bulunuyor.']


def test_kutuphaneci_alt_kume_sayfa_isaretlerinden_ayristirilir():
    kaynak = "--- Sayfa 3 ---\nBu cümle PDF içinde birebir bulunuyor.\n"
    cevap = 'Metne göre "Bu cümle PDF içinde birebir bulunuyor." deniyor.'

    not_metni = app._alinti_dogrulama_notu(cevap, [3], kaynak, 10)

    assert "1/1 alıntı" in not_metni
    assert "sayfa: 3" in not_metni


def test_yanlis_sayfa_atfi_uyarilir():
    kaynak = (
        "--- Sayfa 1 ---\nBaşka metin.\n"
        "--- Sayfa 2 ---\nBu cümle PDF içinde birebir bulunuyor.\n"
    )
    cevap = 'Sayfa 1\'de "Bu cümle PDF içinde birebir bulunuyor." yazıyor.'

    not_metni = app._alinti_dogrulama_notu(cevap, [1, 2], kaynak, 2)

    assert "Sayfa atfı uyuşmayan alıntı" in not_metni
    assert "sayfa 1 belirtilmiş, sayfa 2" in not_metni


def test_tarama_siniri_asilirsa_kapsam_uyarisi_verilir():
    kaynak = "--- Sayfa 1 ---\n" + ("x" * 100_020) + "\nBu cümle PDF içinde birebir bulunuyor."
    cevap = 'Metne göre "Bu cümle PDF içinde birebir bulunuyor." deniyor.'

    not_metni = app._alinti_dogrulama_notu(cevap, [1], kaynak, 1)

    assert "0/1 alıntı" in not_metni
    assert "ilk 100.000 karakteri" in not_metni
