"""aday-98: finansal-doğrulama modülü (dekont/fatura senaryosu; tamamen-yerel).

Kullanıcı-senaryosu: birkaç-banka-dekontu/fatura eklendiğinde her-birinde
rakam-ifade-çıkarma (para-birimleri/semboller) + matematik-doğrulama
(toplam/KDV/iskonto/taksit/satır-içi-işlem). Ağ-YOK; Decimal. Ölçümler:
TR/EN-sayı-biçimleri, kural-geçti/saptandı/belirsiz, gate-hijyeni
(genel-soru-hijack-yok).
"""
import decimal

import pdfchat_finans_dogrulama as fd

FATURA = """FATURA
Kalem 1: 100,00 TL
Kalem 2: 200,00 TL
Kalem 3: 300,00 TL
Ara Toplam: 600,00 TL
KDV (%20): 120,00 TL
Genel Toplam: 720,00 TL"""


def test_98_para_ayristir_bicimler():
    beklenen = ("1.234,56", decimal.Decimal("1234.56"))
    for ham, bek in (("1.234,56", "1234.56"), ("2.500", "2500"),
                     ("1,234.56", "1234.56"), ("12,5", "12.5"),
                     ("12.50", "12.50"), ("1.234.567", "1234567")):
        d = fd.para_ayristir(ham)
        assert d is not None and str(d) == bek, (ham, d)


def test_98_para_bul_kur_envanteri():
    paralar = fd.para_bul("₺1.234,56 ve $1,234.56 ve 2.500 TL")
    kurlar = [p["kur"] for p in paralar]
    assert "₺" in kurlar and "$" in kurlar and "TL" in kurlar
    assert paralar[0]["deger"] == decimal.Decimal("1234.56")
    assert paralar[2]["deger"] == decimal.Decimal("2500")


def test_98_kdv_gecti():
    r = fd.finansal_dogrulama_raporu(FATURA)
    assert r["profil"]
    kdv = [k for k in r["kontroller"] if k["kural"] == "KDV"]
    assert kdv and kdv[0]["durum"] == "geçti"
    assert "720,00" in kdv[0]["detay"]


def test_98_kdv_saptandi():
    bozuk = FATURA.replace("Genel Toplam: 720,00 TL", "Genel Toplam: 730,00 TL")
    r = fd.finansal_dogrulama_raporu(bozuk)
    kdv = [k for k in r["kontroller"] if k["kural"] == "KDV"]
    assert kdv and kdv[0]["durum"] == "saptandı"
    assert "10,00" in kdv[0]["detay"]


def test_98_satir_toplami():
    r = fd.finansal_dogrulama_raporu(FATURA)
    st = [k for k in r["kontroller"] if k["kural"] == "Satır-toplamı"]
    assert st and st[0]["durum"] == "geçti"
    assert "3 kalem" in st[0]["detay"]
    bozuk = FATURA.replace("Ara Toplam: 600,00 TL", "Ara Toplam: 610,00 TL")
    r2 = fd.finansal_dogrulama_raporu(bozuk)
    st2 = [k for k in r2["kontroller"] if k["kural"] == "Satır-toplamı"]
    assert st2 and st2[0]["durum"] == "saptandı"


def test_98_iskonto():
    metin = ("BRÜT: 1.000,00 TL\nİSKONTO %10\nNET: 900,00 TL")
    r = fd.finansal_dogrulama_raporu(metin)
    isk = [k for k in r["kontroller"] if k["kural"] == "İskonto"]
    assert isk and isk[0]["durum"] == "geçti"


def test_98_taksit():
    metin = ("Aylık Taksit: 500,00 TL — 12 Taksit\nToplam: 6.000,00 TL")
    r = fd.finansal_dogrulama_raporu(metin)
    tk = [k for k in r["kontroller"] if k["kural"] == "Taksit"]
    assert tk and tk[0]["durum"] == "geçti"


def test_98_inline_islem():
    metin = ("Ödeme: 250,00 + 300,00 = 550,00 TL")
    r = fd.finansal_dogrulama_raporu(metin)
    il = [k for k in r["kontroller"] if k["kural"] == "İşlem-doğrulama"]
    assert il and il[0]["durum"] == "geçti"
    bozuk = metin.replace("= 550,00", "= 560,00")
    r2 = fd.finansal_dogrulama_raporu(bozuk)
    il2 = [k for k in r2["kontroller"] if k["kural"] == "İşlem-doğrulama"]
    assert il2 and il2[0]["durum"] == "saptandı"


def test_98_gate_hijyeni_genel_soru():
    """Finansal-belge + GENEL-soru → hijack-YOK (normal-LLM-akışı)."""
    r = fd.finansal_dogrulama_raporu(FATURA)
    assert fd.senaryo_eslesme("Konuları özetle", r) is False
    assert fd.senaryo_eslesme("Bu belge ne hakkında?", r) is False
    assert fd.senaryo_eslesme("toplamları doğrula", r) is True
    assert fd.senaryo_eslesme("KDV tutarları doğru mu?", r) is True


def test_98_gate_finansal_olmayan_belge():
    r = fd.finansal_dogrulama_raporu("Bu bir roman özetidir. Bölümler: 5.")
    assert not r["profil"]
    assert fd.senaryo_eslesme("toplamları doğrula", r) is False


def test_98_rapor_metni_yerel_kanit():
    r = fd.finansal_dogrulama_raporu(FATURA)
    t = fd.rapor_metni(r)
    assert "ağ-isteği yok" in t
    assert "hiçbir sunucuya gönderilmedi" in t
    assert "GEÇTİ" in t


def test_98_dekont_cesitliligi():
    dekont = """BANKA DEKONTU
İşlem: Havale
Tutar: 3.750,50 TL
Komisyon: 15,00 TL
Toplam Kesinti: 3.765,50 TL"""
    r = fd.finansal_dogrulama_raporu(dekont)
    assert r["profil"]
    # Toplam-Kesinti = Tutar + Komisyon (inline-yapı-değil; satır-toplamı-adayı)
    # kural-kapsamı-dürüst: eşleşmeyen-desen → belirsiz/eksik-değil-KESİNLİKLE
    for k in r["kontroller"]:
        assert k["durum"] in ("geçti", "saptandı", "belirsiz")
