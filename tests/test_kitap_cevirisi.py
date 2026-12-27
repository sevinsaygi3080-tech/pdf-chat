"""Kitap Çevir — harita-indirgeme çeviri motoru testleri (ağsız)."""
from __future__ import annotations

import sys
import threading
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import pdfchat_kitap_cevirisi as k  # noqa: E402


def _uzun_metin(paragraf=12) -> str:
    govde = ("Bu kitap İngilizce yazılmış bir hikâyedir. Cümleler çevrilmek içindir! "
             "Üçüncü cümle burada biter. ") * 6
    return "\n\n".join(f"Paragraf {i + 1}.\n{govde}" for i in range(paragraf))


def test_parcalama_metni_kaybetmez_ve_baglam_tasir():
    metin = _uzun_metin()
    parcalar = k.metni_parcala(metin, chunk_tokens=200, context_chars=80)
    assert len(parcalar) > 1
    assert "".join("".join(p["source"].split()) for p in parcalar) == "".join(metin.split())
    assert all(p["context"] == "" for p in parcalar[:1])
    assert parcalar[1]["context"]
    assert parcalar[1]["context"] in parcalar[0]["source"]
    assert [p["id"] for p in parcalar] == list(range(len(parcalar)))


def test_parcalar_tek_sinir_altinda_kalir():
    metin = ("Kelime " * 500) + ". Son cümle."
    parcalar = k.metni_parcala(metin, chunk_tokens=100)
    assert all(len(p["source"]) <= 100 * k.CHARS_PER_TOKEN for p in parcalar)


def test_glossary_ayristirma_ve_istem():
    sozluk = k.parse_glossary("cat = kedi\n# yorum\ndog: köpek\nfox -> tilki\nboş")
    assert sozluk == {"cat": "kedi", "dog": "köpek", "fox": "tilki"}
    parca = {"source": "The cat.", "context": "A dog ran."}
    sistem, mesajlar = k.build_messages(parca, "English", "Turkish", sozluk, "edebi")
    assert "Turkish" in sistem and "English" in sistem
    assert "cat = kedi" in sistem and "edebi" in sistem
    assert "A dog ran." in mesajlar[0]["content"]
    assert "Translate only the following text" in mesajlar[0]["content"]


def test_ceviri_dogrulama():
    assert k.ceviriyi_dogrula("Hello world", "Merhaba dünya") == (True, "")
    assert k.ceviriyi_dogrula("Hello world", "   ")[0] is False
    assert k.ceviriyi_dogrula("Hello world", "a")[0] is False
    assert k.ceviriyi_dogrula("a", "çok " * 50)[0] is False


def test_is_kaydi_ve_devam_edebilirlik(tmp_path):
    metin = _uzun_metin(4)
    jd, proje, parcalar = k.yeni_is(
        tmp_path, "kitap.pdf", metin, source_lang="English", target_lang="Turkish",
        provider="particle", model="particle-1", chunk_tokens=200)
    assert jd.is_dir() and (jd / "chunks.jsonl").exists()
    p2, ch2 = k.isi_yukle(jd)
    assert p2["source_name"] == "kitap.pdf" and len(ch2) == len(parcalar)
    sha = k._metin_ozeti(metin)
    assert k.devam_edilebilir_is(tmp_path, kaynak_sha256=sha, target_lang="Turkish",
                                 provider="particle", model="particle-1") == jd
    assert k.devam_edilebilir_is(tmp_path, kaynak_sha256=sha, target_lang="Turkish",
                                 provider="groq", model="x") is None


def _fake_ceviri(kayitlar: list[dict], hata_id: set[int] | None = None):
    def _fn(sistem: str, mesajlar: list[dict[str, str]], max_completion: int) -> str:
        icerik = mesajlar[0]["content"]
        kaynak = icerik.split("Translate only the following text:\n\n")[-1]
        kayitlar.append({"kaynak": kaynak, "max": max_completion, "sistem": sistem})
        if hata_id and len(kayitlar) in hata_id:
            raise RuntimeError("geçici hata")
        adet = max(1, len(kaynak.split()))
        return " ".join(f"k{i}" for i in range(1, adet + 1))
    return _fn


def test_harita_asamasi_tamamlanir_ve_cikti_yazilir(tmp_path):
    metin = _uzun_metin(3)
    jd, _, parcalar = k.yeni_is(
        tmp_path, "kitap.pdf", metin, source_lang="English", target_lang="Turkish",
        provider="particle", model="particle-1", chunk_tokens=200)
    olaylar = []
    kayitlar = []
    ozet = k.parcalari_cevir(jd, _fake_ceviri(kayitlar), on_event=olaylar.append,
                             max_workers=2)
    assert ozet["status"] == "complete"
    assert ozet["done"] == ozet["total"] == len(parcalar)
    assert len(kayitlar) == len(parcalar)
    assert any(o["tip"] == k.OZET_TIP_CEVIRI for o in olaylar)
    proje, parcalar2 = k.isi_yukle(jd)
    assert proje["status"] == "complete"
    assert all(p["status"] == "done" and p["translated"] for p in parcalar2)
    cikti = k.cikti_yaz(jd)
    assert Path(cikti["md"]).exists() and Path(cikti["bilingual"]).exists()
    assert "Parça" in Path(cikti["bilingual"]).read_text(encoding="utf-8")
    assert len(k.birlestir(parcalar2)) > 0


def test_basarisiz_parca_yeniden_dene_ve_devam(tmp_path):
    metin = _uzun_metin(3)
    jd, _, parcalar = k.yeni_is(
        tmp_path, "kitap.pdf", metin, source_lang="English", target_lang="Turkish",
        provider="particle", model="particle-1", chunk_tokens=200)
    assert len(parcalar) >= 2
    hatali = {1, 2}  # ilk parçanın iki denemesi de başarısız
    ozet = k.parcalari_cevir(jd, _fake_ceviri([], hata_id=hatali), max_workers=1)
    assert ozet["failed"] == 1
    proje, _ = k.isi_yukle(jd)
    assert proje["status"] == "partial"
    assert k.parcalari_yeniden_dene(jd) == 1
    kayitlar = []
    ozet2 = k.parcalari_cevir(jd, _fake_ceviri(kayitlar), max_workers=1)
    assert ozet2["status"] == "complete"
    assert len(kayitlar) == 1  # tamamlanmış parçalar yeniden istenmedi
    assert k.devam_edilebilir_is(
        tmp_path, kaynak_sha256=k._metin_ozeti(metin), target_lang="Turkish",
        provider="particle", model="particle-1") is None


def test_fatal_hata_is_durdurur(tmp_path):
    jd, _, parcalar = k.yeni_is(
        tmp_path, "kitap.pdf", _uzun_metin(2), source_lang="English",
        target_lang="Turkish", provider="particle", model="particle-1",
        chunk_tokens=200)

    def fatal(sistem, mesajlar, mc):
        raise k.KitapCeviriFatalHata("insufficient_credits: credit balance empty")

    ozet = k.parcalari_cevir(jd, fatal, max_workers=1)
    assert ozet["fatal"] and "insufficient_credits" in ozet["fatal"]
    assert ozet["done"] == 0


def test_duraklat_ve_iptal(tmp_path):
    jd, _, _ = k.yeni_is(
        tmp_path, "kitap.pdf", _uzun_metin(2), source_lang="English",
        target_lang="Turkish", provider="particle", model="particle-1",
        chunk_tokens=200)
    dur = threading.Event()
    dur.set()
    ozet = k.parcalari_cevir(jd, _fake_ceviri([]), stop_event=dur, max_workers=1)
    assert ozet["stopped"] is True and ozet["done"] == 0


def test_maliyet_on_tahmini():
    metin = _uzun_metin(4)
    tahmin = k.tahmini_maliyet(metin, chunk_tokens=200, glossary={"cat": "kedi"},
                               style_note="edebi")
    assert tahmin["parca"] >= 1
    assert tahmin["kaynak_token"] > 0
    assert tahmin["giris_token"] >= tahmin["kaynak_token"]
    assert tahmin["cikis_token"] >= tahmin["kaynak_token"]
    assert tahmin["toplam_token"] == tahmin["giris_token"] + tahmin["cikis_token"]
    assert tahmin["tahmini_dakika"] > 0


def test_docx_ve_epub_disa_aktarim(tmp_path):
    pytest.importorskip("docx")
    pytest.importorskip("ebooklib")
    jd, _, _ = k.yeni_is(
        tmp_path, "kitap.pdf", _uzun_metin(2), source_lang="English",
        target_lang="Turkish", provider="particle", model="particle-1",
        chunk_tokens=200)
    ozet = k.parcalari_cevir(jd, _fake_ceviri([]), max_workers=1)
    assert ozet["status"] == "complete"
    docx_yol = k.docx_yaz(jd)
    epub_yol = k.epub_yaz(jd)
    assert Path(docx_yol).exists() and zipfile.is_zipfile(docx_yol)
    assert Path(epub_yol).exists() and zipfile.is_zipfile(epub_yol)
    with zipfile.ZipFile(docx_yol) as z:
        assert "word/document.xml" in z.namelist()
    with zipfile.ZipFile(epub_yol) as z:
        assert any(n.endswith(".xhtml") for n in z.namelist())
    hedef = tmp_path / "ozel.docx"
    k.docx_yaz(jd, hedef)
    assert hedef.exists()


def test_kaynak_dosya_metin_temizleme_yok(tmp_path):
    # Boş metin parçalanamaz; iş oluşturma net hata verir.
    with pytest.raises(k.KitapCeviriHatasi):
        k.yeni_is(tmp_path, "x", "   \n\n  ", source_lang="auto",
                  target_lang="Turkish", provider="groq", model="m")


def test_kalite_kontrolleri():
    assert k.glossary_kontrol("The cat sat.", "Kedi oturdu.", {"cat": "kedi"}) == []
    assert k.glossary_kontrol("The cat sat.", "Hayvan oturdu.", {"cat": "kedi"})
    tekrar = ("Bu cümle tekrar ediyor ve yeterince uzun. " * 3)
    assert k.tekrar_kontrol(tekrar)
    assert k.tekrar_kontrol("Birinci cümle. İkinci farklı cümle. Üçüncü başka cümle.") == []
    assert k.uzunluk_kontrol("Bu bir kaynak cümledir.", "kısa")
    assert k.uzunluk_kontrol("Bu bir kaynak cümledir.", "Bu bir çeviri cümlesidir.",
                             beklenen_oran=2.5)


def test_kalite_sorunu_otomatik_yeniden_dener(tmp_path):
    metin = "The cat is here."
    jd, _, _ = k.yeni_is(
        tmp_path, "kitap.pdf", metin, source_lang="English", target_lang="Turkish",
        provider="particle", model="particle-1", chunk_tokens=2000,
        glossary={"cat": "kedi"})
    cagrilar = []

    def fake(sistem, mesajlar, mc):
        cagrilar.append(sistem)
        if len(cagrilar) == 1:
            return "Bir hayvan burada."
        return "Kedi burada."

    ozet = k.parcalari_cevir(jd, fake, max_workers=1)
    assert ozet["status"] == "complete" and ozet["flagged"] == 0
    assert len(cagrilar) == 2
    assert "quality issues" in cagrilar[1]
    _, parcalar = k.isi_yukle(jd)
    assert parcalar[0]["status"] == "done"
    assert not parcalar[0].get("needs_review")


def test_kalite_sorunu_kalirsa_isaretlenir_ve_tekrar_denenir(tmp_path):
    metin = "The cat is here."
    jd, _, _ = k.yeni_is(
        tmp_path, "kitap.pdf", metin, source_lang="English", target_lang="Turkish",
        provider="particle", model="particle-1", chunk_tokens=2000,
        glossary={"cat": "kedi"})
    kotu_cagri = []

    def kotu(sistem, mesajlar, mc):
        kotu_cagri.append(sistem)
        return "Bir hayvan burada."

    ozet = k.parcalari_cevir(jd, kotu, max_workers=1)
    assert ozet["status"] == "needs_review" and ozet["flagged"] == 1
    assert len(kotu_cagri) == 2
    _, parcalar = k.isi_yukle(jd)
    assert parcalar[0]["status"] == "done"
    assert parcalar[0]["needs_review"]
    assert parcalar[0]["quality_issues"]

    iyi_cagri = []

    def iyi(sistem, mesajlar, mc):
        iyi_cagri.append(sistem)
        return "Kedi burada."

    ozet2 = k.parcalari_cevir(jd, iyi, max_workers=1)
    assert ozet2["status"] == "complete" and ozet2["flagged"] == 0
    assert len(iyi_cagri) == 1


def test_terim_adaylari_ozel_ad_ve_kisaltma():
    metin = """
    Sherlock Holmes went to London with Doctor Watson. Sherlock Holmes met Doctor Watson in London.
    The British Museum is in London. NASA and ESA cooperated on the project.
    NASA launched a rocket. ESA tracked the rocket.
    """
    adaylar = k.terim_adaylari(metin, max_aday=20)
    terimler = {a["terim"]: a for a in adaylar}
    assert "Sherlock Holmes" in terimler
    assert terimler["Sherlock Holmes"]["tur"] == "özel ad"
    assert "London" in terimler
    assert "NASA" in terimler
    assert all(a["tur"] in ("özel ad", "kısaltma", "terim") for a in adaylar)
    assert all(a["sayi"] >= 1 for a in adaylar)
    assert k.terim_adaylari("") == []
    assert len(k.terim_adaylari(metin, max_aday=2)) == 2


def test_ceviri_hafizasi_ikinci_iste_api_cagirmaz(tmp_path):
    metin = _uzun_metin(2)
    jd1, _, _ = k.yeni_is(
        tmp_path, "kitap-v1.pdf", metin, source_lang="English",
        target_lang="Turkish", provider="particle", model="particle-1",
        chunk_tokens=200)
    cagri1 = []
    ozet1 = k.parcalari_cevir(jd1, _fake_ceviri(cagri1), max_workers=1)
    assert ozet1["status"] == "complete" and ozet1["tm_reused"] == 0
    assert len(cagri1) == ozet1["total"]

    # Aynı metin yeni dosya adıyla: tüm parçalar hafızadan gelir, API çağrısı yok.
    jd2, _, _ = k.yeni_is(
        tmp_path, "kitap-v2.pdf", metin, source_lang="English",
        target_lang="Turkish", provider="particle", model="particle-1",
        chunk_tokens=200)
    cagri2 = []
    ozet2 = k.parcalari_cevir(jd2, _fake_ceviri(cagri2), max_workers=1)
    assert cagri2 == []
    assert ozet2["status"] == "complete"
    assert ozet2["tm_reused"] == ozet2["total"]
    _, parcalar2 = k.isi_yukle(jd2)
    assert all(p.get("tm_reused") for p in parcalar2)
    assert k.birlestir(parcalar2)


def test_ceviri_hafizasi_sozluk_degisince_yeniden_cevirir(tmp_path):
    metin = _uzun_metin(1)
    jd1, _, _ = k.yeni_is(
        tmp_path, "kitap-v1.pdf", metin, source_lang="English",
        target_lang="Turkish", provider="particle", model="particle-1",
        chunk_tokens=1000)
    k.parcalari_cevir(jd1, _fake_ceviri([]), max_workers=1)
    jd2, _, _ = k.yeni_is(
        tmp_path, "kitap-v2.pdf", metin, source_lang="English",
        target_lang="Turkish", provider="particle", model="particle-1",
        chunk_tokens=1000, glossary={"Paragraf": "Bölüm"})
    cagri2 = []
    ozet2 = k.parcalari_cevir(jd2, _fake_ceviri(cagri2), max_workers=1)
    assert len(cagri2) >= 1          # hafıza kaydı sözlükle uyumsuz, kullanılmadı
    assert ozet2["tm_reused"] == 0

