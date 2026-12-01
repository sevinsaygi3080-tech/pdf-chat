"""Aday 18: anahtar-kontrolü 402 dalı — kredi/abonelik ayrımı.

Kanıt (2026-11-10 anonim deney): ollama.com anahtarsız istekte 401 verir;
402 "Add usage credits" yalnız GEÇERLİ anahtarla kredi/abonelik eksikken
döner. Kontrol düğmesi bu yüzden "kredi gerekli"yi 401'den ayrı ve net
raporlamalı; aksi halde kullanıcı geçerli anahtarla "online" görüp sohbetin
çevrimdışına düşme nedenini anlamaz.
"""

from __future__ import annotations

import pdf_chat_app_v44 as a


class _SahteYanit:
    def __init__(self, kod: int):
        self.status_code = kod
        self.headers: dict[str, str] = {}

    def json(self):  # 402 dalı json'a bakmadan döner
        raise ValueError()

    def close(self):
        pass


def test_ollama_402_kredi_mesaji_verir(monkeypatch):
    monkeypatch.setattr(a.requests, "get", lambda *ar, **kw: _SahteYanit(402))
    durum, mesaj = a._check_ollama_cloud_key("gecerli-anahtar")
    assert durum == "err"
    assert "402" in mesaj and "kredi" in mesaj


def test_ollama_401_gecersiz_ayrik_kalir(monkeypatch):
    monkeypatch.setattr(a.requests, "get", lambda *ar, **kw: _SahteYanit(401))
    durum, mesaj = a._check_ollama_cloud_key("kotu-anahtar")
    assert durum == "err"
    assert "geçersiz" in mesaj and "kredi" not in mesaj


def test_groq_402_kredi_mesaji_verir(monkeypatch):
    monkeypatch.setattr(a.requests, "get", lambda *ar, **kw: _SahteYanit(402))
    durum, mesaj = a._check_models_cloud_key("groq", "gecerli-anahtar")
    assert durum == "err"
    assert "402" in mesaj and "kredi" in mesaj
