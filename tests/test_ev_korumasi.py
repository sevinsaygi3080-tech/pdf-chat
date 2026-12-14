"""Ev koruması: testler gerçek ev klasörüne yazamaz (fail-fast)."""
import os

import pytest

# pytest 8/9 ortak fail istisnası: _pytest.outcomes.Failed
from _pytest.outcomes import Failed

import conftest


def test_ev_korumasi_gecerli_yolda_gecer():
    assert conftest._gercek_evi_koru() is None


def test_ev_korumasi_eksik_veriyi_durdurur(monkeypatch):
    monkeypatch.delenv("PDFCHAT_DATA_DIR", raising=False)
    with pytest.raises(Failed):
        conftest._gercek_evi_koru()


def test_ev_korumasi_ev_icini_durdurur(monkeypatch):
    ev = os.path.expanduser("~")
    monkeypatch.setenv("PDFCHAT_DATA_DIR", os.path.join(ev, ".config", "pdf-chat"))
    with pytest.raises(Failed):
        conftest._gercek_evi_koru()


def test_ev_korumasi_gecici_disi_yolu_durdurur(monkeypatch):
    monkeypatch.setenv("PDFCHAT_SYSTEM_DIR", "/srv/pdf-chat-system")
    with pytest.raises(Failed):
        conftest._gercek_evi_koru()
