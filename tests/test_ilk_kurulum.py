"""İlk kurulum/sağlık tanılaması: özet, CLI ve pencere akışı."""
import os
import sys
import time

import pytest

import pdf_chat_app_v44 as app
import pdfchat_ilk_kurulum as ilk
from pdfchat_saglik import SaglikSatiri

GUI = pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 gerekli')


def _saglik_satirlari():
    return [
        SaglikSatiri("Data klasörü", "ok", "hazır"),
        SaglikSatiri("Groq API anahtarı", "uyari", "tanımlı değil"),
        SaglikSatiri("FastEmbed ONNX", "uyari", "fastembed paketi yok"),
        SaglikSatiri("Çeviri paketleri (Argos)", "ok", "yüklü: tr_en"),
    ]


def test_ilk_kurulum_raporu_nedenleri_ve_ozeti():
    rapor = ilk.ilk_kurulum_raporu(
        _saglik_satirlari(),
        saglayici_etiketi="Groq",
        model="openai/gpt-oss-20b",
        anahtar_var=False,
        anahtarli_saglayici=0,
        toplam_saglayici=6,
        yalniz_yerel=True,
        yalniz_yerel_kaynak="config.toml",
    )
    adlar = [s.ad for s in rapor.satirlar]
    assert adlar[:3] == ["Sağlayıcı anahtarı", "Model yapılandırması", "Yalnız-yerel modu"]
    assert rapor.satirlar[0].durum == "uyari"
    assert "Groq API anahtarı" not in adlar
    assert rapor.ozet_durum == "uyari"
    assert rapor.ozet_kodu == "anahtar_yok"
    assert rapor.neden_kodlari == ["anahtar_yok", "yalniz_yerel"]
    metin = ilk.metin_raporu(rapor)
    assert "Seçili sağlayıcının API anahtarı tanımlı değil" in metin
    assert "Yalnız-yerel modu etkin (config.toml)" in metin
    assert "Bulut yanıtları için seçili sağlayıcı anahtarı gerekli" in metin
    assert "Groq" in metin and "0/6" in metin


def test_ilk_kurulum_raporu_anahtar_varsa_hazir_ve_sirrı_gostermez(monkeypatch):
    monkeypatch.setattr(app, "_saglik_raporu", lambda **k: _saglik_satirlari())
    monkeypatch.setattr(
        app, "_load_api_key_secure",
        lambda provider, settings: "gizli-anahtar-degeri" if provider == "groq" else "")
    monkeypatch.setattr(app, "_yalniz_yerel_durum", lambda: (False, "config.toml"))
    rapor = app.ilk_kurulum_raporu_olustur(
        {"groq_model": "openai/gpt-oss-20b"}, provider="groq", dnd_denetleyici=None)
    assert rapor.satirlar[0].durum == "ok"
    assert rapor.ozet_kodu == "eksik"
    assert rapor.neden_kodlari == []
    metin = ilk.metin_raporu(rapor)
    assert "gizli-anahtar-degeri" not in metin
    assert "1/6 sağlayıcı hazır" in metin


def test_ilk_kurulum_cli_flag(monkeypatch, capsys):
    monkeypatch.setattr(app, "load_settings", lambda: {
        "provider": "ollama", "ollama_model": "gpt-oss:20b"})
    monkeypatch.setattr(app, "_saglik_raporu", lambda **k: _saglik_satirlari())
    monkeypatch.setattr(app, "_load_api_key_secure", lambda provider, settings: "")
    monkeypatch.setattr(sys, "argv", ["pdf-chat", "--ilk-kurulum"])
    app.main()
    cikti = capsys.readouterr().out
    assert "İlk kurulum tanılaması" in cikti
    assert "Sağlayıcı anahtarı:" in cikti
    assert "Ollama Cloud" in cikti and "gpt-oss:20b" in cikti
    assert "Groq" not in cikti


def test_ilk_kurulum_metin_raporu_kontrol_karakterlerini_temizler():
    rapor = ilk.ilk_kurulum_raporu(
        [], saglayici_etiketi="Groq", model="model\x1b[31m", anahtar_var=True,
        anahtarli_saglayici=1, toplam_saglayici=6, yalniz_yerel=False,
        yalniz_yerel_kaynak="config.toml")
    metin = ilk.metin_raporu(rapor)
    assert "\x1b" not in metin
    assert "Kurulum hazır." in metin


def _bekle(w, kosul, zaman_asimi=10):
    son = time.monotonic() + zaman_asimi
    while time.monotonic() < son:
        w.update()
        if kosul():
            return True
        time.sleep(0.05)
    return bool(kosul())


@GUI
def test_ilk_kurulum_penceresi_raporu_gosterir(monkeypatch, tmp_path):
    monkeypatch.setattr(app.App, '_async_preload_system_data', lambda self: None)
    monkeypatch.setattr(app.App, '_startup_load', lambda self: None)
    monkeypatch.setattr(app.App, '_preload_lemmatizer', lambda self: None)
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(tmp_path / 'system'))
    w = app.App()
    try:
        rapor = ilk.ilk_kurulum_raporu(
            _saglik_satirlari(), saglayici_etiketi="Groq", model="model-x",
            anahtar_var=False, anahtarli_saglayici=0, toplam_saglayici=6,
            yalniz_yerel=True, yalniz_yerel_kaynak="config.toml")
        monkeypatch.setattr(w, "_ilk_kurulum_raporu", lambda: rapor)
        win = w._ilk_kurulum_penceresi()
        assert _bekle(w, lambda: win._ilk_dolu)
        assert win._ilk_satirlar[0][0] == "Sağlayıcı anahtarı"
        assert "seçili sağlayıcı anahtarı gerekli" in str(win._ilk_ozet.cget("text"))
        assert "Yalnız-yerel modu etkin" in str(win._ilk_neden.cget("text"))
    finally:
        w.destroy()
