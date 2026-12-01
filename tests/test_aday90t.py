"""aday-90t: anahtar-saklama güvenlik-anahtarı (ticari-hazirlik P1).

Kanıt (2026-11-17): _save_api_key keyring-düşünce settings.toml'a DÜZ METİN
yazıyor (aday-55 A5-uyarısı görünürlük sağlıyor ama kurumsal imajda kayıt
İSTENMEZ). Yama (opt-out, varsayılan-davranış-KORUNUR):
- PDFCHAT_ALLOW_PLAINTEXT_KEYS=0 → yeni anahtar settings'e YAZILMAZ;
  _OTURUM_ANAHTARLARI (bellek) + key_source="session"; eski düz-metin değer
  DÜŞER (kullanıcı bilinçli yeni anahtar girdi).
- _load_api_key_secure "session" dalı: bellek-dolu → bellekten; yeni süreçte
  bellek-boş → keyring/env akışına meşru-geri-dönüş.
- Silme-yolu ve _duz_metin_anahtararlari_tasi (aday-63 taşıma) DOKUNULMADI.
Uyumluluk: test_api_key_replacement mevcut-davranış (izin-default) pinlerini
taşır; yeni-dosya yalnız opt-out davranışını kanıtlar.
"""
import os
import sys
import types

import pytest

app = pytest.importorskip("pdf_chat_app_v44")

GUI = pytest.mark.skipif(not os.environ.get("DISPLAY"), reason="X11 gerekli")

KOK = __import__("pathlib").Path(__file__).resolve().parents[1]
KAYNAK = (KOK / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")


@pytest.fixture
def fake_keyring(monkeypatch):
    state = {'values': {}, 'write_fails': False, 'read_fails': False,
             'delete_fails': False}

    def get(service, user):
        if state['read_fails']:
            raise RuntimeError('backend unavailable')
        return state['values'].get((service, user))

    def put(service, user, value):
        if state['write_fails']:
            raise RuntimeError('backend unavailable')
        state['values'][(service, user)] = value

    def delete(service, user):
        if state['delete_fails']:
            raise RuntimeError('backend unavailable')
        state['values'].pop((service, user), None)

    monkeypatch.setitem(sys.modules, 'keyring', types.SimpleNamespace(
        get_password=get, set_password=put, delete_password=delete))
    return state


@pytest.fixture
def gui(monkeypatch, tmp_path, fake_keyring):
    monkeypatch.setattr(type(app.CONFIG), 'SETTINGS_FILE',
                        property(lambda self: str(tmp_path / 'settings.toml')))
    for name in ('_startup_load', '_async_preload_system_data',
                 '_preload_lemmatizer'):
        monkeypatch.setattr(app.App, name, lambda self: None)
    monkeypatch.setenv('OLLAMA_API_KEY', 'old-environment')
    monkeypatch.setattr(app, '_check_ollama_cloud_key',
                        lambda key: ('ok', '✓') if key == 'correct' else ('err', '✗'))
    monkeypatch.setattr(app, '_check_groq_cloud_key', lambda key: ('warn', 't'))
    monkeypatch.setattr(app, '_check_cohere_cloud_key', lambda key: ('warn', 't'))
    w = app.App()
    w._switch('ollama')
    yield w, fake_keyring
    try:
        w.destroy()
    except Exception:
        pass


def set_entry(w, value):
    w.api_entry.delete(0, 'end')
    if value:
        w.api_entry.insert(0, value)


# ════════════════ pinler ════════════════

def test_90t_pinler():
    assert "def _duz_metin_anahtar_izinli" in KAYNAK
    assert 'os.environ.get("PDFCHAT_ALLOW_PLAINTEXT_KEYS", "1")' in KAYNAK
    assert "_OTURUM_ANAHTARLARI: dict[str, str] = {}" in KAYNAK
    assert 'if source == "session" and provider in _OTURUM_ANAHTARLARI:' in KAYNAK
    # eski-düz-metin-değeri-düşer (pop) — kaynağa-session-yazılmaz
    assert 'self._settings.pop(f"{provider}_key", None)' in KAYNAK
    # taşıma-yolu (aday-63) dokunulmamış
    assert "def _duz_metin_anahtarlari_tasi" in KAYNAK


def test_90t_izin_env_parse(monkeypatch):
    monkeypatch.delenv("PDFCHAT_ALLOW_PLAINTEXT_KEYS", raising=False)
    assert app._duz_metin_anahtar_izinli() is True       # varsayılan-izinli
    monkeypatch.setenv("PDFCHAT_ALLOW_PLAINTEXT_KEYS", "0")
    assert app._duz_metin_anahtar_izinli() is False
    monkeypatch.setenv("PDFCHAT_ALLOW_PLAINTEXT_KEYS", "1")
    assert app._duz_metin_anahtar_izinli() is True


def test_90t_load_session_ve_yeni_surec_geri_donus(monkeypatch, fake_keyring):
    fake_keyring['values'][('pdfchat', 'ollama_key')] = 'eski-keyring'
    app._OTURUM_ANAHTARLARI.clear()
    monkeypatch.delenv("OLLAMA_API_KEY", raising=False)
    app._OTURUM_ANAHTARLARI['ollama'] = 'oturum-anahtari'
    ayar = {'ollama_key_source': 'session'}
    assert app._load_api_key_secure('ollama', ayar) == 'oturum-anahtari'
    # yeni-süreç simülasyonu: bellek-boş → keyring-geri-dönüş (meşru)
    app._OTURUM_ANAHTARLARI.clear()
    assert app._load_api_key_secure('ollama', ayar) == 'eski-keyring'


def test_90t_varyantlar_session_dali_digelleri_bozmaz(monkeypatch, fake_keyring):
    app._OTURUM_ANAHTARLARI.clear()
    monkeypatch.delenv("OLLAMA_API_KEY", raising=False)
    # session-source ama bellek-BOŞ + keyring-de-yok → env-geri-dönüş
    monkeypatch.setenv("OLLAMA_API_KEY", "env-90t")
    assert app._load_api_key_secure(
        'ollama', {'ollama_key_source': 'session'}) == 'env-90t'
    # settings-source hâlâ öncelikli (mevcut-davranış-pini)
    assert app._load_api_key_secure(
        'ollama', {'ollama_key_source': 'settings', 'ollama_key': 's'}) == 's'


# ════════════════ GUI ════════════════

@GUI
def test_90t_izin_yok_duz_metin_yazilmaz_oturum_calisir(gui, monkeypatch):
    w, kr = gui
    monkeypatch.setenv("PDFCHAT_ALLOW_PLAINTEXT_KEYS", "0")
    kr['write_fails'] = True                      # keyring-düşer
    app._OTURUM_ANAHTARLARI.clear()
    durumlar: list[tuple[str, str]] = []
    monkeypatch.setattr(w, '_set_status',
                        lambda tur, mesaj='': durumlar.append((tur, str(mesaj))))
    set_entry(w, 'correct')
    assert w._save_api_key()
    # dosyada anahtar-YOK (düz-metin-OLUŞTURULMADI)
    dosya = app.load_settings()
    assert 'ollama_key' not in dosya or dosya.get('ollama_key') in ('', None)
    assert dosya.get('ollama_key_source') == 'session'
    # oturum-içinde anahtar ÇALIŞIR (bellekten)
    assert app._load_api_key_secure('ollama', w._settings) == 'correct'
    # kullanıcı-görünür-uyarısı (_set_status yolu — label-adına-bağlı-değil)
    assert any('oturumda' in m and t == 'warn' for t, m in durumlar), durumlar


@GUI
def test_90t_izin_yok_eski_duz_metin_duser(gui):
    w, kr = gui
    # önce izinli-ortamda düz-metin kaydı oluştur (eski-dünya)
    kr['write_fails'] = True
    set_entry(w, 'eski-düz')
    assert w._save_api_key()
    assert app.load_settings().get('ollama_key') == 'eski-düz'
    # şimdi opt-out ile YENİ anahtar girilir → eski DÜŞER, yeni bellekte
    __import__('os').environ['PDFCHAT_ALLOW_PLAINTEXT_KEYS'] = '0'
    try:
        set_entry(w, 'yeni-90t')
        assert w._save_api_key()
        dosya = app.load_settings()
        assert dosya.get('ollama_key') != 'eski-düz'
        assert dosya.get('ollama_key_source') == 'session'
        assert app._load_api_key_secure('ollama', w._settings) == 'yeni-90t'
    finally:
        os.environ.pop('PDFCHAT_ALLOW_PLAINTEXT_KEYS', None)


@GUI
def test_90t_varyantli_izin_varsa_mevcut_davranis(gui):
    """Varsayılan (izinli): mevcut-davranış-pini — A5-uyarısı + düz-metin."""
    w, kr = gui
    kr['write_fails'] = True
    os.environ.pop('PDFCHAT_ALLOW_PLAINTEXT_KEYS', None)
    app._OTURUM_ANAHTARLARI.clear()
    set_entry(w, 'duz-90t')
    assert w._save_api_key()
    dosya = app.load_settings()
    assert dosya.get('ollama_key') == 'duz-90t'           # düz-metin-yazıldı
    assert dosya.get('ollama_key_source') == 'settings'
