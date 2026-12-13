"""aday-166: paket yokken ön yükleyici 'başarısız' değil 'yok' der.

Sistem python3'ünde fastembed paketi, spaCy modeli olmayabilir. Bu bir
kurulum hatası değil, yedekli çalışma modudur. Durum artık 'yok (...)'
başlar; ön yükleyici onu eksik saymaz ve ⚠ yerine ℹ gösterir.
"""

import sys
import types

import pdfchat_models as m


def test_166_fastembed_paketi_yoksa_yok_der(monkeypatch):
    monkeypatch.setitem(sys.modules, "fastembed", None)  # içe aktarma ImportError verir
    durum = m.ensure_fastembed()
    assert durum.startswith("yok (")
    assert "fastembed" in durum and "başarısız" not in durum


def test_166_spacy_paketi_yoksa_yok_der(monkeypatch):
    monkeypatch.setitem(sys.modules, "spacy", None)
    durum = m.ensure_spacy()
    assert durum.startswith("yok (") and "spaCy" in durum


def test_166_spacy_modeli_yoksa_yok_der(monkeypatch):
    mod = types.ModuleType("spacy")

    def yok(ad):
        raise OSError("model yok")

    mod.load = yok
    mod.util = types.SimpleNamespace(get_installed_models=lambda: [])
    monkeypatch.setitem(sys.modules, "spacy", mod)
    monkeypatch.setitem(sys.modules, "spacy.util", mod.util)
    durum = m.ensure_spacy()
    assert durum.startswith("yok (") and "xx_sent_ud_sm" in durum
