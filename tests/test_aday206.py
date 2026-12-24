"""aday-206: üçlü pencere + sınır 2+1/1+2 birleşikleri.

Pencere teşhisi (176 çift): ilk maddede olmayan 21 çiftte tam çapa skorlu bir
pencerede var ama oluşmamıştı — çoğu üç ardışık cümle (üçlü) ya da parça
sınırında 2+1 / 1+2 dağılımı. Mevcut ikili birleştirme + 1+1 sınır penceresi
bunlara erişmiyordu. Bu testler iki yeni pencere tipinin kapıyla birlikte
oluştuğunu kanıtlar.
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


def _kurulum(monkeypatch):
    monkeypatch.setattr(ya, "_PUANLAYICI", None)
    monkeypatch.setattr(ya, "_SEMANTIK_VARSAYILAN", False)
    monkeypatch.delenv("PDFCHAT_ANLAM_SEMANTIK", raising=False)
    monkeypatch.setenv("PDFCHAT_BASTIRMA_UZAT", "0")
    monkeypatch.setenv("PDFCHAT_KOMSU_PARCA", "0")
    anlam = ya.anla("çapa başı orta son tamamlanır")
    assert len(anlam.kokler) >= 2
    return anlam


def test_uclu_pencere_uc_cumleli_capayi_tasir(monkeypatch):
    """Çapa üç ardışık cümleye yayılmışsa yalnız üçlü pencere tek maddede taşır."""
    anlam = _kurulum(monkeypatch)
    cumleler = [
        "Çapa başı burada başlar.",
        "Orta bölüm burada sürer.",
        "Son kısım burada biter tamamlanır.",
    ]
    hedef = " ".join(cumleler)
    parca = " ".join(cumleler)
    indeks = _Indeks([parca], [0], top=0)
    pdf = "--- Sayfa 1 ---\n" + parca + "\n"

    monkeypatch.setenv("PDFCHAT_ANLAM_KOMSU_CUMLE", "0")
    kapali = ya.hizala_cevap(anlam, pdf, 1, bm25_index=indeks)
    assert kapali is not None
    assert hedef not in kapali[0]

    monkeypatch.setenv("PDFCHAT_ANLAM_KOMSU_CUMLE", "1")
    acik = ya.hizala_cevap(anlam, pdf, 1, bm25_index=indeks)
    assert acik is not None
    assert hedef in acik[0]


def test_sinir_2arti1_penceresi(monkeypatch):
    """Çapa p0'ın son iki cümlesi + p1'in ilk cümlesiyse 2+1 penceresi taşır."""
    anlam = _kurulum(monkeypatch)
    p0 = ("Giriş cümlesi çapa başı burada başlar. "
          "İkinci cümle orta bölüm burada sürer.")
    p1 = ("Son kısım burada biter tamamlanır. "
          "Kapanış cümlesi bağımsız olarak burada yer alır.")
    hedef = ("İkinci cümle orta bölüm burada sürer. "
             "Son kısım burada biter tamamlanır.")
    indeks = _Indeks([p0, p1], [0, 0], top=0)
    pdf = "--- Sayfa 1 ---\n" + p0 + "\n\n" + p1 + "\n"

    monkeypatch.setenv("PDFCHAT_KOMSU_PARCA", "0")
    kapali = ya.hizala_cevap(anlam, pdf, 1, bm25_index=indeks)
    assert kapali is not None
    assert hedef not in kapali[0]

    monkeypatch.setenv("PDFCHAT_KOMSU_PARCA", "1")
    acik = ya.hizala_cevap(anlam, pdf, 1, bm25_index=indeks)
    assert acik is not None
    assert hedef in acik[0]
