"""aday-2026-12-16 anahtar-rotasyon yardımcısının güvenlik pinleri.

Anahtar değeri argüman/ekran/dosya yoluyla sızmamalı; yalnız keyring'e
yazılmalı ve eskiyle aynı/boş değer reddedilmelidir.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
rot = pytest.importorskip("anahtar_rotasyonu")


class _SahteKeyring:
    def __init__(self, baslangic=None):
        self.veriler = dict(baslangic or {})

    def get_password(self, servis, ad):
        assert servis == "pdfchat"
        return self.veriler.get(ad)

    def set_password(self, servis, ad, deger):
        assert servis == "pdfchat"
        self.veriler[ad] = deger

    def delete_password(self, servis, ad):
        assert servis == "pdfchat"
        self.veriler.pop(ad, None)


def test_durum_deger_sizdirmaz(monkeypatch, capsys):
    kr = _SahteKeyring({"groq_key": "GIZLI-DEGER-123", "ollama_key": "BASKA-GIZLI"})
    monkeypatch.setattr(rot, "SAGLAYICILAR", ("groq", "ollama", "cohere"))
    assert rot.durum(kr) == 0
    cikti = capsys.readouterr().out
    assert "groq" in cikti and "VAR" in cikti
    assert "cohere" in cikti and "YOK" in cikti
    assert "GIZLI-DEGER-123" not in cikti and "BASKA-GIZLI" not in cikti


def test_guncelle_yeni_degeri_keyring_e_yazar_ve_sizdirmaz(monkeypatch, capsys):
    kr = _SahteKeyring({"groq_key": "ESKI-GIZLI"})
    monkeypatch.setattr(rot, "getpass", type("G", (), {"getpass": staticmethod(
        lambda _prompt: "YENI-GIZLI-456")}))
    assert rot.guncelle(kr, "groq") == 0
    assert kr.get_password("pdfchat", "groq_key") == "YENI-GIZLI-456"
    cikti = capsys.readouterr().out + capsys.readouterr().err
    assert "ESKI-GIZLI" not in cikti and "YENI-GIZLI-456" not in cikti


def test_guncelle_bos_veya_ayni_degeri_reddeder(monkeypatch):
    kr = _SahteKeyring({"groq_key": "ESKI-GIZLI"})
    monkeypatch.setattr(rot, "getpass", type("G", (), {"getpass": staticmethod(
        lambda _prompt: "   ")}))
    assert rot.guncelle(kr, "groq") == 1
    assert kr.get_password("pdfchat", "groq_key") == "ESKI-GIZLI"

    monkeypatch.setattr(rot, "getpass", type("G", (), {"getpass": staticmethod(
        lambda _prompt: "ESKI-GIZLI")}))
    assert rot.guncelle(kr, "groq") == 1
    assert kr.get_password("pdfchat", "groq_key") == "ESKI-GIZLI"


def test_sil_ve_yolunma_kontrolu(monkeypatch):
    kr = _SahteKeyring({"nvidia_key": "ESKI"})
    assert rot.sil(kr, "nvidia") == 0
    assert kr.get_password("pdfchat", "nvidia_key") is None
    assert rot.sil(kr, "nvidia") == 0  # kayıt yokken de güvenli


def test_sadece_bes_saglayici_kabul_edilir():
    with pytest.raises(SystemExit):
        rot.main(["--guncelle", "bilinmeyen"])
