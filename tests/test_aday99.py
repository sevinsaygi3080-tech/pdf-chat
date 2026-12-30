"""aday-99: formül-atölyesi modülü + yerel-senaryo entegrasyonu (v44-hook).

Senaryo-B: sınav-kitapçığı eklendiğinde formülleri YENİDEN-YAZMA (adım-adım),
HESAPLAMA ve AÇIKLAMA — tamamen-yerel; LLM-isteği-gönderilmez (yerel-öncelik).
Entegrasyon: _worker_streaming-engine-öncesi hook + _deliver_offline_answer
'metin'-parametresi. Güvenlik: AST-izin-listesi (Name→sembolik; Call/Attr→red).
"""
import pytest

import pdfchat_formul_atolyesi as fa

KITAPCIK = """Soru 1: 2 + 3 × 4 = ?
Soru 2: (10 - 4) ÷ 2 = 3
Soru 3: √81 = 9
Soru 4: a² + b² = c²"""


def test_99_normalle_tr_bicimler():
    assert fa.normalle("1.234,56") == "1234.56"
    assert fa.normalle("2 + 3 × 4") == "2 + 3 * 4"
    assert fa.normalle("10 ÷ 4") == "10 / 4"
    assert fa.normalle("√81") == "((81)**0.5)"
    assert fa.normalle("%20") == "((20)/100)"


def test_99_hesap_adim_adim():
    g = fa.senaryo_raporu("Soru 1: 2 + 3 × 4 = ?")
    c = fa.cozum(g["formuller"][0])
    assert c["tur"] == "hesap"
    assert c["sonuc"] == "14"
    assert any("3 * 4 = 12" in a for a in c["adimlar"])
    assert any("2 + 12 = 14" in a for a in c["adimlar"])


def test_99_dogrulama_gecti_saptandi():
    g = fa.senaryo_raporu("Soru 2: (10 - 4) ÷ 2 = 3\nSoru 3: √81 = 9")
    c0 = fa.cozum(g["formuller"][0])
    c1 = fa.cozum(g["formuller"][1])
    assert c0["tur"] == "doğrulama" and c0["sonuc"] is True
    assert c1["tur"] == "doğrulama" and c1["sonuc"] is True
    g2 = fa.senaryo_raporu("Soru: 2 × 3 = 7")
    c2 = fa.cozum(g2["formuller"][0])
    assert c2["tur"] == "doğrulama" and c2["sonuc"] is False


def test_99_sembolik_degisken_onceligi():
    g = fa.senaryo_raporu(KITAPCIK)
    c = fa.cozum(g["formuller"][3])
    assert c["tur"] == "sembolik"
    assert c["degiskenler"] == ["a", "b", "c"]
    # değişken-yanı-taraf (x × y = 12) sembolik-kalır (hesap-kaçışı-yok)
    g2 = fa.senaryo_raporu("Soru: x × y = 12")
    c2 = fa.cozum(g2["formuller"][0])
    assert c2["tur"] == "sembolik"
    assert c2["degiskenler"] == ["x", "y"]


def test_99_guvenlik_izin_disi():
    """AST-allowlist: Name→sembolik; Call/Attribute→RED (eval-enjeksiyonu-kapalı)."""
    g = fa.senaryo_raporu("Test: __import__('os') = 1")
    if g["formuller"]:                        # detect-bile-etmezse de kabul
        c = fa.cozum(g["formuller"][0])
        assert c["tur"] == "reddedildi"
    d1, dg1, h1 = fa._degerlendir("__import__('os').system('x')")
    assert d1 is None and h1 and "izin-dışı" in h1
    d2, dg2, h2 = fa._degerlendir("(5).__class__")
    assert d2 is None and h2 and "izin-dışı" in h2
    d3, dg3, h3 = fa._degerlendir("open('/etc/passwd')")
    assert d3 is None and h3 and "izin-dışı" in h3
    # üs-sınırı
    d4, _, h4 = fa._degerlendir("9999999 ** 9999999")
    assert d4 is None and h4 and "sınır" in h4
    d5, _, h5 = fa._degerlendir("9 ** 9 ** 9")
    assert d5 is None and h5 and "sınır" in h5


def test_99_zincirli_us_sagdan_hesaplanir():
    adimlar, kalan = fa._adim_adim("2 ** 3 ** 2")
    assert adimlar[0] == "3 ** 2 = 9"
    assert kalan == "512"
    d, _, hata = fa._degerlendir("2 ** 3 ** 2")
    assert d is None and hata == "üs-sınırı-aşıldı"


def test_99_negatifli_us_zinciri_dogru_cozulur():
    _, kalan = fa._adim_adim("-2 ** 2 ** 2")
    assert kalan == "-16"
    _, kalan2 = fa._adim_adim("2 ** -3 ** 2")
    assert abs(float(kalan2) - 1 / 512) < 1e-6


def test_99_asiri_us_zinciri_tasmaz():
    adimlar, kalan = fa._adim_adim("9 ** 9 ** 9")
    assert kalan == "9 ** 9 ** 9"
    assert adimlar == []


def test_99_bir_tabanli_us_zinciri_birdir():
    _, kalan = fa._adim_adim("1 ** 100 ** 100")
    assert kalan == "1"


def test_99_gate_hijyeni():
    g = fa.senaryo_raporu(KITAPCIK)
    assert g["profil"]
    assert fa.senaryo_eslesme("Konuları özetle", g) is False
    assert fa.senaryo_eslesme("formülleri çöz ve açıkla", g) is True
    assert fa.senaryo_eslesme("sınav sorularını hesapla", g) is True


def test_99_rapor_metni_yerel_kanit():
    g = fa.senaryo_raporu(KITAPCIK)
    t = fa.rapor_metni(g)
    assert "ağ-isteği yok" in t
    assert "hiçbir sunucuya gönderilmedi" in t
    assert "GEÇTİ" in t
    assert "değişkenli ifade" in t


# ── v44-entegrasyon (yerel-öncelik hook) ──

def test_99_v44_yerel_senaryo_finans(monkeypatch):
    import pdf_chat_app_v44 as v44
    monkeypatch.setenv("PDFCHAT_YEREL_SENARYO", "1")
    sonuc = v44._yerel_senaryo_yaniti(
        "toplamları ve KDV'yi doğrula",
        "FATURA\nKalem 1: 100,00 TL\nKalem 2: 200,00 TL\n"
        "Ara Toplam: 300,00 TL\nGenel Toplam: 300,00 TL\nKDV: 0")
    assert sonuc is not None
    metin, senaryo, n = sonuc
    assert senaryo == "finansal-doğrulama" and n >= 1
    assert "Yerel finansal doğrulama" in metin


def test_99_v44_yerel_senaryo_formul(monkeypatch):
    import pdf_chat_app_v44 as v44
    monkeypatch.setenv("PDFCHAT_YEREL_SENARYO", "1")
    sonuc = v44._yerel_senaryo_yaniti(
        "sınav sorularındaki formülleri çöz",
        "Soru 1: 2 + 3 × 4 = ?\nSoru 2: (10 - 4) ÷ 2 = 3\nSoru 3: √81 = 9")
    assert sonuc is not None
    metin, senaryo, n = sonuc
    assert senaryo == "formül-atölyesi" and n >= 2


def test_99_v44_yerel_senaryo_kapalic_ve_genel_soru(monkeypatch):
    import pdf_chat_app_v44 as v44
    metin = ("FATURA\nKalem 1: 100,00 TL\nKalem 2: 200,00 TL\n"
             "Ara Toplam: 300,00 TL\nGenel Toplam: 300,00 TL")
    monkeypatch.setenv("PDFCHAT_YEREL_SENARYO", "1")
    assert v44._yerel_senaryo_yaniti("Konuları özetle", metin) is None
    monkeypatch.setenv("PDFCHAT_YEREL_SENARYO", "0")
    assert v44._yerel_senaryo_yaniti("toplamları doğrula", metin) is None


def test_99_v44_hook_kaynak_pini():
    """Worker-hook-çapa: engine'den ÖNCE; _deliver_offline_answer 'metin'-param."""
    import pathlib
    s = (pathlib.Path(__file__).resolve().parents[1] / "src" /
         "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    hook_ix = s.index('PDFCHAT_YEREL_SENARYO')
    engine_ix = s.index("engine = ChatEngine(ctx.provider")
    assert hook_ix < engine_ix
    assert 'metin: str | None = None' in s
    assert "_yerel_senaryo_yaniti" in s
    # ağ-hazırlığından-önce (ChatEngine-try'ında-hiç-ulaşılmaz eşleşmede)
    bolge = s[s.index("def _worker_streaming"):engine_ix + 50]
    assert "Yerel-senaryo yanıtı" in bolge
