"""Takılma kanıtı: _takilma_kaniti_yaz + _pencere_basliklari sözleşmesi.

Gerçek GUI takılması burada simüle edilmez (süre sinyali ayrı koşuda
denenmelidir); kanıt dosyası biçimi ve başlık listesi başlıksız da
çalışmalıdır.
"""
import sys
from pathlib import Path

import pytest

# conftest modülünü doğrudan al (hangi fixture'ların kurulu olduğundan bağımsız).
KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / 'tests'))
import conftest as cf  # noqa: E402


def test_kanit_dosyasi_icerik_ve_temizlik(tmp_path, monkeypatch):
    klasor = tmp_path / 'ci-sonuclari'
    monkeypatch.setattr(cf, '_TAKILMA_KLASOR', klasor)
    monkeypatch.setattr(cf, '_pencere_basliklari',
                        lambda: ['Tk pencere: Sahte Başlık'])
    yol = cf._takilma_kaniti_yaz('tests/x.py::test_ornek[1]', 3)
    assert yol.parent == klasor and yol.name.startswith('takilma-')
    assert yol.suffix == '.txt'
    metin = yol.read_text(encoding='utf-8')
    assert 'Test: tests/x.py::test_ornek[1]' in metin
    assert 'Süre aşımı: 3 sn' in metin
    assert 'PENCERE BAŞLIKLARI:' in metin
    assert 'Sahte Başlık' in metin
    assert 'İPLİK YIĞINLARI:' in metin
    assert 'MainThread' in metin or '--- iplik' in metin


def test_kanit_uzun_ad_kisalir(tmp_path, monkeypatch):
    monkeypatch.setattr(cf, '_TAKILMA_KLASOR', tmp_path)
    monkeypatch.setattr(cf, '_pencere_basliklari', lambda: ['(yok)'])
    uzun = 'x' * 400
    yol = cf._takilma_kaniti_yaz(uzun, 1)
    assert len(yol.name) <= 140
    assert yol.name.endswith('.txt')


def test_pencere_basliklari_liste_doner():
    sonuc = cf._pencere_basliklari()
    assert isinstance(sonuc, list) and sonuc
    assert all(isinstance(s, str) for s in sonuc)


@pytest.mark.skipif(not __import__('os').environ.get('DISPLAY'),
                    reason='X11 gerekli')
def test_pencere_basliklari_gui_acikken():
    """Gerçek Tk kökü varken başlığı listede görünür."""
    import tkinter as tk
    kok = tk.Tk()
    try:
        kok.title('Takilma Kaniti Testi')
        kok.update_idletasks()
        basliklar = cf._pencere_basliklari()
        assert any('Takilma Kaniti Testi' in b for b in basliklar)
    finally:
        kok.destroy()
