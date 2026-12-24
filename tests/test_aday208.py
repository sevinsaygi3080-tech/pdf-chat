"""aday-208: chunk elision işareti (`\\n[...]`) aday oluşumundan kaldırılır.

pdfchat_chunking her chunk'a sonraki parçanın başını ``\\n[...]`` işaretiyle
ekler. İşaret cümle bölmede kalırsa yapay parça oluşur ve parça sınırını
aşan çapa hiçbir pencerede oluşamaz (176-çift teşhisi: 30 çift sayfada var
ama tek chunk'ta yoktu). `_chunk_cumleleri` işareti kaldırır; sınır
pencereleri `_parca_govdesi` ile yalnız gövdeyi kullanır.
"""
import sys
from pathlib import Path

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


def test_isaret_kaldirilir_ve_sinir_cumlesi_birlesir():
    parca = ("Giriş cümlesi buradadır. Çapa başı burada başlar "
             "\n[...]ve çapa sonu burada tamamlanır. Kapanış cümlesi buradadır.")
    cumleler = ya._chunk_cumleleri(parca)
    assert all("[...]" not in c for c in cumleler)
    assert any("Çapa başı burada başlar ve çapa sonu burada tamamlanır" in c
               for c in cumleler)


def test_parca_govdesi_isaret_sonrasini_atar():
    parca = "Kendi parçası burada biter. \n[...]sonraki parça başı burada."
    govde = ya._parca_govdesi(parca)
    assert "Kendi parçası burada biter." in govde
    assert "sonraki parça" not in govde


def test_sinir_otesi_capa_tek_maddede_olur(monkeypatch):
    monkeypatch.setattr(ya, "_PUANLAYICI", None)
    monkeypatch.setattr(ya, "_SEMANTIK_VARSAYILAN", False)
    monkeypatch.delenv("PDFCHAT_ANLAM_SEMANTIK", raising=False)
    monkeypatch.setenv("PDFCHAT_BASTIRMA_UZAT", "0")
    hedef = "Çapa başı burada başlar ve çapa sonu burada tamamlanır"
    chunk = ("Giriş cümlesi buradadır. Çapa başı burada başlar "
             "\n[...]ve çapa sonu burada tamamlanır. Kapanış cümlesi buradadır.")
    indeks = _Indeks([chunk], [0], top=0)
    pdf = "--- Sayfa 1 ---\n" + chunk.replace("\n[...]", " ") + "\n"
    anlam = ya.anla("çapa başı çapa sonu tamamlanır")
    assert len(anlam.kokler) >= 2

    sonuc = ya.hizala_cevap(anlam, pdf, 1, bm25_index=indeks)
    assert sonuc is not None
    assert hedef in sonuc[0]
