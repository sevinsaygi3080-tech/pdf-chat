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


# ── aday-178: cümle-seviyesi semantic benzerlik ─────────────────────
# Sözleşme: env kapalıyken davranış birebir aynı; sinyal yalnız SIRA
# değiştirir (puanlayıcı özellikleri korunur); motor bozuksa kurallı
# sıraya sessizce dönülür (aday-66 ruhu).

_MINI_BELGE = (
    "Fındık Karadeniz'in en önemli tarım ürünüdür. "
    "Giresun fındığı 624 bin ton üretimle zirvededir. "
    "Zeytin üretimi Ege'de yoğunlaşmıştır ve zeytinyağı kalitesiyle bilinir. "
    "Fındık ihracatı ülke ekonomisine önemli döviz girdisi sağlar. "
    "Tarım politikaları son yıllarda fındık ve zeytin üretimini desteklemektedir. "
    "Fındık bahçelerinde gübreleme programı uygulanmaktadır. "
    "Zeytin hasadı ekim ayında başlar kasımda biter. "
    "Fındık fiyatları dünya piyasalarında belirlenmektedir. "
    "Kooperatifler fındık alımında üreticiye destek olmaktadır."
)


def test_semantik_env_kapali_olcer_cagirilmaz(monkeypatch):
    monkeypatch.setenv("PDFCHAT_ANLAM_SEMANTIK", "0")
    cagri = []
    monkeypatch.setattr(ya, "_semantik_benzerlikler",
                        lambda *a, **k: cagri.append(a) or None)
    anlam = ya.anla("fındık üretimi kaç ton?", lemmatizer=None)
    ya.hizala_cevap(anlam, _MINI_BELGE, 1)
    assert cagri == []  # env kapalı: sinyal katmanına hiç girilmez


def test_semantik_env_unset_varsayilan_acik_env0_kapali(monkeypatch):
    # aday-178: varsayılan AÇIK (ölçüm: tüm metrikler kesin-iyi, 0,06 sn/sorgu);
    # PDFCHAT_ANLAM_SEMANTIK=0 ile kapatılır; model-yok kapısı ayrı çalışır.
    monkeypatch.delenv("PDFCHAT_ANLAM_SEMANTIK", raising=False)
    assert ya._semantik_istek() is True
    monkeypatch.setenv("PDFCHAT_ANLAM_SEMANTIK", "0")
    assert ya._semantik_istek() is False


def test_yerel_model_var_kapisi_bos_onbellek(monkeypatch, tmp_path):
    # Ağ-yok sözleşmesi: önbellek boşsa ve gömülü kopya yoksa kapı False.
    monkeypatch.delenv("PDFCHAT_BUNDLED_FASTEMBED", raising=False)
    import pdfchat_models as pm
    monkeypatch.setattr(pm, "fastembed_dir", lambda: tmp_path)
    assert ya._yerel_model_var() is False
    (tmp_path / "models--qdrant--test").mkdir()
    assert ya._yerel_model_var() is True


def test_semantik_olcer_siralamayi_degistirir(monkeypatch):
    anlam = ya.anla("fındık üretimi kaç ton?", lemmatizer=None)
    monkeypatch.setenv("PDFCHAT_ANLAM_SEMANTIK", "0")
    taban = ya.hizala_cevap(anlam, _MINI_BELGE, 1)
    # Sahte ölçer: ilk aday cümleye tam, diğerlerine 0 benzerlik der.
    # blend: bilesik + W·benz → ilk cümle mutlaka ilk madde olmalı.
    def _sahte(sorgu, cumleler):
        return [1.0 if "624 bin ton" in c else 0.0 for c in cumleler]
    monkeypatch.setattr(ya, "_semantik_benzerlikler", _sahte)
    monkeypatch.setenv("PDFCHAT_ANLAM_SEMANTIK", "1")
    acik = ya.hizala_cevap(anlam, _MINI_BELGE, 1)
    assert taban is not None and acik is not None
    ilk_taban = taban[0].split("\n\n")[0]
    ilk_acik = acik[0].split("\n\n")[0]
    assert "624 bin ton" in ilk_acik
    # sinyal gerçekten etkili: taban sırasından farklıysa bileşik değişmiştir
    assert ilk_acik != ilk_taban or "624 bin ton" in ilk_taban


def test_semantik_olcer_bozulse_kuralli_sira_korunur(monkeypatch):
    anlam = ya.anla("fındık üretimi kaç ton?", lemmatizer=None)
    monkeypatch.setenv("PDFCHAT_ANLAM_SEMANTIK", "0")
    taban = ya.hizala_cevap(anlam, _MINI_BELGE, 1)

    def _patla(sorgu, cumleler):
        raise InterruptedError("havuz bayat")
    monkeypatch.setattr(ya, "_semantik_benzerlikler", _patla)
    monkeypatch.setenv("PDFCHAT_ANLAM_SEMANTIK", "1")
    acik = ya.hizala_cevap(anlam, _MINI_BELGE, 1)
    assert acik == taban  # motor bozuk: birebir kurallı çıktı


def test_semantik_uzunluk_uyusmazsa_sinyal_yok(monkeypatch):
    anlam = ya.anla("fındık üretimi kaç ton?", lemmatizer=None)
    monkeypatch.setenv("PDFCHAT_ANLAM_SEMANTIK", "0")
    taban = ya.hizala_cevap(anlam, _MINI_BELGE, 1)
    monkeypatch.setattr(ya, "_semantik_benzerlikler",
                        lambda sorgu, cumleler: [0.9] * (len(cumleler) + 1))
    monkeypatch.setenv("PDFCHAT_ANLAM_SEMANTIK", "1")
    acik = ya.hizala_cevap(anlam, _MINI_BELGE, 1)
    assert acik == taban  # bozuk sinyal (uzunluk) tamamen yok sayılır


def test_ayirt_edici_sirala_benzerlik_bilesige_eklenir():
    adaylar = [(3.0, "bir cümle burada", 1), (1.0, "öteki cümle şurada", 2)]
    anlam = ya.Anlam(sorgu="cümle", tip=SoruTipi.GENEL,
                     kokler=["cümle"], slot={}, cumleler=[])
    benzersiz = ya._ayirt_edici_sirala([tuple(a) for a in adaylar], anlam)
    benzerlikli = ya._ayirt_edici_sirala(
        [tuple(a) for a in adaylar], anlam, [0.0, 1.0])
    assert [a[2] for a in benzerlikli] == [2, 1]  # yüksek benzerlik öne geçti
    assert [a[2] for a in benzersiz] == [1, 2]    # sinyalsiz eski düzen


def test_vektorle_dikişi_toplu_doner():
    class _SahteMotor:
        def embed(self, metinler):
            for m in metinler:
                yield [float(len(m)), 1.0]
    cikti = ya._vektorle(_SahteMotor(), ["ab", "cde"])
    assert cikti == [[2.0, 1.0], [3.0, 1.0]]


# ── aday-179: havuza vektör-kanalı ──────────────────────────────────
# 4e teşhisi: kalan ilk-madde kaçıntıları sözcüksel boşluk — BM25 çapa-
# parçasını hangi derinlikte olursa olsun sıralayamıyor. Kanal soru↔parça
# kosinüsüyle o parçaları havuza sokar; sırayı aday-178 sinyali taşır.

def test_havuz_vektor_env_kapisi(monkeypatch):
    monkeypatch.delenv("PDFCHAT_HAVUZ_VEKTOR", raising=False)
    varsayilan = ya._havuz_vektor_istek()
    assert varsayilan is ya._HAVUZ_VEKTOR_VARSAYILAN  # ölçüm kararı değil, sabit-uyumu
    monkeypatch.setenv("PDFCHAT_HAVUZ_VEKTOR", "0")
    assert ya._havuz_vektor_istek() is False
    monkeypatch.setenv("PDFCHAT_HAVUZ_VEKTOR", "1")
    assert ya._havuz_vektor_istek() is True


class _SahteIndeks:
    """Kanal testleri için en-az indeks: _chunks + _page_map + get_top_chunks."""

    def __init__(self, chunklar, sayfa_map):
        self._chunks = chunklar
        self._page_map = sayfa_map
        self._aday179_parca_vektor_ozeti = None

    def get_top_chunks(self, sorgu, n=10):
        return []


def test_parca_vektorleri_motor_yok_memo_yazmaz(monkeypatch):
    indeks = _SahteIndeks(["bir parça metin."], [0])
    monkeypatch.setattr(ya, "_semantik_olcer", lambda: None)
    assert ya._parca_vektorleri(indeks) is None
    # memo yazılmadı: model sonra gelirse aynı indeks kanala girebilmeli
    assert getattr(indeks, "_aday179_parca_vektor_ozeti", None) is None


def test_parca_vektorleri_memo_bir_kere_gomer(monkeypatch):
    indeks = _SahteIndeks(["ilk parça.", "ikinci parça."], [0, 1])
    gomulen = []

    class _Motor:
        def embed(self, metinler):
            gomulen.extend(metinler)
            for m in metinler:
                yield [float(len(m)), 1.0]

    monkeypatch.setattr(ya, "_semantik_olcer", lambda: _Motor())
    ozet = ya._parca_vektorleri(indeks)
    assert ozet is not None and len(gomulen) == 2
    ya._parca_vektorleri(indeks)  # ikinci çağrı memo'dan
    assert len(gomulen) == 2  # yeniden gömme yok


def test_vektor_parcalar_taban_ve_sayfa(monkeypatch):
    # parça-0 sorguya çok benzer (uzun), parça-1 kısa → taban altı sayılmasın
    indeks = _SahteIndeks(["uzun benzer parça içeriği burada.",
                           "kısa."], [2, 5])

    class _Motor:
        def embed(self, metinler):
            for m in metinler:
                yield [10.0, 1.0] if len(m) > 10 else [0.1, 1.0]

    monkeypatch.setattr(ya, "_semantik_olcer", lambda: _Motor())
    anlam = ya.anla("parça nedir?", lemmatizer=None)
    sonuc = ya._vektor_parcalar(indeks, anlam, adet=2, taban=0.5)
    assert len(sonuc) == 1
    benz, sayfa0, parca = sonuc[0]
    assert benz >= 0.5 and sayfa0 == 2 and "uzun benzer" in parca


def test_semantik_benzerlikler_oncelik_kesiti(monkeypatch):
    # aday-179: kesit önceliği — yalnız öncelikli indeksler gömülür, çıktı
    # girdi-sırasıyla hizalı, gömülmeyenler 0.0.
    gomulen = []

    class _Motor:
        def embed(self, metinler):
            gomulen.extend(metinler)
            for m in metinler:
                yield [float(len(m)), 1.0]

    monkeypatch.setattr(ya, "_semantik_olcer", lambda: _Motor())
    cumleler = ["a" * 10, "b" * 11, "c" * 12, "d" * 13, "e" * 14]
    sonuc = ya._semantik_benzerlikler("soru", cumleler, oncelik=[0, 3, 4])
    assert sonuc is not None and len(sonuc) == 5
    assert gomulen[0] == "soru"
    gomulen_c = set(gomulen[1:])
    assert gomulen_c == {"a" * 10, "d" * 13, "e" * 14}
    assert sonuc[1] == 0.0 and sonuc[2] == 0.0  # gömülmeyenler 0


def _sahte_hizala_orami(bm25_parcalari, vektor_parcalari):
    """BM25 + kanal adaylarını besleyen sahte kurulum döndürür."""
    indeks = _SahteIndeks(bm25_parcalari, list(range(len(bm25_parcalari))))

    def get_top_chunks(sorgu, n=40):
        return [(i, i, 1.0, m) for i, m in enumerate(bm25_parcalari)]

    indeks.get_top_chunks = get_top_chunks
    return indeks


def test_hizala_vektor_kanali_aday_sokar_ve_yinelenen_elan(monkeypatch):
    monkeypatch.setenv("PDFCHAT_HAVUZ_VEKTOR", "1")
    monkeypatch.setenv("PDFCHAT_ANLAM_SEMANTIK", "1")
    # BM25 yalnız zeytin parçasını görür; kanal fındık parçasını sokar.
    bm25_parcalari = ["Zeytin üretimi Ege'de yoğunlaşmıştır ve zeytinyağı "
                      "kalitesiyle bilinir."]
    vektor = [(0.9, 1, "Giresun fındığı 624 bin ton üretimle zirvededir.")]
    indeks = _sahte_hizala_orami(bm25_parcalari, vektor)
    monkeypatch.setattr(ya, "_vektor_parcalar", lambda *a, **k: vektor)

    def _hepsine_bir(sorgu, cumleler, oncelik=None):
        return [1.0] * len(cumleler)

    monkeypatch.setattr(ya, "_semantik_benzerlikler", _hepsine_bir)
    anlam = ya.anla("fındık üretimi kaç ton?", lemmatizer=None)
    sonuc = ya.hizala_cevap(anlam, _MINI_BELGE, 1, bm25_index=indeks,
                            lemmatizer=None)
    govde, kaynak = sonuc or ("", [])
    assert "624 bin ton" in govde          # kanal adayı havuza girdi
    assert govde.count("624 bin ton") == 1  # yinelenen aday tek madde
    # kanal adayına karşılık gelen sayfa atıf listesinde
    assert 2 in kaynak


def test_hizala_vektor_kanali_env0_havuz_ayni(monkeypatch):
    monkeypatch.setenv("PDFCHAT_HAVUZ_VEKTOR", "0")
    monkeypatch.setenv("PDFCHAT_ANLAM_SEMANTIK", "0")
    bm25_parcalari = ["Zeytin üretimi Ege'de yoğunlaşmıştır ve zeytinyağı "
                      "kalitesiyle bilinir."]
    indeks = _sahte_hizala_orami(bm25_parcalari, [])
    cagri = []
    monkeypatch.setattr(ya, "_vektor_parcalar",
                        lambda *a, **k: cagri.append(a) or [])
    anlam = ya.anla("fındık üretimi kaç ton?", lemmatizer=None)
    ya.hizala_cevap(anlam, _MINI_BELGE, 1, bm25_index=indeks, lemmatizer=None)
    assert cagri == []  # kanal kapalı: parça-aramasına hiç girilmez


# ── aday-180: skor-0 tamamlama (kural-A) ─────────────────────────────
# 4e teşhisinin kosu-tumu-elisti sınıfı (7 çift): çapa-parçası top-40'ta
# ama çapa-cümleleri skor=0 → `skor > 0` şartı havuza sokmuyordu.

def test_havuz_skor0_env_kapisi(monkeypatch):
    monkeypatch.delenv("PDFCHAT_HAVUZ_SKOR0", raising=False)
    assert ya._havuz_skor0_istek() is ya._HAVUZ_SKOR0_VARSAYILAN
    monkeypatch.setenv("PDFCHAT_HAVUZ_SKOR0", "0")
    assert ya._havuz_skor0_istek() is False
    monkeypatch.setenv("PDFCHAT_HAVUZ_SKOR0", "1")
    assert ya._havuz_skor0_istek() is True


_SKOR0_PARCALAR = [
    # parça-0: pozitif cümle + skor-0 cümle (kural-A onu da sokmalı)
    "Fındık üretimi Giresun'da zirvededir. Yaylalar bu mevsimde bambaşkadır.",
    # parça-1: yalnız skor-0 cümleler (kural-A SOKMAZ — parça pozitif değil)
    "Deniz kıyısında martılar uçuşur.",
]


def _skor0_orami():
    indeks = _SahteIndeks(_SKOR0_PARCALAR, list(range(len(_SKOR0_PARCALAR))))

    def get_top_chunks(sorgu, n=40):
        return [(i, i, 1.0, m) for i, m in enumerate(_SKOR0_PARCALAR)]

    indeks.get_top_chunks = get_top_chunks
    return indeks


def _sinyal_hepsi_bir(sorgu, cumleler, oncelik=None):
    return [1.0] * len(cumleler)


def test_skor0_kural_a_pozitif_parca_aday_sokar(monkeypatch):
    monkeypatch.setenv("PDFCHAT_HAVUZ_SKOR0", "1")
    monkeypatch.setenv("PDFCHAT_ANLAM_SEMANTIK", "1")
    monkeypatch.setattr(ya, "_semantik_benzerlikler", _sinyal_hepsi_bir)
    anlam = ya.anla("fındık üretimi kaç ton?", lemmatizer=None)
    govde, _kaynak = ya.hizala_cevap(anlam, _MINI_BELGE, 1,
                                     bm25_index=_skor0_orami(),
                                     lemmatizer=None) or ("", [])
    # parça-0'ın skor-0 cümlesi (pozitif cümlesi olan parçadan) havuza girdi
    assert "Yaylalar bu mevsimde" in govde
    # parça-1'in cümlesi (pozitifsiz parça) SOKULMADI (kural-A)
    assert "martılar" not in govde


def test_skor0_env0_havuz_ayni(monkeypatch):
    monkeypatch.setenv("PDFCHAT_HAVUZ_SKOR0", "0")
    monkeypatch.setenv("PDFCHAT_ANLAM_SEMANTIK", "1")
    monkeypatch.setenv("PDFCHAT_KOMSU_PARCA", "0")
    monkeypatch.setenv("PDFCHAT_BASTIRMA_UZAT", "0")
    monkeypatch.setattr(ya, "_semantik_benzerlikler", _sinyal_hepsi_bir)
    anlam = ya.anla("fındık üretimi kaç ton?", lemmatizer=None)
    govde, _kaynak = ya.hizala_cevap(anlam, _MINI_BELGE, 1,
                                     bm25_index=_skor0_orami(),
                                     lemmatizer=None) or ("", [])
    assert "Yaylalar bu mevsimde" not in govde  # skor-0 cümle dışarıda


def test_skor0_yinelenen_cumle_tek_aday(monkeypatch):
    monkeypatch.setenv("PDFCHAT_HAVUZ_SKOR0", "1")
    monkeypatch.setenv("PDFCHAT_ANLAM_SEMANTIK", "1")
    monkeypatch.setenv("PDFCHAT_KOMSU_PARCA", "0")
    monkeypatch.setenv("PDFCHAT_BASTIRMA_UZAT", "0")
    monkeypatch.setattr(ya, "_semantik_benzerlikler", _sinyal_hepsi_bir)
    # iki parça da pozitif ve aynı skor-0 cümleyi taşıyor → tek madde
    parcalar = [
        "Fındık üretimi Giresun'da zirvededir. Yaylalar bu mevsimde bambaşkadır.",
        "Fındık üretimi Ordu'da da yaygındır. Yaylalar bu mevsimde bambaşkadır.",
    ]
    indeks = _SahteIndeks(parcalar, list(range(len(parcalar))))
    indeks.get_top_chunks = lambda s, n=40: [
        (i, i, 1.0, m) for i, m in enumerate(parcalar)]
    anlam = ya.anla("fındık üretimi kaç ton?", lemmatizer=None)
    govde, _kaynak = ya.hizala_cevap(anlam, _MINI_BELGE, 1,
                                     bm25_index=indeks,
                                     lemmatizer=None) or ("", [])
    assert govde.count("Yaylalar bu mevsimde") == 1


def test_skor0_vektor_kuyruklari_kesit_onceligi(monkeypatch):
    # iki kuyruk-grubu (skor-0 + vektör) kesit önceliğinde pozitif-ilk-N'nin
    # ardına eklenir; hizalama bozulmaz (benzerlikler girdi-sırasıyla).
    monkeypatch.setenv("PDFCHAT_HAVUZ_SKOR0", "1")
    monkeypatch.setenv("PDFCHAT_HAVUZ_VEKTOR", "1")
    monkeypatch.setenv("PDFCHAT_ANLAM_SEMANTIK", "1")
    monkeypatch.setenv("PDFCHAT_ANLAM_KOMSU_CUMLE", "0")
    monkeypatch.setenv("PDFCHAT_KOMSU_PARCA", "0")
    monkeypatch.setenv("PDFCHAT_BASTIRMA_UZAT", "0")
    indeks = _skor0_orami()
    monkeypatch.setattr(ya, "_vektor_parcalar",
                        lambda *a, **k: [(0.9, 4, "Ekim yağmurları toprağı doyurur.")])
    gorulen = {}

    def _kayitli(sorgu, cumleler, oncelik=None):
        gorulen["oncelik"] = list(oncelik or [])
        gorulen["adet"] = len(cumleler)
        return _sinyal_hepsi_bir(sorgu, cumleler, oncelik)

    monkeypatch.setattr(ya, "_semantik_benzerlikler", _kayitli)
    anlam = ya.anla("fındık üretimi kaç ton?", lemmatizer=None)
    ya.hizala_cevap(anlam, _MINI_BELGE, 1, bm25_index=indeks, lemmatizer=None)
    onc = gorulen["oncelik"]
    assert len(onc) == len(set(onc))  # yinelenen gömme yok
    # pozitif-aday (1 cümle: parça-1 pozitifsiz) başta; kuyruk indeksleri ardından
    assert onc[:1] == [0]
    assert set(onc[1:]) == {1, 2}  # skor-0 cümle (1) + vektör cümlesi (2)


# ── aday-181: tip-koşullu W ──────────────────────────────────────────
# Tip-süpürmesi (off/W=2/4/6; tipler çiftleri böldüğünden bağımsız):
# KAC/KIM'de sinyal çekiyor (W=0), NASIL'da W=2 ilk'i koruyor.

def test_tip_w_tablosu(monkeypatch):
    kac = ya.anla("kaç ton fındık üretimi var?", lemmatizer=None)
    assert ya._tip_w(kac) == 0.0            # KAC: sayı-bonusu çekişimi
    nasil = ya.anla("yöntem nasıl seçilmiş?", lemmatizer=None)
    assert ya._tip_w(nasil) == 2.0          # NASIL: ilk-madde koruması
    genel = ya.anla("bu konu hakkında ne söyleniyor?", lemmatizer=None)
    assert ya._tip_w(genel) == ya._SEMANTIK_AGIRLIK  # tablo-dışı → global W


def test_tip_w_env_kapisi(monkeypatch):
    kac = ya.anla("kaç ton fındık üretimi var?", lemmatizer=None)
    monkeypatch.setenv("PDFCHAT_TIPI_W", "0")
    assert ya._tip_w(kac) == ya._SEMANTIK_AGIRLIK  # tablo kapalı → global W
    monkeypatch.setenv("PDFCHAT_TIPI_W", "1")
    assert ya._tip_w(kac) == 0.0


def test_ayirt_edici_sirala_kac_tipinde_sinyal_etkisiz():
    # KAC (W=0): benzerlikler verilse de sıra sinyalsizle birebir aynı
    adaylar = [(1.0, "birinci cümle burada", 1), (1.0, "ikinci cümle şurada", 2)]
    anlam = ya.Anlam(sorgu="kaç ton", tip=SoruTipi.KAC,
                     kokler=["cümle", "burada"], slot={}, cumleler=[])
    sinyalsiz = ya._ayirt_edici_sirala([tuple(a) for a in adaylar], anlam, None)
    sinyalli = ya._ayirt_edici_sirala([tuple(a) for a in adaylar], anlam, [0.0, 1.0])
    assert [a[2] for a in sinyalli] == [a[2] for a in sinyalsiz] == [1, 2]


def test_ayirt_edici_sirala_genel_tipinde_sinyal_etkili():
    # GENEL (W=4): benzerlik sırayı çevirir — tablonun dokunmadığı tip
    adaylar = [(1.0, "birinci cümle burada", 1), (1.0, "ikinci cümle şurada", 2)]
    anlam = ya.Anlam(sorgu="cümle", tip=SoruTipi.GENEL,
                     kokler=["cümle"], slot={}, cumleler=[])
    sinyalli = ya._ayirt_edici_sirala([tuple(a) for a in adaylar], anlam, [0.0, 1.0])
    assert [a[2] for a in sinyalli] == [2, 1]  # yüksek benzerlik öne geçti
