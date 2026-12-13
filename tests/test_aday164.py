"""aday-164: Ollama anahtar kontrolunde HTTP-kodu kopyasi kaldirildi.

Onceden _check_ollama_cloud_key_ag 401/402/403/429 metinlerini kendi
icinde yaziyordu; ayni esleme _anahtar_durum_metni'nde de vardi. Iki
kopya zamanla ayrisiyordu. Artik tek kaynak _anahtar_durum_metni;
Ollama yalniz 402'ye kredi sayfasi ipucunu ekler. Davranis ayni kalir.
"""

import inspect

import pytest

import pdf_chat_app_v44 as a


class _SahteYanit:
    def __init__(self, kod: int):
        self.status_code = kod
        self.headers: dict[str, str] = {}

    def json(self):
        raise ValueError()

    def close(self):
        pass


def _kod(monkeypatch, kod: int):
    monkeypatch.setattr(a.requests, "get", lambda *ar, **kw: _SahteYanit(kod))
    return a._check_ollama_cloud_key_ag("test-anahtar")


def test_164_401_ortak_metni_kullanir(monkeypatch):
    durum, mesaj = _kod(monkeypatch, 401)
    ortak = a._anahtar_durum_metni("Ollama", 401)
    assert (durum, mesaj) == ortak
    assert "geçersiz" in mesaj and "kredi" not in mesaj


def test_164_403_ve_429_ortak_metni_kullanir(monkeypatch):
    for kod in (403, 429):
        assert _kod(monkeypatch, kod) == a._anahtar_durum_metni("Ollama", kod)


def test_164_402_kredi_ipucu_korunur(monkeypatch):
    durum, mesaj = _kod(monkeypatch, 402)
    assert durum == "err"
    assert mesaj == a._anahtar_durum_metni("Ollama", 402)[1] + " — ollama.com/plans"
    assert "402" in mesaj and "kredi" in mesaj


def test_164_bilinmeyen_kod_genel_metin(monkeypatch):
    durum, mesaj = _kod(monkeypatch, 418)
    assert durum == "warn" and "418" in mesaj


def test_164_kopya_dallar_kalmadi():
    kaynak = inspect.getsource(a._check_ollama_cloud_key_ag)
    assert "_anahtar_durum_metni(" in kaynak
    for eski in ("✗ Ollama anahtarı geçersiz (401)",
                 "⚠ Doğrulama erişimi reddedildi (403)",
                 "⚠ Doğrulama sınırı; daha sonra tekrar deneyin"):
        assert eski not in kaynak


def test_164_diger_saglayici_metni_degismedi():
    assert a._anahtar_durum_metni("Groq", 401)[1].startswith("✗ Groq anahtarı geçersiz")
    assert a._anahtar_durum_metni("Groq", 200) is None
