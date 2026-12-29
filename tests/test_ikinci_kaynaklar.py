"""İkinci kaynak (Drive aynası) katmanı — pinler, fallback ve resume.

2026-11-09 işliği: tüm pinli indirme noktalarına (Argos 4 paket, Dockerfile
varlıkları, NLTK/tiktoken çalışma-anı yedeği, FastEmbed 5 dosyası) herkese
açık Drive kopyası eklendi. Her kaynak aynı SHA-256 piniyle doğrulanır:
kaynak değişimi içerik değişimi olamaz. Ayna yalnız YEDEK kaynaktır
(Drive'da herkese açık dosyada günlük indirme kotası vardır).
"""
from __future__ import annotations

import hashlib
import io
import sys
import zipfile

import pytest
from pathlib import Path
from types import SimpleNamespace

REPO_KOK = Path(__file__).resolve().parents[1]  # cwd-bağımsız repo kökü (aday 28)

import pdfchat_ayna as ayna_mod
import pdfchat_translate as tr

DRIVE_IDLERI = {
    "tr_en": "1y_a-EXD0M_BJBIClXNyYtfJfbKiAcX3D",
    "en_tr": "1zNdbuF8p6oiuMR9TP5nWbn8GwLVFsSZI",
    "it_en": "1Ftm64P7bEsHLSEGpPAeCA_-4SDzPWF-k",
    "en_it": "17nyR6xcPZqFWu1bqaDj0lIIrFyHkEVU-",
}


# ── Statik pin çapraz kontrolleri ──────────────────────────────────────

def test_argos_ayna_alanlari_drive_idleriyle_eslesir():
    for cift, drive_id in DRIVE_IDLERI.items():
        bilgi = tr.PAKETLER[cift]
        assert bilgi["ayna"] == (
            f"https://drive.usercontent.google.com/download?id={drive_id}"
            "&export=download&confirm=t"), cift
        assert bilgi["url"].startswith("https://argos-net.com/v1/"), cift


def test_dockerfile_ayna_satirlari_ve_pinler_degismedi():
    dockerfile = open(REPO_KOK / "Dockerfile", encoding="utf-8").read()
    # 4 ayna satırı (spaCy wheel, tiktoken, NLTK ×2) — tırnaklı URL şart
    # (& işareti kabukta arka plan işlecidir; tırnaksız URL derlemeyi bozar).
    for drive_id in ("1sfGGXH7wT9j3incBKODU1V46rGfNsvbB",  # spaCy wheel
                     "1hhl2eFpON08nYGOpSsAnIZlYxWwLjO5w",  # tiktoken
                     "1GtBkJSV3MVKUMDFDJDfPksClL93olHBX",  # punkt_tab
                     "1Gxg8SjfADUyS1BKDGH4Xsmzvg0WpkMll"):  # stopwords
        assert f'drive.usercontent.google.com/download?id={drive_id}&export=download&confirm=t' in dockerfile, drive_id
    assert dockerfile.count('drive.usercontent.google.com/download?') == 4
    # Birincil URL'ler yerinde (ayna ekleme = değiştirme değil)
    assert "github.com/explosion/spacy-models/releases/download/xx_sent_ud_sm-3.8.0" in dockerfile
    assert "openaipublic.blob.core.windows.net/encodings/cl100k_base.tiktoken" in dockerfile
    assert "packages/tokenizers/punkt_tab.zip" in dockerfile
    assert "packages/corpora/stopwords.zip" in dockerfile
    # Fallback çift işleci: her ayna birincilin düşüşüne bağlı
    assert dockerfile.count(" || curl -fsSL --retry 2 ") == 4


def test_nltk_ve_tiktoken_pinleri_dockerfile_ile_ayni():
    import pdfchat_models as models
    dockerfile = open(REPO_KOK / "Dockerfile", encoding="utf-8").read()
    punkt = models.NLTK_AYNA_ZIPLERI["punkt_tab"]
    stops = models.NLTK_AYNA_ZIPLERI["stopwords"]
    assert punkt["sha256"] in dockerfile and stops["sha256"] in dockerfile
    assert models.TIKTOKEN_SHA256 in dockerfile
    assert punkt["boyut"] == 4319076 and stops["boyut"] == 37733
    assert models.TIKTOKEN_BOYUT == 1681126
    # zip yolları data açım alanlarıyla tutarlı
    assert punkt["alt"] == "tokenizers" and stops["alt"] == "corpora"
    # birincil URL'ler ayna zincirinde ilk sırada
    assert punkt["kaynaklar"][0].endswith("tokenizers/punkt_tab.zip")
    assert stops["kaynaklar"][0].endswith("corpora/stopwords.zip")
    assert models.TIKTOKEN_KAYNAK_URL == \
        "https://openaipublic.blob.core.windows.net/encodings/cl100k_base.tiktoken"


def test_fastembed_script_ayna_idleri():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "install_fastembed_model", str(REPO_KOK / "scripts" / "install_fastembed_model.py"))
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    beklenen = {
        "config.json": "".join(("1OlVmCAUy2iq", "TxgznrOqfcS88c3LQXqPU")),
        "special_tokens_map.json": "".join(("1RybVy8m3TbM", "hnQUPCYpWXTrgS0bXoN9O")),
        "tokenizer_config.json": "".join(("1tvKSSDgVPvo", "I3-ck2lXKibAAU6EmEv3F")),
        "tokenizer.json": "".join(("1Xdr3dV3T3RT", "FTcvUxwwKuigLZ-WhRIT3")),
        "model_optimized.onnx": "".join(("1EQ4n2tQIGFi", "v97L3JCvSF_CAl39SYS_J")),
    }
    assert modul.MIRROR_IDS == beklenen
    assert modul.ayna_url("yok_boyle") is None
    for ad, did in beklenen.items():
        assert modul.ayna_url(ad) == (
            f"https://drive.usercontent.google.com/download?id={did}"
            "&export=download&confirm=t")
    # FILES'taki her dosyanın aynası var
    assert set(modul.MIRROR_IDS) == set(modul.FILES)


# ── pinli_indir davranış testleri (sahte ağ) ───────────────────────────

class SahteRaw(io.BytesIO):
    def read(self, *a, **k):
        k.pop("decode_content", None)
        return super().read(*a)


class SahteYanit:
    def __init__(self, veri=b"", status=200, basliklar=None):
        self.raw = SahteRaw(veri)
        self.status_code = status
        self.headers = basliklar or {}

    def raise_for_status(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _kur_sahte_ag(monkeypatch, davranis):
    """davranis(url, headers) -> SahteYanit | raises. Çağrı kaydı döner."""
    cagrilar = []

    def sahte_get(url, stream=False, timeout=None, headers=None, **kw):
        cagrilar.append((url, dict(headers or {})))
        return davranis(url, headers or {})

    monkeypatch.setattr(ayna_mod, "requests", SimpleNamespace(get=sahte_get))
    return cagrilar


def test_pinli_indir_birincil_duser_ayna_kurtarir(tmp_path, monkeypatch):
    icerik = b"ayna-icerigi" * 100
    sha = hashlib.sha256(icerik).hexdigest()
    hedef = tmp_path / "d" / "dosya.bin"

    def davranis(url, headers):
        if "birincil" in url:
            raise ayna_mod.RequestException("birincil düştü")
        return SahteYanit(icerik)

    cagrilar = _kur_sahte_ag(monkeypatch, davranis)
    sonuc = ayna_mod.pinli_indir(hedef, sha, len(icerik),
                                 ["https://birincil/xyz", "https://ayna/abc"])
    assert sonuc == "indirildi"
    assert hedef.read_bytes() == icerik
    # kaynak_denemesi=2: birincil iki kez denenir, sonra ayna kurtarır
    assert [c[0] for c in cagrilar] == ["https://birincil/xyz", "https://birincil/xyz",
                                        "https://ayna/abc"]


def test_pinli_indir_html_onay_sayfasi_atlanir(tmp_path, monkeypatch):
    icerik = b"gelistirici" * 50
    sha = hashlib.sha256(icerik).hexdigest()
    hedef = tmp_path / "dosya.bin"
    onay_sayfasi = b"<!DOCTYPE html><html><head><title>Google Drive</title></head><body>" + b"x" * 600

    def davranis(url, headers):
        if url.endswith("onay"):
            return SahteYanit(onay_sayfasi)
        return SahteYanit(icerik)

    _kur_sahte_ag(monkeypatch, davranis)
    sonuc = ayna_mod.pinli_indir(hedef, sha, len(icerik),
                                 ["https://ornek/onay", "https://ornek/temiz"])
    assert sonuc == "indirildi"
    assert hedef.read_bytes() == icerik


def test_pinli_indir_range_resume_kesik_akisi_tamamlar(tmp_path, monkeypatch):
    icerik = bytes(range(256)) * 40  # 10240 B
    yarisi = len(icerik) // 2
    sha = hashlib.sha256(icerik).hexdigest()
    hedef = tmp_path / "buyuk.bin"
    durum = {"istek": 0}

    def davranis(url, headers):
        durum["istek"] += 1
        rng = headers.get("Range")
        if durum["istek"] == 1:
            assert not rng  # ilk istek baştan
            return SahteYanit(icerik[:yarisi])  # akış ortada biter (220 MiB kesilmesi modeli)
        assert rng == f"bytes={yarisi}-", rng
        return SahteYanit(icerik[yarisi:], status=206,
                          basliklar={"Content-Range": f"bytes {yarisi}-{len(icerik)-1}/{len(icerik)}"})

    _kur_sahte_ag(monkeypatch, davranis)
    sonuc = ayna_mod.pinli_indir(hedef, sha, len(icerik), ["https://ornek/kesik"])
    assert sonuc == "indirildi"
    assert hedef.read_bytes() == icerik
    assert durum["istek"] == 2


def test_pinli_indir_tukenirse_aynahata_ve_kalinti_yok(tmp_path, monkeypatch):
    hedef = tmp_path / "d" / "dosya.bin"

    def davranis(url, headers):
        raise ayna_mod.RequestException("tüm kaynaklar kapalı")

    _kur_sahte_ag(monkeypatch, davranis)
    import pytest
    with pytest.raises(ayna_mod.AynaHata):
        ayna_mod.pinli_indir(hedef, "0" * 64, 100,
                             ["https://a/b", "https://c/d"], kaynak_denemesi=1)
    assert not hedef.exists()
    assert not (tmp_path / "d" / "dosya.bin.part").exists()


def test_pinli_indir_zaten_dogruysa_aga_cikmaz(tmp_path):
    icerik = b"cakil" * 20
    sha = hashlib.sha256(icerik).hexdigest()
    hedef = tmp_path / "var.bin"
    hedef.write_bytes(icerik)
    sonuc = ayna_mod.pinli_indir(hedef, sha, len(icerik), ["https://ornek/x"])
    assert sonuc == "yüklü"
    assert hedef.read_bytes() == icerik


# ── models.py ayna adımları ────────────────────────────────────────────

def test_nltk_aynadan_kopyala_zipi_acar(tmp_path, monkeypatch):
    import pdfchat_models as models

    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w") as zf:
        zf.writestr("punkt_tab/alternatif.txt", "pinli icerik")
    zip_bytes = tampon.getvalue()
    sha = hashlib.sha256(zip_bytes).hexdigest()

    bilgi = dict(models.NLTK_AYNA_ZIPLERI["punkt_tab"])
    bilgi.update(sha256=sha, boyut=len(zip_bytes))
    monkeypatch.setitem(models.NLTK_AYNA_ZIPLERI, "punkt_tab", bilgi)

    def sahte_pinli_indir(hedef, sha256, boyut, kaynaklar, **kw):
        assert kaynaklar[0].endswith("punkt_tab.zip")
        hedef.write_bytes(zip_bytes)

    monkeypatch.setattr(ayna_mod, "pinli_indir", sahte_pinli_indir)
    dest = tmp_path / "nltk_data"
    assert models._nltk_aynadan_kopyala("punkt_tab", dest) is True
    assert (dest / "tokenizers" / "punkt_tab" / "alternatif.txt").read_text() == "pinli icerik"
    assert models._nltk_aynadan_kopyala("bilinmeyen-paket", dest) is False


def test_ensure_tiktoken_blob_durumlari(tmp_path, monkeypatch):
    import pdfchat_models as models
    monkeypatch.setenv("PDFCHAT_SYSTEM_DIR", str(tmp_path))
    kok = tmp_path / "tiktoken_cache"

    # isteksiz: yalnız durum raporu, dosya oluşmaz
    rapor = models.ensure_tiktoken_blob(download=False)
    assert rapor.startswith("yok (isteğe bağlı") and not (kok / models.TIKTOKEN_BLOB).exists()

    # ayna zinciriyle indirildi
    blob = b"tiktoken-blob-icerigi" * 10
    sha = hashlib.sha256(blob).hexdigest()
    eski_sha, eski_boyut = models.TIKTOKEN_SHA256, models.TIKTOKEN_BOYUT
    models.TIKTOKEN_SHA256, models.TIKTOKEN_BOYUT = sha, len(blob)

    def sahte_pinli_indir(hedef, sha256, boyut, kaynaklar, **kw):
        assert kaynaklar[0] == models.TIKTOKEN_KAYNAK_URL
        assert "drive.usercontent.google.com" in kaynaklar[1]
        hedef.write_bytes(blob)

    monkeypatch.setattr(ayna_mod, "pinli_indir", sahte_pinli_indir)
    try:
        assert models.ensure_tiktoken_blob() == "indirildi"
        assert (kok / models.TIKTOKEN_BLOB).read_bytes() == blob
        assert models.ensure_tiktoken_blob() == "yüklü"  # ikinci çağrı ağa çıkmaz
    finally:
        models.TIKTOKEN_SHA256, models.TIKTOKEN_BOYUT = eski_sha, eski_boyut


# ── translate paket_indir ayna fallback ────────────────────────────────

def test_paket_indir_aynadan_kurtarir(tmp_path, monkeypatch):
    """Birincil kaynak düşerse paket Drive aynasından pinle kurulur."""
    monkeypatch.setenv("PDFCHAT_SYSTEM_DIR", str(tmp_path))
    model_bin = b"MODEL" * 4
    spm = b"SPM" * 4
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w") as zf:
        zf.writestr("translate-en_tr-1_5/metadata.json", "{}")
        zf.writestr("translate-en_tr-1_5/model/model.bin", model_bin)
        zf.writestr("translate-en_tr-1_5/model/shared_vocabulary.txt", "a b")
        zf.writestr("translate-en_tr-1_5/sentencepiece.model", spm)
        zf.writestr("translate-en_tr-1_5/stanza/olmamali.txt", "x")
    paket = tampon.getvalue()
    sha = hashlib.sha256(paket).hexdigest()

    bilgi = dict(tr.PAKETLER["en_tr"])
    bilgi.update(url="https://birincil/translate-en_tr-1_5.argosmodel",
                 ayna="https://ayna/translate-en_tr-1_5.argosmodel",
                 boyut=len(paket), sha256=sha)
    monkeypatch.setitem(tr.PAKETLER, "en_tr", bilgi)

    def davranis(url, headers):
        if "birincil" in url:
            raise ayna_mod.RequestException("birincil 504")
        return SahteYanit(paket)

    _kur_sahte_ag(monkeypatch, davranis)
    assert tr.paket_indir("en_tr") == "indirildi"
    d = tr.translate_kok() / "en_tr"
    assert (d / "model" / "model.bin").read_bytes() == model_bin
    assert tr.paket_durumu("en_tr") == "yüklü"
    # kalıntı yok (indirme parçası da dahil)
    kalanlar = [p.name for p in tr.translate_kok().iterdir()]
    assert kalanlar == ["en_tr"], kalanlar


# ── sohbet-yolu paket indirme (2026-11-09 bug düzeltmesi çapası) ───────

def test_sohbet_yolu_onayli_paketi_gercekten_indirir():
    """askyesno onayı alındıktan sonra eksik paket worker'da indirilmeli.

    Bug: _eksik listesi yalnız onay penceresinde kullanılıyor, worker'a
    geçilmiyordu; onaydan sonra çeviri 'paket yok' hatasıyla ölüyordu ve
    indirme hiç başlamıyordu.
    """
    kaynak = open(REPO_KOK / "src" / "pdf_chat_app_v44.py", encoding="utf-8").read()
    imza = kaynak.index("def _start_local_translation_worker(")
    sonraki = kaynak.index("\n    def ", imza)
    govde = kaynak[imza:sonraki]
    assert "indirilecek: list | None = None" in govde
    assert "_ceviri_paket_indir(cift)" in govde  # run() başında indirme döngüsü
    # çağrı noktası: onaylanan liste worker'a geçirilir
    cagri = kaynak.index("self._start_local_translation_worker(\n                    active")
    assert "indirilecek=_eksik" in kaynak[cagri:cagri + 200]


# ── numaralı-sayfa sohbet çevirisi (2026-11-09 tkapp bug çapası) ───────

def test_numarali_sayfa_cekimi_app_icinde_modul_yardimciligindan():
    """App sınıfı ChatEngine metoduna self. ile erişemez: metod App'te
    olmadığından tkinter __getattr__ zinciri tkapp'a düşer ve
    'AttributeError: _tkinter.tkapp object has no attribute
    extract_specific_page' ile çöker (kullanıcı logu 2026-11-09 06:59).
    Sayfa çekimi modül düzeyi _sayfa_metni_cek'ten yapılmalı."""
    kaynak = open(REPO_KOK / "src" / "pdf_chat_app_v44.py", encoding="utf-8").read()
    app_govde = kaynak[kaynak.index("class App(ctk.CTk):"):]
    assert "self.extract_specific_page" not in app_govde
    # tek gerçek yardımcı: tanım + ChatEngine delegasyonu + 2 App çağrısı
    assert kaynak.count("def _sayfa_metni_cek(") == 1
    assert kaynak.count("_sayfa_metni_cek(pdf_txt, tr_n)") == 2
    assert "return _sayfa_metni_cek(pdf_txt, page_number)" in kaynak


def test_sayfa_metni_cek_davranisi_chatengine_sozlesmesi():
    import pdf_chat_app_v44 as app_mod
    assert app_mod._sayfa_metni_cek("A\fB\fC", 2) == "B"
    assert app_mod._sayfa_metni_cek("A\fB\fC", 9) == ""          # sınır dışı
    assert app_mod._sayfa_metni_cek("tek parça", 1) == "tek parça"  # ayracsız
    coklu = "--- Sayfa 1 ---\nilk sayfa\n--- Sayfa 2 ---\nikinci sayfa"
    assert app_mod._sayfa_metni_cek(coklu, 2) == "ikinci sayfa"
    # ChatEngine metodu aynı yardımcıya delege: kimlik davranışı
    motor = app_mod.ChatEngine.__new__(app_mod.ChatEngine)  # __init__ ağır
    assert motor.extract_specific_page(coklu, 1) == "ilk sayfa"


def test_self_test_fitz_compat_once_cagirir():
    """Self-test zinciri ham `import fitz`'ten ÖNCE uyum katmanını uygular;
    aksi halde AppImage derleme loglarında deprecation uyarısı görünür."""
    betik = open(REPO_KOK / "scripts" / "appdir_builder.sh", encoding="utf-8").read()
    self_test = betik[betik.index("= --self-test"):]
    self_test = self_test[:self_test.index("\nfi")]
    once = "import pdfchat_fitz_compat; pdfchat_fitz_compat.uygula(); import tkinter, fitz"
    assert once in self_test
    assert self_test.index("pdfchat_fitz_compat.uygula()") < self_test.index("import tkinter, fitz")


# ── send-kilidi tek-sahiplik (2026-11-09 'release unlocked lock' çapası) ──

def test_isici_send_kilidi_tek_sahiplik():
    """Çeviri işçilerinde 'send' kilidini YALNIZ finish() bırakır.

    Bug: run() finally'si de finish() finally'si de release yapıyordu;
    ikinci salım 'release unlocked lock' RuntimeError'u günlüklüyordu
    (kullanıcı koşumu 2026-11-09 07:15:53). run() finally'si artık
    salım YAPMAZ; yalnız after() zamanlaması başarısız olursa (finish
    hiç koşmayacaksa) tek seferde bırakır."""
    kaynak = open(REPO_KOK / "src" / "pdf_chat_app_v44.py", encoding="utf-8").read()
    for isci, ad in (("translation_worker", "çevrimiçi"),
                     ("local_translation_worker", "yerel")):
        son = kaynak.index(f'name="{isci}"')
        baslangic = kaynak.rindex("def run() -> None:", 0, son)
        run_govde = kaynak[baslangic:son]
        # run() finally'si (varsa) salım YAPMAZ — tek sahip finish()'tir
        parcalar = run_govde.split("finally:")
        if len(parcalar) > 1:
            assert "lock_mgr.release(" not in parcalar[-1], ad
        # salım yalnız after() başarısızlık dalında, tam 1 kez
        assert run_govde.count("lock_mgr.release(") == 1, ad
        assert "except (RuntimeError, tk.TclError):" in run_govde, ad
        # aday-39/40 göçü sonrası kanonik biçim: işçi gövdesi Tk'ye doğrudan
        # dokunmaz, finish iscten_after köprüsünden ana-thread'e zamanlanır
        # (davranış aynı; eski 'self.after(0, finish)' pini güncellendi —
        # tam-katı yakaladı: zincir-6 faz-1, 2026-11-11).
        assert "iscten_after(self, 0, finish)" in run_govde, ad


def test_dockerfile_ve_selftest_ct2_duman_kapisi():
    """Motor bağımlılığı (ctranslate2+sentencepiece) derlemede zorunlu.

    2026-11-09 koşumu: paket indirildi ama imajda motor yoktu; hata mesajı
    'pip install' önerisiydi ve derleme bunu yakalamıyordu."""
    dockerfile = open(REPO_KOK / "Dockerfile", encoding="utf-8").read()
    assert 'python -c "import ctranslate2, sentencepiece"' in dockerfile
    betik = open(REPO_KOK / "scripts" / "appdir_builder.sh", encoding="utf-8").read()
    self_test = betik[betik.index("= --self-test"):]
    self_test = self_test[:self_test.index("\nfi")]
    assert "ctranslate2, sentencepiece" in self_test  # import zincirinde
    # pdf-chat.sh imaj yeniden-kullanım kontrolü de motoru sormalı:
    # aksi halde ct2'siz ESKİ imaj sessizce kullanılır ve duman-kapısı
    # hiç derlemeye girmez (2026-11-09: kullanıcı imajı bu durumdaydı).
    kabuk = open(REPO_KOK / "pdf-chat.sh", encoding="utf-8").read()
    assert kabuk.count("tiktoken, ctranslate2, sentencepiece,") == 2


def test_motor_hata_mesaji_gercek_hatayi_gosterir(monkeypatch, tmp_path):
    """ImportError maskelenmez: hangi modülün neden yüklenemediği mesajda."""
    import pdfchat_translate as tr
    monkeypatch.setenv("PDFCHAT_SYSTEM_DIR", str(tmp_path / "olmayan-deney-taşınabilir"))
    motor = tr.YerelCeviri()
    monkeypatch.setitem(sys.modules, "ctranslate2", None)  # import → ImportError
    with pytest.raises(tr.CeviriMotoruHata) as ei:
        motor._yukle("tr_en")
    assert "ctranslate2 yüklenemedi (" in str(ei.value)
    assert "None in sys.modules" in str(ei.value)  # gerçek sebep metinle taşınır
    assert "yeniden" in str(ei.value)  # imaj/AppImage yeniden üretim ipucu


def test_ceviri_yonu_kaynak_hedef_ayni_sessiz_noop_degil():
    """kaynak==hedefte açık bilgi verilir; motorun sessiz aynen-döndürmesi
    kullanıcıya 'çeviri işlemiyor' izlenimi veriyordu (2026-11-09)."""
    # aday-194: sabit-metin i18n sözlüğüne taşındı (aday-184 sınıfı) —
    # mesaj artık pdfchat_ui_text.py'de; uygulama-dosyası anahtar-referansı pinlenir.
    kaynak = open(REPO_KOK / "src" / "pdf_chat_app_v44.py", encoding="utf-8").read()
    sozluk = open(REPO_KOK / "src" / "pdfchat_ui_text.py", encoding="utf-8").read()
    assert "zaten hedef dilde görünüyor" in sozluk
    assert '"verilen_metin_zaten_hedef"' in kaynak
    assert '"sayfa_zaten_hedef_dil"' in kaynak
    assert kaynak.index('"verilen_metin_zaten_hedef"') < kaynak.index(
        "_ceviri_gerekli_ciftler(_kaynak_kod, _hedef_kod)")
