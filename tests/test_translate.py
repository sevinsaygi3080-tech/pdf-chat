"""Çevrimdışı sayfa çevirisi: pinli paketler, yerel motor, entegrasyon çapaları.

Ağ erişimi olan test YOKTUR: indirme simülasyonu sahte stream ile yapılır,
SHA-256 pinleri manifest üzerinden doğrulanır. Gerçek paketle uçtan uca
koşum isteğe bağlıdır (PDFCHAT_TRANSLATE_E2E=1; büyük indirme — CI dışı).
"""
from __future__ import annotations

import hashlib
import io
import os
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

import pdf_chat_app_v44 as app
import pdfchat_ayna as ayna_mod
import pdfchat_translate as tr

ROOT = Path(__file__).resolve().parent.parent


# ── Manifest pinline ───────────────────────────────────────────────

def test_manifest_pinline():
    assert set(tr.PAKETLER) == {"tr_en", "en_tr", "it_en", "en_it"}
    for cift, bilgi in tr.PAKETLER.items():
        assert bilgi["url"].startswith("https://argos-net.com/v1/translate-"), cift
        assert bilgi["url"].endswith(".argosmodel"), cift
        # 80-150 MB aralığı: pin sapması (yeniden paketleme) yakalanır
        assert 80_000_000 <= bilgi["boyut"] <= 150_000_000, cift
        assert len(bilgi["sha256"]) == 64
        int(bilgi["sha256"], 16)  # onaltılık
        k, h = bilgi["kaynak"], bilgi["hedef"]
        assert k != h and {k, h} <= {"tr", "en", "it"}, cift
        assert cift == f"{k}_{h}", cift


def test_gerekli_ciftler_dogrudan_ve_pivot():
    assert tr.gerekli_ciftler("en", "tr") == ["en_tr"]
    assert tr.gerekli_ciftler("tr", "en") == ["tr_en"]
    assert tr.gerekli_ciftler("en", "it") == ["en_it"]
    assert tr.gerekli_ciftler("it", "en") == ["it_en"]
    # doğrudan paket olmayan yönler İngilizce pivotu
    assert tr.gerekli_ciftler("it", "tr") == ["it_en", "en_tr"]
    assert tr.gerekli_ciftler("tr", "it") == ["tr_en", "en_it"]
    assert tr.gerekli_ciftler("tr", "tr") == []
    assert tr.gerekli_ciftler("de", "tr") == []  # desteklenmeyen kaynak
    assert tr.gerekli_ciftler("tr", "de") == []  # desteklenmeyen hedef


def test_dil_kodu_aliaslari():
    assert tr.dil_kodu("İngilizce") == "en"
    assert tr.dil_kodu("ingilizce") == "en"
    assert tr.dil_kodu("EN") == "en"
    assert tr.dil_kodu("Türkçe") == "tr"
    assert tr.dil_kodu("İtalyanca") == "it"
    assert tr.dil_kodu("Almanca") is None
    assert tr.dil_kodu("") is None
    assert tr.dil_kodu(None) is None


def test_metin_dili_tanima():
    assert tr.metin_dili(
        "Bu bölümde uygulamanın çevrimdışı çalışma biçimi anlatılmaktadır. "
        "Veriler taşınabilir klasörde saklanır ve uygulama açılışta yüklenir."
    ) == "tr"
    assert tr.metin_dili(
        "The offline translation runs completely on your computer without "
        "any Internet connection and the results are stored locally."
    ) == "en"
    assert tr.metin_dili(
        "La traduzione avviene completamente in locale, senza connessione "
        "perché i modelli sono installati nella cartella dell'applicazione."
    ) == "it"
    assert tr.metin_dili("kısa") is None
    assert tr.metin_dili("") is None


# ── Durum ve dizin (taşınabilir veri kuralı) ──────────────────────

def test_paket_durumu_kurulum_duzeni(tmp_path, monkeypatch):
    monkeypatch.setenv("PDFCHAT_SYSTEM_DIR", str(tmp_path))
    assert tr.paket_durumu("en_tr") == "yok"
    kok = tr.translate_kok()
    assert kok == Path(tmp_path) / "translate"
    d = kok / "en_tr"
    (d / "model").mkdir(parents=True)
    (d / "model" / "model.bin").write_bytes(b"x" * 16)
    (d / "sentencepiece.model").write_bytes(b"y" * 16)
    assert tr.paket_durumu("en_tr") == "yüklü"
    (d / "sentencepiece.model").unlink()
    assert tr.paket_durumu("en_tr") == "bozuk"
    (d / "sentencepiece.model").write_bytes(b"")
    assert tr.paket_durumu("en_tr") == "bozuk"


def test_durum_ozeti_indirme_yapmaz(tmp_path, monkeypatch):
    monkeypatch.setenv("PDFCHAT_SYSTEM_DIR", str(tmp_path))
    ozet = tr.durum_ozeti()
    assert ozet == {c: "yok" for c in tr.PAKETLER}


# ── Zip düzeni normalizasyonu (v1.0 düz / v1.5 iç içe) ────────────

def _zip_yaz(yol, uyeler):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for ad, icerik in uyeler.items():
            zf.writestr(ad, icerik)
    Path(yol).write_bytes(buf.getvalue())


def test_zip_kok_bul_her_iki_duzen():
    v15 = ["translate-tr_en-1_5/model/model.bin",
           "translate-tr_en-1_5/model/shared_vocabulary.txt",
           "translate-tr_en-1_5/sentencepiece.model",
           "translate-tr_en-1_5/stanza/tr/tokenize/imst.pt",
           "translate-tr_en-1_5/metadata.json"]
    assert tr._zip_kok_bul(v15) == "translate-tr_en-1_5"
    v10 = ["it_en/model/model.bin", "it_en/sentencepiece.model"]
    assert tr._zip_kok_bul(v10) == "it_en"
    with pytest.raises(tr.CeviriPaketiHata):
        tr._zip_kok_bul(["yanlis/dosya.txt"])


def test_paket_indir_sahte_stream_ile_tam_zincir(tmp_path, monkeypatch):
    """Sahte stream ile indirme→SHA→açma→kurulum zinciri (ağ yok).

    İkinci çağrı ağa hiç çıkmadan 'yüklü' döner (taşınabilir veri kuralı).
    """
    monkeypatch.setenv("PDFCHAT_SYSTEM_DIR", str(tmp_path))
    kok = tr.translate_kok()

    model_bin = b"M" * 4096
    spm = b"S" * 128
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("translate-en_tr-1_5/model/model.bin", model_bin)
        zf.writestr("translate-en_tr-1_5/model/shared_vocabulary.txt", "a b c")
        zf.writestr("translate-en_tr-1_5/sentencepiece.model", spm)
        zf.writestr("translate-en_tr-1_5/stanza/en/tokenize/ewt.pt", "stanza-atlansın")
        zf.writestr("translate-en_tr-1_5/metadata.json", "{}")
    dogru_icerik = buf.getvalue()
    sha = hashlib.sha256(dogru_icerik).hexdigest()

    class SahteRaw(io.BytesIO):
        def read(self, *a, **k):
            k.pop("decode_content", None)
            return super().read(*a)

    class SahteYanit:
        status_code = 200
        headers = {}

        def __init__(self, veri=b""):
            self.raw = SahteRaw(veri)

        def raise_for_status(self):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    # Manifesti geçici küçük pakete pinle (gerçek pinline dokunulmaz)
    bilgi = dict(tr.PAKETLER["en_tr"])
    bilgi.update(url="https://orn/translate-en_tr-1_5.argosmodel",
                 boyut=len(dogru_icerik), sha256=sha)
    monkeypatch.setitem(tr.PAKETLER, "en_tr", bilgi)

    cagri_sayisi = {"n": 0}

    def sahte_get(url, stream=False, timeout=None, headers=None, **kw):
        cagri_sayisi["n"] += 1
        assert url == bilgi["url"]  # birincil başarılıysa aynaya çıkmaz
        assert stream is True
        return SahteYanit(dogru_icerik)

    monkeypatch.setattr(ayna_mod, "requests", SimpleNamespace(get=sahte_get))

    ilerleme = []
    sonuc = tr.paket_indir("en_tr", progress=lambda y, t: ilerleme.append((y, t)))
    assert sonuc == "indirildi"
    assert cagri_sayisi["n"] == 1  # TEK istek
    assert ilerleme and ilerleme[-1][0] == ilerleme[-1][1]
    d = kok / "en_tr"
    assert (d / "model" / "model.bin").read_bytes() == model_bin
    assert (d / "sentencepiece.model").read_bytes() == spm
    assert not (d / "stanza").exists()  # stanza açılmaz (SpaCy kullanılıyor)
    assert not (d / "paket.argosmodel").exists()  # ham paket sızmaz
    kurulu_dosyalar = sorted(str(p.relative_to(d)) for p in d.rglob("*") if p.is_file())
    assert kurulu_dosyalar == [
        "metadata.json",
        "model/model.bin",
        "model/shared_vocabulary.txt",
        "sentencepiece.model",
    ], kurulu_dosyalar
    assert tr.paket_durumu("en_tr") == "yüklü"
    # kalıntı yok: staging ve geçici parça temizlenmiş olmalı
    kalanlar = [p.name for p in kok.iterdir()]
    assert kalanlar == ["en_tr"], kalanlar

    # ikinci çağrı: ağa çıkmadan 'yüklü'
    sonuc2 = tr.paket_indir("en_tr")
    assert sonuc2 == "yüklü"
    assert cagri_sayisi["n"] == 1


def test_paket_indir_dogrulanmis_onbellek_arsivini_kullanir(tmp_path, monkeypatch):
    monkeypatch.setenv("PDFCHAT_SYSTEM_DIR", str(tmp_path / "sistem"))
    model_bin = b"M" * 2048
    spm = b"S" * 64
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("translate-en_tr-1_5/model/model.bin", model_bin)
        zf.writestr("translate-en_tr-1_5/model/shared_vocabulary.txt", "a b")
        zf.writestr("translate-en_tr-1_5/sentencepiece.model", spm)
    icerik = buf.getvalue()
    onbellek = tmp_path / "onbellek"
    onbellek.mkdir()
    (onbellek / "en_tr.argosmodel").write_bytes(icerik)
    bilgi = dict(tr.PAKETLER["en_tr"])
    bilgi.update(url="https://orn/en_tr.argosmodel", boyut=len(icerik),
                 sha256=hashlib.sha256(icerik).hexdigest())
    monkeypatch.setitem(tr.PAKETLER, "en_tr", bilgi)

    def yasak(*args, **kwargs):
        raise AssertionError("doğrulanmış önbellek varken ağa çıkılmamalı")

    monkeypatch.setattr(ayna_mod, "requests", SimpleNamespace(get=yasak))
    assert tr.paket_indir("en_tr", onbellek=onbellek) == "indirildi"
    kurulu = tr.translate_kok() / "en_tr"
    assert (kurulu / "model" / "model.bin").read_bytes() == model_bin
    assert (kurulu / "sentencepiece.model").read_bytes() == spm


def test_paket_indir_bozuk_onbellek_arsivini_yeniler(tmp_path, monkeypatch):
    monkeypatch.setenv("PDFCHAT_SYSTEM_DIR", str(tmp_path / "sistem"))
    model_bin = b"M" * 2048
    spm = b"S" * 64
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("translate-en_tr-1_5/model/model.bin", model_bin)
        zf.writestr("translate-en_tr-1_5/sentencepiece.model", spm)
    icerik = buf.getvalue()
    onbellek = tmp_path / "onbellek"
    onbellek.mkdir()
    (onbellek / "en_tr.argosmodel").write_bytes(b"bozuk")
    bilgi = dict(tr.PAKETLER["en_tr"])
    bilgi.update(url="https://orn/en_tr.argosmodel", boyut=len(icerik),
                 sha256=hashlib.sha256(icerik).hexdigest())
    monkeypatch.setitem(tr.PAKETLER, "en_tr", bilgi)

    class SahteRaw(io.BytesIO):
        def read(self, *a, **k):
            k.pop("decode_content", None)
            return super().read(*a, **k)

    class SahteYanit:
        status_code = 200
        headers = {}

        def __init__(self):
            self.raw = SahteRaw(icerik)

        def raise_for_status(self):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(ayna_mod, "requests",
                        SimpleNamespace(get=lambda *a, **k: SahteYanit()))
    assert tr.paket_indir("en_tr", onbellek=onbellek) == "indirildi"
    assert (onbellek / "en_tr.argosmodel").read_bytes() == icerik
    assert (tr.translate_kok() / "en_tr" / "model" / "model.bin").read_bytes() == model_bin


def test_onbellek_symlink_arsivi_reddedilir(tmp_path):
    icerik = b"veri"
    gercek = tmp_path / "gercek.argosmodel"
    gercek.write_bytes(icerik)
    baglanti = tmp_path / "en_tr.argosmodel"
    baglanti.symlink_to(gercek)
    assert not tr._onbellek_arsivi_gecerli(
        baglanti, hashlib.sha256(icerik).hexdigest(), len(icerik))


def test_paket_indir_bozuk_eski_kurulusu_onarir(tmp_path, monkeypatch):
    """Hedefteki bozuk eski kuruluş sağlam yeni paketi reddettirmemeli.

    2026-11-09 koşum bulgusu: doğrulama hedef dizinden yapılıyordu; bozuk
    kalıntı varsa staging'deki sağlam paket 'eksik kaldı' hatasıyla düşüyor.
    Doğrulama staging'den yapılır ve kurulum bozuk eskiyi ezer.
    """
    monkeypatch.setenv("PDFCHAT_SYSTEM_DIR", str(tmp_path))
    kok = tr.translate_kok()
    # Bozuk eski kuruluş: sentencepiece.model var ama model.bin yok/boş
    bozuk = kok / "en_tr"
    (bozuk / "model").mkdir(parents=True)
    (bozuk / "sentencepiece.model").write_bytes(b"")
    (bozuk / "model" / "model.bin").write_bytes(b"")
    assert tr.paket_durumu("en_tr") == "bozuk"

    model_bin = b"M" * 2048
    spm = b"S" * 64
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("translate-en_tr-1_5/model/model.bin", model_bin)
        zf.writestr("translate-en_tr-1_5/sentencepiece.model", spm)
        zf.writestr("translate-en_tr-1_5/metadata.json", "{}")
    icerik = buf.getvalue()
    bilgi = dict(tr.PAKETLER["en_tr"])
    bilgi.update(url="https://orn/en_tr.argosmodel",
                 boyut=len(icerik), sha256=hashlib.sha256(icerik).hexdigest())
    monkeypatch.setitem(tr.PAKETLER, "en_tr", bilgi)

    class SahteRaw(io.BytesIO):
        def read(self, *a, **k):
            k.pop("decode_content", None)
            return super().read(*a)

    class SahteYanit:
        status_code = 200
        headers = {}

        def __init__(self):
            self.raw = SahteRaw(icerik)

        def raise_for_status(self):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(ayna_mod, "requests",
                        SimpleNamespace(get=lambda *a, **k: SahteYanit()))
    assert tr.paket_indir("en_tr") == "indirildi"
    assert tr.paket_durumu("en_tr") == "yüklü"
    assert (kok / "en_tr" / "model" / "model.bin").read_bytes() == model_bin
    assert not (kok / "en_tr" / "stanza").exists()
    kalanlar = sorted(p.name for p in kok.iterdir())
    assert kalanlar == ["en_tr"], kalanlar


@pytest.mark.slow
def test_paket_indir_sha_uyusmazligi_reddi(tmp_path, monkeypatch):
    monkeypatch.setenv("PDFCHAT_SYSTEM_DIR", str(tmp_path))
    bilgi = dict(tr.PAKETLER["it_en"])
    bilgi.update(url="https://orn/it_en.argosmodel", boyut=8, sha256="f" * 64)
    monkeypatch.setitem(tr.PAKETLER, "it_en", bilgi)

    class SahteYanit:
        status_code = 200
        headers = {}

        def __init__(self):
            class SahteRaw(io.BytesIO):
                def read(self, *a, **k):
                    k.pop("decode_content", None)
                    return super().read(*a)
            self.raw = SahteRaw(b"bozukveri")

        def raise_for_status(self):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    # Her kaynak (birincil + ayna) aynı bozuk akışı döndürsün:
    # pinli_indir boyut uyuşmazlığından tükenir; paket_indir CeviriPaketiHata
    # olarak sarmalar.
    monkeypatch.setattr(ayna_mod, "requests",
                        SimpleNamespace(get=lambda url, **k: SahteYanit()))
    with pytest.raises(tr.CeviriPaketiHata):
        tr.paket_indir("it_en")
    # kurulu dizin oluşmamalı; kalıntı staging temizlenmiş olmalı
    kok = tr.translate_kok()
    assert not (kok / "it_en").exists()
    assert not any(p.name.startswith(".it_en") for p in kok.iterdir())


def test_bilinmeyen_paket_reddi(tmp_path, monkeypatch):
    monkeypatch.setenv("PDFCHAT_SYSTEM_DIR", str(tmp_path))
    with pytest.raises(tr.CeviriPaketiHata):
        tr.paket_indir("xx_yy")


# ── v44 entegrasyon çapaları ──────────────────────────────────────

def test_yerel_cozumleyici_numarasiz_istekler():
    Y = app._parse_translation_request_yerel
    # numarasız: görüntüleyicide son gezinilen sayfa (aktif_sayfa)
    assert Y("sayfayı ingilizce çevir", 10, 3) == (3, 3, "İngilizce", None)
    # Türkçe İ bileşik noktası normalize edilir
    assert Y("sayfayı İngilizce'ye çevir", 10, 2)[2] == "İngilizce"
    assert Y("İtalyancaya çevir", 8, 5) == (5, 5, "İtalyanca", None)
    # dil yoksa Türkçe varsayılır
    assert Y("çevir", 9, 4) == (4, 4, "Türkçe", None)
    # iki dil adı: ilki kaynak, sonuncusu hedef
    assert Y("türkçeden ingilizceye çevir", 9, 4) == (4, 4, "İngilizce", "Türkçe")
    # numaralı istek yerel çözümleyiciye düşmez
    assert Y("çevir 12", 61, 1) is None
    assert Y("3-5 ingilizce çevir", 61, 1) is None
    # anahtar sözcük yoksa None
    assert Y("sayfayı oku", 9, 1) is None
    assert Y("", 9, 1) is None
    # sayfa sınırı kırpılır
    assert Y("çevir", 5, 99) == (5, 5, "Türkçe", None)


def test_anahtarli_numarali_istek_cozumleyici_degismedi():
    # mevcut çevrimiçi davranış korunur (regresyon çapası)
    assert app._parse_translation_request("çevir 12", 61) == (12, 12, "Türkçe")
    assert app._parse_translation_request("12. sayfayı türkçeye çevir", 61) == (12, 12, "Türkçe")
    assert app._parse_translation_request("3-5 ingilizce çevir", 61) == (3, 5, "İngilizce")


def test_v44_gonderim_yolu_yerel_motora_bagli():
    src = (ROOT / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    # anahtarsız numaralı istek artık reddedilmez, yerel motora gider
    assert "translation_request is not None and not _api_key_once" in src
    # numarasız istekler yerel çözümleyiciye düşer
    assert "_parse_translation_request_yerel(" in src
    # onaylı indirme akışı (sözlükten)
    from pdfchat_ui_text import METINLER
    viewer_src = (ROOT / "src" / "pdfchat_viewer_cevir_ui.py").read_text(encoding="utf-8")
    assert "ceviri_paket_onay_baslik" in viewer_src
    assert METINLER["ceviri_paket_onay_baslik"]["tr"] == "Çevrimdışı çeviri paketi"
    assert "data/system/translate/" in src
    # yerel işçi + aktif sayfa yardımcısı
    assert "def _start_local_translation_worker(" in src
    assert "def _viewer_aktif_sayfa(" in src
    assert 'name="local_translation_worker"' in src
    # görüntüleyici düğmesi ve penceresi (metin sözlükten)
    assert METINLER["tb_cevir"]["tr"] == "⊕ Çevir"
    assert '_ui_metin(_ui_dili(), "tb_cevir")' in src
    assert "_viewer_ceviri_penceresi(pdf_path, toplam_sayfa, page_entry)" in src
    # Git başarısında son sayfa kaydı
    assert 'self._last_viewer_page = hedef' in src


def test_preloader_ceviri_paketleri_durum_raporu(monkeypatch, tmp_path):
    """Preloader çeviri paketlerini yalnız RAPORLAR; indirme yapmaz."""
    monkeypatch.setenv("PDFCHAT_SYSTEM_DIR", str(tmp_path))
    pre = app.SystemDataPreloader()
    pre._check_translate_packages()
    assert pre.results["Çeviri paketleri (Argos)"].startswith("yok (isteğe bağlı")
    # sahte kurulum: durum 'yüklü (...)' olur
    d = Path(tmp_path) / "translate" / "tr_en"
    (d / "model").mkdir(parents=True)
    (d / "model" / "model.bin").write_bytes(b"x")
    (d / "sentencepiece.model").write_bytes(b"y")
    pre._check_translate_packages()
    assert pre.results["Çeviri paketleri (Argos)"] == "yüklü (tr_en)"


def test_preloader_ozetinde_istegeli_haric():
    src = (ROOT / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    # 'N/N hazır' sayacına çeviri paketleri girmez (GGUF gibi isteğe bağlı)
    assert 'if k not in ("GGUF model", "Çeviri paketleri (Argos)", "tiktoken blob")' in src
    assert "GGUF ve çeviri paketleri isteğe bağlı" in src


def test_requirements_ceviri_bagimliliklari():
    req = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    assert "ctranslate2>=4.5,<5" in req
    assert "sentencepiece>=0.2,<0.3" in req


def test_motor_eksik_pakette_anlasilir_hata(tmp_path, monkeypatch):
    monkeypatch.setenv("PDFCHAT_SYSTEM_DIR", str(tmp_path))
    motor = tr.YerelCeviri()
    try:
        with pytest.raises(tr.CeviriPaketiHata):
            motor.cevir("Bu sayfa Türkçe metin içerir. Çeviri yerel yapılır.", "en")
        # desteklenmeyen hedef dil
        with pytest.raises(tr.CeviriMotoruHata):
            motor.cevir("Some English text goes here. It should be long enough.", "de")
    finally:
        motor.kapat()


@pytest.mark.skipif(not os.environ.get("PDFCHAT_TRANSLATE_E2E"),
                    reason="gerçek paket indirmesi gerekir (PDFCHAT_TRANSLATE_E2E=1)")
@pytest.mark.slow
def test_gercek_paketle_uctan_uca(monkeypatch, tmp_path):
    """Uçtan uca: gerçek indirme + gerçek çeviri (yalnız açık koşumda)."""
    monkeypatch.setenv("PDFCHAT_SYSTEM_DIR", str(tmp_path))
    assert tr.paket_indir("tr_en") in ("indirildi", "yüklü")
    motor = tr.YerelCeviri()
    try:
        ceviri, yol = motor.cevir(
            "Bu bölümde uygulamanın çevrimdışı çalışma biçimi anlatılmaktadır.",
            "en", kaynak="tr")
        assert yol == "tr→en"
        assert len(ceviri) > 20
    finally:
        motor.kapat()


@pytest.mark.slow
def test_sayfa_metnini_dille_yaz_ceviri_istegi():
    """'sayfa N metnini ingilizce yaz' — çeviri fiili olmadan dil-hedefli yazım.

    2026-11-09 kullanıcı bildirimi: bu ifade tanınmıyor, çevrimdışı
    ekstraktif seçkiye (başka sayfalardan cümleler) düşüyordu.
    """
    A = app._TRANSLATION_LANGUAGE_ALIASES
    pozitif = [
        ("sayfa 55 metnini ingilizce yaz", (55, 55, A["ingilizce"])),
        ("55'in tamamını ingilizce yaz", (55, 55, A["ingilizce"])),
        ("sayfa 3-4 metnini ingilizce yaz", (3, 4, A["ingilizce"])),
        ("sayfa 55'i türkçeye çevir", (55, 55, A["türkçeye"])),
        ("12. sayfayı türkçeye çevir", (12, 12, A["türkçeye"])),
        ("3-5 ingilizce çevir", (3, 5, A["ingilizce"])),
    ]
    for s, beklenen in pozitif:
        assert app._parse_translation_request(s, 61) == beklenen, s
    # arama-benzeri/dilsiz istekler çeviri SANILMAZ:
    negatif = ["sayfa 5'teki ingilizce kelimeleri yaz",
               "sayfa 55 metnini yaz", "ingilizce yaz"]
    for s in negatif:
        assert app._parse_translation_request(s, 61) is None, s


# ── Serbest cümle çevirisi (2026-11-09: 'verilen ingilizce cümleyi
#    türkçeye çevir' istekleri ekstraktif seçkiye düşüyordu) ──

def test_serbest_ceviri_istegi_cozumleyici():
    P = app._parse_serbest_ceviri_istegi
    # son-tetik biçimi
    assert P('"The experiment was completed in March 2019." türkçeye çevir') == \
        ("The experiment was completed in March 2019.", "tr")
    assert P("The experiment was completed in March 2019. türkçeye çevir") == \
        ("The experiment was completed in March 2019.", "tr")
    assert P('The result is clear. türkçesini yaz') == ("The result is clear.", "tr")
    assert P('Hello world türkçeye çevir') == ("Hello world", "tr")
    # ikili nokta biçimi
    assert P('ingilizce cümleyi türkçeye çevir: The test passed.') == \
        ("The test passed.", "tr")
    assert P('bu metni ingilizceye çevir: Evet, kabul ediyorum.') == \
        ("Evet, kabul ediyorum.", "en")
    # cümle verilmemiş: (None, hedef) — çağıran sohbete yazım yolunu söyler
    assert P('verilen ingilizce cümleyi türkçeye çevir') == (None, "tr")
    assert P('şu cümleyi türkçeye çevir') == (None, "tr")
    # negatifler: sayfa/normal istekler yakalanmaz
    assert P("sayfa 3'ü türkçeye çevir") is None
    assert P('bu belge ne hakkında?') is None
    assert P('ingilizce yaz') is None
    assert P('hesapla: 12,5 * 3') is None
