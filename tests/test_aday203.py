"""aday-203: parça-sınırı birleşikleri ve uzatmalı bastırma kapıları.

İlk-madde-çapa teşhisinin (176 çift; 62 çapa-dışı) en büyük adreslenebilir
sınıflarına yönelik iki kanaldır:
  - PDFCHAT_KOMSU_PARCA: aynı sayfadaki fiziksel komşu parçaların sınır
    cümlelerini birleşik aday olarak havuza ekler (parça sınırını aşan çapalar).
  - PDFCHAT_BASTIRMA_UZAT: seçimde "seçilen ⊂ yeni aday" yönünde yeni adayı
    elemek yerine seçileni yerinde uzatır (kısa bileşenin uzun birleşiği
    bastırması).

İkisi de varsayılan KAPALI'dır; env ile açılır. Bu test kapı ayrıştırmasını
ve iki kanalın birebir davranış farkını kanıtlar.
"""
import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / "src"))

import pdfchat_yerel_anlam as ya  # noqa: E402


class _Indeks:
    """Deterministik sahte BM25 indeksi: top-40'ta yalnız verilen parça."""

    def __init__(self, chunklar: list[str], page_map: list[int], top: int = 0):
        self._chunks = chunklar
        self._page_map = page_map
        self._top = top

    def get_top_chunks(self, _soru: str, _k: int):
        return [(self._top, self._page_map[self._top], 1.0, self._chunks[self._top])]


@pytest.mark.parametrize("fn,envad", [
    (ya._komsu_parca_istek, "PDFCHAT_KOMSU_PARCA"),
    (ya._uzat_istek, "PDFCHAT_BASTIRMA_UZAT"),
])
def test_kapilar_varsayilan_acik_ve_env_ile_kapanir(monkeypatch, fn, envad):
    monkeypatch.delenv(envad, raising=False)
    assert fn() is True  # varsayılan AÇIK
    for kapali in ("0", "false", "off", "no", "hayır"):
        monkeypatch.setenv(envad, kapali)
        assert fn() is False
    for acik in ("1", "true", "on", "evet"):
        monkeypatch.setenv(envad, acik)
        assert fn() is True


def _kurulum():
    """En az 2 köklü, en az 8 aday üreten deterministik kurulum."""
    anlam = ya.anla("çapa başı çapa sonu tamamlanır")
    assert len(anlam.kokler) >= 2
    return anlam


def test_parca_siniri_birlesik_kanali(monkeypatch):
    """Parça sınırını aşan çapa yalnız kapı kapalıyken tek maddede GÖRÜNMEZ."""
    monkeypatch.setattr(ya, "_PUANLAYICI", None)
    monkeypatch.setattr(ya, "_SEMANTIK_VARSAYILAN", False)
    monkeypatch.delenv("PDFCHAT_ANLAM_SEMANTIK", raising=False)
    monkeypatch.setenv("PDFCHAT_BASTIRMA_UZAT", "0")
    monkeypatch.setenv("PDFCHAT_KOMSU_PARCA", "0")  # kapalı

    # çapa = p0 son cümlesi + p1 ilk cümlesi; top-40'ta yalnız p0 var
    p0 = ("Çapa başı ile ilgili giriş cümlesi burada yazılıdır. "
          "Bu parçanın son cümlesi yarım kalmış çapa başıdır")
    p1 = ("ve çapa sonu burada tamamlanır. "
          "Sonraki parçanın bağımsız kapanış cümlesi de burada yer alır.")
    indeks = _Indeks([p0, p1], [0, 0], top=0)
    pdf = "--- Sayfa 1 ---\n" + p0 + "\n\n" + p1 + "\n"
    anlam = _kurulum()
    hedef = "yarım kalmış çapa başıdır ve çapa sonu burada tamamlanır"

    kapali = ya.hizala_cevap(anlam, pdf, 1, bm25_index=indeks)
    assert kapali is not None
    assert hedef not in kapali[0]

    monkeypatch.setenv("PDFCHAT_KOMSU_PARCA", "1")
    acik = ya.hizala_cevap(anlam, pdf, 1, bm25_index=indeks)
    assert acik is not None
    assert hedef in acik[0]


def test_uzatmalı_bastırma_yerinde_uzatir(monkeypatch):
    """Kısa bileşen önce seçilince uzun birleşik düşer; kapı açıkça yerinde uzar."""
    monkeypatch.setattr(ya, "_PUANLAYICI", None)
    monkeypatch.setenv("PDFCHAT_KOMSU_PARCA", "0")
    monkeypatch.setenv("PDFCHAT_BASTIRMA_UZAT", "0")  # kapalı

    kisa = "Çapa başı cümlesi tek başına yeterince uzun bir cümledir"
    uzun = (kisa + " ve çapa sonuyla birlikte tam çapayı taşır.")
    diger = [
        f"Bağımsız {i} çapa dolgu cümlesi burada yer alır."
        for i in ("birinci", "ikinci", "üçüncü", "dördüncü",
                  "beşinci", "altıncı", "yedinci")
    ]
    kontrollu = [(9.0, kisa, 1)] + [(8.0, t, 1) for t in diger] + [(7.0, uzun, 1)]
    monkeypatch.setattr(ya, "_ayirt_edici_sirala",
                        lambda _adaylar, _anlam, _benz=None: list(kontrollu))

    dolgu = ". ".join(["Çapa ve başı ve sonu tamamlanır sözcükleri burada geçer."] + diger) + "."
    indeks = _Indeks([dolgu], [0], top=0)
    pdf = "--- Sayfa 1 ---\n" + dolgu + "\n"
    anlam = _kurulum()

    kapali = ya.hizala_cevap(anlam, pdf, 1, bm25_index=indeks)
    assert kapali is not None
    ilk_k = kapali[0].split("\n\n")[0]
    assert kisa in ilk_k and uzun not in kapali[0]

    monkeypatch.setenv("PDFCHAT_BASTIRMA_UZAT", "1")
    acik = ya.hizala_cevap(anlam, pdf, 1, bm25_index=indeks)
    assert acik is not None
    ilk_a = acik[0].split("\n\n")[0]
    # yerinde uzatma: ilk madde uzun metne genişledi, tekrar yazılmadı
    assert uzun in ilk_a
    assert acik[0].count(kisa) == 1
