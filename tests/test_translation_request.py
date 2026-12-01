"""Sayfa çevirisi isteği çözümleyici ve yerel bilgi mesajı.

Kullanıcı isteği: istenen sayfanın (ör.) Türkçeye çevriltülebilmesi — sayfa
okuma yerel, sağlayıcıya tek ekonomik istek. Çözümleyici saf ve ekransız
sınanır; sağlayıcı yoksa istek gönderilmez, yerel uyarı geçmişe düşer.
"""
from __future__ import annotations

import pdf_chat_app_v44 as app


def P(q, pages):
    return app._parse_translation_request(q, pages)


def test_simple_forms():
    assert P("çevir 12", 61) == (12, 12, "Türkçe")
    assert P("12. sayfayı türkçeye çevir", 61) == (12, 12, "Türkçe")
    assert P("sayfa 7 yi çevir", 61) == (7, 7, "Türkçe")


def test_range_and_target_language():
    assert P("3-5 sayfalarını ingilizceye çevir", 61) == (3, 5, "İngilizce")
    assert P("çevir 12-14 almanca", 100) == (12, 14, "Almanca")
    assert P("20. sayfayı english translate", 61) == (20, 20, "İngilizce")


def test_reversed_range_is_normalized():
    assert P("çevir 9-4", 61) == (4, 9, "Türkçe")


def test_last_language_word_wins():
    # 'türkçeden ingilizceye' biçiminde hedef dil sonekle ayrışır.
    assert P("türkçeden ingilizceye çevir 3", 61) == (3, 3, "İngilizce")


def test_no_keyword_or_no_page_returns_none():
    assert P("özetle 12", 61) is None          # çevir anahtar sözcüğü yok
    assert P("çeviri yap", 61) is None          # sayfa numarası yok (çeviri kelimesi eşleşmez)
    assert P("çevir", 61) is None               # sayfa yok
    assert P("", 61) is None


def test_out_of_range_pages_are_rejected():
    assert P("500. sayfayı çevir", 61) is None
    assert P("çevir 0", 61) is None
    assert P("çevir 99999", 0) is None  # sayfa sayısı bilinmiyorsa da üst sınır var


def test_physical_page_slicing_feeds_translation():
    pages = app._physical_pdf_pages("bir\fiçki\füç")
    assert len(pages) == 3 and pages[1] == "içki"


def test_local_notice_records_without_provider():
    calls = {"autosave": 0, "badges": 0, "add": []}
    inst = app.App.__new__(app.App)
    path = "/tmp/kitap.pdf"
    inst.history = []
    inst.active_pdf_path = path
    inst.pdf_histories = {path: []}
    inst._response_counter = 0
    inst._autosave_async = lambda: calls.__setitem__("autosave", calls["autosave"] + 1)
    inst._update_pdf_msg_badges = lambda: calls.__setitem__("badges", calls["badges"] + 1)
    inst._add_msg = lambda role, text, **kw: calls["add"].append((role, text))
    inst._append_local_assistant_notice("çeviri anahtar gerektirir")
    assert inst.history[-1]["role"] == "assistant"
    assert inst.history[-1]["model"] == "yerel"
    assert inst.pdf_histories[path] == inst.history
    assert calls["autosave"] == 1 and calls["badges"] == 1
    assert calls["add"] and calls["add"][0][0] == "assistant"


# ── aday-31: Zeyrek kök-eşdeğerliği (kullanıcı isteği: 'ingilizce sonrası
#    çevir/yaz kelime kökleri AYNI işlem') ──────────────────────────────

def test_kok_esdegerligi_numarasiz_yaz_ve_cevir_ayni_islem():
    Y = app._parse_translation_request_yerel
    # KULLANICI İSTEĞİNİN ÇEKİRDEĞİ: aynı sayfa, aynı hedef dil — tek işlem.
    assert Y("sayfayı ingilizce çevir", 10, 3) == (3, 3, "İngilizce", None)
    assert Y("sayfayı ingilizce yaz", 10, 3) == (3, 3, "İngilizce", None)
    # çekimli+nesnesiz istek aday-32 F1 ile AI/serbest yola bırakıldı
    # (sayfa-isteklerini ele geçirmesin); belge-nesneli çekimli hâlâ sayfa-yolunda:
    assert Y("ingilizceye çevirir misin", 10, 2) is None
    assert Y("sayfanın metnini almanca yazmalıyım", 10, 4) == (4, 4, "Almanca", None)
    assert Y("metni türkçeye yazarak ver", 10, 1) == (1, 1, "Türkçe", None)


def test_kok_duzeyinde_arama_benzeri_istekler_ceviri_sanilmaz():
    Y = app._parse_translation_request_yerel
    P2 = app._parse_translation_request
    # nesne-koruma: belge-artifact nesnesi (metn/sayfayı/belgeyi...) yoksa çeviri değil
    assert Y("ingilizce kelimeleri yaz", 10, 2) is None
    assert Y("ingilizce yaz", 10, 2) is None          # bare: belirsiz → AI-yolu
    assert Y("sayfayı oku", 10, 2) is None            # fiil kökü çeviri değil
    assert P2("sayfa 5'teki ingilizce kelimeleri yaz", 61) is None
    assert P2("ingilizce yaz", 61) is None            # mevcut çapa korunur
    assert P2("sayfa 55 metnini yaz", 61) is None     # dilsiz: mevcut çapa korunur


def test_numarali_cekimli_fiil_kokle_cozulur():
    P2 = app._parse_translation_request
    # 'çevirir misin' literal \bçevir\b kapısını geçemezti; Zeyrek köküyle çözülür
    assert P2("12. sayfayı türkçeye çevirir misin", 61) == (12, 12, "Türkçe")
    assert P2("55. sayfanın metnini ingilizce yazmalıyım", 61) == (55, 55, "İngilizce")
    assert P2("20. sayfayı english translate", 61) == (20, 20, "İngilizce")


def test_kok_cozucu_dilsiz_sorguda_maliyetsiz():
    # dil adı yoksa get_stem çağrılmaz: sorgu yolu ucuz kalmalı.
    import unittest.mock as mock
    with mock.patch.object(app, "_lemmatizer") as sahte:
        assert app._ceviri_fiili_koku("özetle 12 ve listele") is None
        sahte.get_stem.assert_not_called()


# ── aday-32 F1: çekimli-fiil serbest-çeviri + yerel-red (kullanıcı vakası:
#    'ingilizce cümle buraya" ingilizceye çevir' belge/sayfa-1 çeviriyordu) ──

def test_f1_cekimli_kuyruk_serbest_ceviriye_duser():
    S = app._parse_serbest_ceviri_istegi
    assert S("The car is red. bunu ingilizceye çevirir misin") == ("The car is red.", "en")
    assert S("The experiment failed. onu türkçeye çevirir misin") == ("The experiment failed.", "tr")
    assert S("şu cümleyi ingilizceye çevirmek istiyorum: He went home.") == ("He went home.", "en")
    assert S("verilen cümleyi ingilizceye çevirmek istiyorum: The car is red.") == \
        ("The car is red.", "en")


def test_f1_yerel_yolu_cumle_isteklerini_ele_gecirmez():
    Y = app._parse_translation_request_yerel
    # KULLANICI VAKASI (birebir): yer tutuculu cümle-formu belge/sayfa-1 ÇEVRİMEZ
    assert Y('ingilizce cümle buraya" ingilizceye çevir', 10, 2) is None
    # literal + cümle-nesnesi + sayfasız/numarasız → serbest/AI yolu
    assert Y("bunu ingilizceye çevir", 10, 2) is None
    # sayfa-istekleri aynen korunur
    assert Y("sayfayı ingilizce çevir", 10, 3) == (3, 3, "İngilizce", None)
    assert Y("sayfanın metnini almanca yazmalıyım", 10, 4) == (4, 4, "Almanca", None)
    assert Y("metni türkçeye yazarak ver", 10, 1) == (1, 1, "Türkçe", None)


def test_f1_yer_tutucu_metin_serbestte_icerik_ister():
    S = app._parse_serbest_ceviri_istegi
    # yalnız yer-tutucu kelimeler içerik sayılmaz → cümle-yolu yazım yolunu söyler
    assert S("verilen cümleyi türkçeye çevir") == (None, "tr")
    assert S("bunu ingilizceye çevir") == (None, "en")
    # nesnesiz/çekimli kuyruk serbest'e düşmez (sayfa veya AI karar verir)
    assert S("The car is red. ingilizceye çevirir misin") is None
    assert S("sayfayı ingilizce çevirir misin") is None


def test_f1_numarali_colon_formu_serbeste_dusmez():
    S = app._parse_serbest_ceviri_istegi
    # sayfa numaralı colon-biçimi serbest kök-yoluna düşmez (sayfa-yolu karar verir)
    assert S("12. sayfayı türkçeye çevirmek istiyorum: metin buraya") is None
    # mevcut IKIPCT pozitifleri etkilenmez
    assert S('bu metni ingilizceye çevir: Evet, kabul ediyorum.') == ("Evet, kabul ediyorum.", "en")
