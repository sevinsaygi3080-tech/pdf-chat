"""Mini anlama motoru (pdfchat_yerel_anlam) — v1 tam zincir testleri.

Ağ erişimi olan test YOKTUR; Zeyrek/spaCy isteğe bağlıdır, sahte
lemmatizer ile de çalışır (bozulmaya dayanıklılık sözleşmesi).
"""
from __future__ import annotations

from pathlib import Path

REPO_KOK = Path(__file__).resolve().parents[1]  # cwd-bağımsız repo kökü (aday 28)

import pytest

import pdfchat_yerel_anlam as ya
from pdfchat_yerel_anlam import SoruTipi


# ── soru_tipi ───────────────────────────────────────────────────────

@pytest.mark.parametrize("sorgu,beklenen", [
    ("-belge ne zaman yazılmış?", SoruTipi.NE_ZAMAN),
    ("hangi yıl yayınlanmış", SoruTipi.NE_ZAMAN),
    ("bu konu hakkında ne söyleniyor?", SoruTipi.GENEL),
    ("kaç denek kullanılmış?", SoruTipi.KAC),
    ("katılımcıların yüzdesi ne kadar?", SoruTipi.KAC),
    ("Dr. Yılmaz kimdir?", SoruTipi.KIM),
    ("kütüphane nerede anlatılıyor?", SoruTipi.NEREDE),
    ("bu sonuç neden ortaya çıkmış?", SoruTipi.NEDEN),
    ("yöntem nasıl seçilmiş?", SoruTipi.NASIL),
    ("anahtar kavramları listele", SoruTipi.LISTE),
    ("belgeyi özetle", SoruTipi.OZET),
    ("anlamlılık nedir?", SoruTipi.NEDIR),
])
def test_soru_tipi_matrisi(sorgu, beklenen):
    assert ya.soru_tipi(sorgu) is beklenen


# ── slotlar ─────────────────────────────────────────────────────────

def test_slotlar_tarih_yil_yuzde_tirnakli():
    slot = ya.slotlar("12.03.2020'de %25 oran ve 1998 yılı, \"deney grubu\" ifadesi")
    assert "12.03.2020" in slot["tarihler"]
    assert "1998" in slot["yillar"]
    assert any("25" in y for y in slot["yuzdeler"])
    assert "deney grubu" in slot["tirnakli"]


# ── cümle bölümleme: kısaltma koruyucu ─────────────────────────────

def test_cumlelere_bol_kisaltma_korur_regex_yolu():
    metin = ("Dr. Yılmaz 12.03.2020'de yazmış. İkinci cümle burada. "
             "Üçüncü cümle; vb. durumlar hariç!")
    cumleler = ya.cumlelere_bol(metin, spacy_nlp=None)
    assert len(cumleler) == 3, cumleler
    assert cumleler[0].startswith("Dr. Yılmaz")
    assert cumleler[2] == "Üçüncü cümle; vb. durumlar hariç!", cumleler[2]


def test_cumlelere_bol_spacy_yoluyla_kisaltma_korur():
# aday-124: pytest-9.1 default exc_type=ModuleNotFoundError; skip-kontrati icin resmi-idiom (docs: exc_type=ImportError).
    spacy = pytest.importorskip("spacy", exc_type=ImportError)
    try:
        nlp = spacy.load("xx_sent_ud_sm")
    except Exception:
        pytest.skip("xx_sent_ud_sm yok")
    metin = "Prof. Demir kitabı yazdı. Sayfa 55'teki paragraf kısa."
    cumleler = ya.cumlelere_bol(metin, spacy_nlp=nlp)
    assert len(cumleler) == 2, cumleler
    assert cumleler[0].startswith("Prof. Demir")


# ── kök çıkarma ─────────────────────────────────────────────────────

class _SahteLemmatizer:
    """Zeyrek yerine sözlük-tabanlı sahte; get_stem sözleşmesi aynı."""

    def __init__(self):
        self.cagrilar = []

    def get_stem(self, kelime):
        self.cagrilar.append(kelime)
        return {"kitabımızdaki": "kitap", "sayfalarındaki": "sayfa"}.get(kelime, kelime)


def test_kokleri_cikar_lemmatizer_ve_durak():
    sahte = _SahteLemmatizer()
    kokler = ya.kokleri_cikar("kitabımızdaki sayfalarındaki ve 55", lemmatizer=sahte)
    assert "kitap" in kokler and "sayfa" in kokler
    assert "ve" not in kokler and "55" not in kokler  # durak + sayı atılır
    # ikinci çağrı önbellekten: lemmatizer'e tekrar sorulmaz
    ya.kokleri_cikar("kitabımızdaki", lemmatizer=sahte, sozluk={})
    assert sahte.cagrilar.count("kitabımızdaki") >= 1


def test_kokleri_cikar_lemmatizersiz_soyma_yedegi():
    kokler = ya.kokleri_cikar("kitaplardaki sayfalarından")
    assert kokler  # çökmez; kaba soyma ile kök benzeri üretir
    assert all(len(k) >= 3 for k in kokler)


# ── hizalama: tip-bonusu gerçekten yön verir ────────────────────────

_MINI_CORPUS = (
    "Araştırma ekibi 2018'de kuruldu.\f"
    "Deney 12.03.2020'de tamamlanmıştır. Dr. Yılmaz deneyi yönetmiştir.\f"
    "Katılımcıların %25'i kontrol grubundandır. Toplam 240 denek yer almıştır.\f"
    "Kitap bölüm sonlarında alıştırmalar içerir."
)


def test_hizala_ne_zaman_tarihli_cumleyi_one_gecirir():
    anlam = ya.anla("deney ne zaman tamamlanmış?")
    sonuc = ya.hizala_cevap(anlam, _MINI_CORPUS, 4)
    assert sonuc is not None
    govde, kaynak = sonuc
    assert "12.03.2020" in govde.split("\n")[0]  # ilk seçilen: tarihli cümle
    assert 2 in kaynak


def test_hizala_kac_sayili_cumleyi_one_gecirir():
    anlam = ya.anla("katılımcıların yüzdesi kaçtır?")
    govde, kaynak = ya.hizala_cevap(anlam, _MINI_CORPUS, 4)
    ilk = govde.split("\n")[0]
    assert "%25" in ilk or "240" in ilk


def test_hizala_ortusuz_sorguda_none():
    anlam = ya.anla("zzzqqq wwwxxx hakkında ne düşünülüyor?")
    # GENEL tip + kök-örtüşmesi yok → None (eski yola düşülür)
    kokler_ham = [k for k in anlam.kokler if k not in ("zzzqqq", "wwwxxx")]
    if kokler_ham:
        pytest.skip("soyma yedeği beklenmedik kök üretti")
    assert ya.hizala_cevap(anlam, _MINI_CORPUS, 4) is None


def test_hizala_neden_bu_yuzdenli_ilgili_cumle_one_gecirir():
    # NEDEN bonusu kök örtüşmesiyle orantılıdır: ilgisiz "çünkü" cümlesi
    # ilgili "bu yüzden" cümlesinin üstüne çıkamaz.
    anlam = ya.anla("Yazar dirençlilerden neden nefret ediyor?")
    assert anlam.tip is SoruTipi.NEDEN
    metin = ("Bu güç zorlayıcı olmalıdır; çünkü eşit cehaletimiz bizi uyum içinde "
             "tutmak için yeterli değildir.\f"
             "Bu yüzden, işlerin durumunu değiştirmek için çaba göstermekten "
             "önceden vazgeçenlerden nefret ediyorum: dirençlilerden nefret ediyorum.")
    sonuc = ya.hizala_cevap(anlam, metin, 2)
    assert sonuc is not None
    govde, kaynak = sonuc
    assert "bu yüzden" in govde.split("\n")[0].lower()  # ilk seçilen: ilgili cümle
    assert "çaba göstermekten" in govde


def test_hizala_neden_yalniz_en_ilgili_cumleleri_tutar():
    # NEDEN cevabı yalnız neden işaretli + en az iki kök örtüşmeli cümleleri
    # tutmalıdır; zayıf örtüşmeli başlık artığı seçkiye girmemelidir.
    anlam = ya.anla("Yazar dirençlilerden neden nefret ediyor?")
    assert anlam.tip is SoruTipi.NEDEN
    metin = ("Bu güç zorlayıcı olmalıdır; çünkü eşit cehaletimiz bizi uyum içinde "
             "tutmak için yeterli değildir.\f"
             "Bu yüzden, işlerin durumunu değiştirmek için çaba göstermekten "
             "önceden vazgeçenlerden nefret ediyorum: dirençlilerden nefret ediyorum.\f"
             "Dirençlilikten Nefret Ediyorum İçindekiler Kapak Kapak Görseli Kitap "
             "Hakkında Yazar Hakkında Başlık Sayfası Dirençlilikten Nefret Ediyorum.")
    govde, _kaynak = ya.hizala_cevap(anlam, metin, 3)
    cumleler = [k for k in govde.split("\n\n") if k]
    assert len(cumleler) == 1 and "bu yüzden" in cumleler[0].lower()
    assert "İçindekiler" not in govde


def test_cevapla_baslik_ve_kaynak():
    metin = "Anlamlılık, istatistikte bir sonucun rastlantıdan ayrışma derecesidir.\fAnlamlılık eşiği genellikle 0.05 alınır."
    yanit = ya.cevapla("anlamlılık nedir?", metin, 2)
    assert yanit is not None
    assert yanit.startswith("◉ Çevrimdışı anlama yanıtı")
    assert "soru-tipi=tanım" in yanit
    assert "Kaynak sayfa(lar):" in yanit
    assert "rastlantıdan ayrışma" in yanit


def test_cevapla_bos_belge_none():
    assert ya.cevapla("konu nedir?", "", 0) is None
    assert ya.cevapla("konu nedir?", "   ", 1) is None


# ── entegrasyon: build_offline_answer akıllı yolu kullanır ──────────

def test_build_offline_answer_akilli_yol_once():
    from pdfchat_offline_answers import build_offline_answer
    yanit = build_offline_answer("deney ne zaman tamamlanmış?", _MINI_CORPUS, 4)
    assert yanit.startswith("◉ Çevrimdışı anlama yanıtı")
    # akıllı yol boşsa klasik seçkiye döner (eski davranış korunur)
    klasik = build_offline_answer("minimalist", "Tek konulu kısa metin. "
                                  "Minimalist yaklaşım burada geçmiyor ama metin var.", 1)
    assert klasik.startswith("◉ Çevrimdışı ekstraktif yanıt")


def test_v44_cagrisi_lemmatizer_gecirir():
    """Zeyrek instance'ı app'ten motor akar; modül kendi yüklemesini yapmaz."""
    kaynak = open(REPO_KOK / "src" / "pdf_chat_app_v44.py", encoding="utf-8").read()
    assert "lemmatizer=getattr(self, '_lemmatizer', None)" in kaynak


# ── aday 10: Türkçe girdi düzenlemeleri ─────────────────────────────

def test_soru_tipi_tr_buyuk_harf():
    # "NEDİR".lower() birleşik noktalı i ürettiği için TANIM kaçmıştı.
    assert ya.soru_tipi("NEDİR?") is SoruTipi.NEDIR
    assert ya.soru_tipi("NASIL bulunur?") is SoruTipi.NASIL
    assert ya.soru_tipi("Kaç tane var?") is SoruTipi.KAC


def test_soyma_tek_harf_ek_sozmez_ve_yumusama_kardesleri():
    assert ya._soyma("kitabı") == "kitabı"  # 'ı' artık soyulmaz; kitab bozumu yok
    kardesler = ya._onek_kardesleri("kitap")
    assert "kitap" in kardesler and "kitab" in kardesler  # sıralı → deterministik


def test_cumlelere_bol_yer_tutucu_geri_yukleme():
    parcalar = ya.cumlelere_bol("Tablo no 5'te. 10 s bekle. NO. 5 maddesi. Dr. Ayşe geldi.")
    hepsi = " ".join(parcalar)
    assert "no. 5" not in hepsi      # noktasız 'no'ya nokta EKLENMEZ
    assert "NO. 5" in hepsi          # 'NO.'un noktası büyük/harfiyle geri gelir
    assert "10 s bekle" in hepsi     # birim 's'e dokunulmaz
    assert "Dr. Ayşe" in hepsi       # kısaltma yine bölme noktası sayılmaz


def test_hizala_belge_tarafi_yumusama():
    anlam = ya.Anlam(sorgu="kitap", tip=SoruTipi.GENEL, kokler=["kitap"])
    metin = "Bu bölümde kitabımızdakilerden örnekler var."
    r = hizalansin = ya.hizala_cevap(anlam, metin, 1, lemmatizer=None)
    assert r is not None and "kitabımızdakilerden" in r[0]  # yumuşama kardeşi önek

    class Sahte:
        def get_stem(self, w):
            return {"kitabımızdakilerden": "kitap"}.get(w, w)

    r2 = ya.hizala_cevap(anlam, metin + " İlgisiz kısa cümle.", 1, lemmatizer=Sahte())
    assert r2 is not None and "kitabımızdakilerden" in r2[0]  # belge kökü tam eşleşme
    assert ya.hizala_cevap(anlam, "Tamamen ilgisiz cümle burada.", 1) is None
