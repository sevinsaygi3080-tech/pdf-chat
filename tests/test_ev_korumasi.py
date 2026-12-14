"""Ev koruması: testler gerçek ev klasörüne yazamaz (fail-fast).

Geçerli yol ve ev-içi yol testleri bilinçli olarak yok: HOME geçici
klasöre ayarlı olduğu için ev-içi yol zaten geçici-dışı dalında
kalır, geçerli yol testi de korumayı çağırmaktan ibarettir.
"""
import pytest

# pytest 8/9 ortak fail istisnası: _pytest.outcomes.Failed
from _pytest.outcomes import Failed

import conftest


def test_ev_korumasi_eksik_veriyi_durdurur(monkeypatch):
    monkeypatch.delenv("PDFCHAT_DATA_DIR", raising=False)
    with pytest.raises(Failed):
        conftest._gercek_evi_koru()


def test_ev_korumasi_gecici_disi_yolu_durdurur(monkeypatch):
    monkeypatch.setenv("PDFCHAT_SYSTEM_DIR", "/srv/pdf-chat-system")
    with pytest.raises(Failed):
        conftest._gercek_evi_koru()
