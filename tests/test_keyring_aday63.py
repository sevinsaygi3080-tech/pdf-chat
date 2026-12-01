"""aday-63: #10 keyring tam-çözümü — düz-metin *_key'lerin keyring'e migrasyonu.

Mevcut-A5 (aday-55) düşmeyi GÖRÜNÜR kılıyordu; bu-tur taşımayı GERÇEKLEŞTİRİR:
keyring-kullanılabilirse settings'teki anahtar keyring'e yazılıp settings'ten
silinir (Y1/Y2 'anahtar-hariç' ilkesiyle tutarlı); kullanılamıyorsa yerinde
kalır. requirements.txt'e keyring girdi (backend yoksa davranış-değişmez).
Desen: tests/test_api_key_replacement.py fake_keyring-fixture'ı.
AYNI-process kuralı: api_key_* + aday55 ile birlikte koşulmalı.
"""
import sys
import types

import pytest

import pdf_chat_app_v44 as app

ROOT = __import__('pathlib').Path(__file__).resolve().parent.parent


@pytest.fixture()
def fake_keyring(monkeypatch):
    kutu = {'values': {}, 'read_fails': False, 'put_raises': False}
    def get(svc, ad):
        if kutu['read_fails']:
            raise RuntimeError('backend kapalı')
        return kutu['values'].get((svc, ad))
    def put(svc, ad, deger):
        if kutu['put_raises']:
            raise RuntimeError('backend yazamaz')
        kutu['values'][(svc, ad)] = deger
    def delete(svc, ad):
        kutu['values'].pop((svc, ad), None)
    monkeypatch.setitem(sys.modules, 'keyring',
                        types.SimpleNamespace(get_password=get, set_password=put,
                                              delete_password=delete))
    return kutu


def test_tasinir_ve_settings_temizlenir(fake_keyring):
    d = {'groq_key': 'sk-abc123', 'groq_key_source': 'settings', 'theme': 'dark'}
    tasinan = app._duz_metin_anahtarlari_tasi(d)
    assert tasinan == ['groq']
    assert 'groq_key' not in d
    assert d['groq_key_source'] == 'keyring'
    assert d['theme'] == 'dark'                       # yan-dokunuş-yok
    assert fake_keyring['values'][('pdfchat', 'groq_key')] == 'sk-abc123'


def test_keyring_yazamazsa_dokunulmaz(fake_keyring):
    fake_keyring['put_raises'] = True
    d = {'ollama_key': 'sk-gizli', 'ollama_key_source': 'settings'}
    assert app._duz_metin_anahtarlari_tasi(d) == []
    assert d['ollama_key'] == 'sk-gizli'              # A5-düşme-durumu korundu
    assert d['ollama_key_source'] == 'settings'


def test_bos_anahtar_tasinmaz_ve_idempotent(fake_keyring):
    d = {'groq_key': '', 'cohere_key': 'ck-1'}
    assert app._duz_metin_anahtarlari_tasi(d) == ['cohere']
    assert app._duz_metin_anahtarlari_tasi(d) == []   # ikinci-çağrı-boş
    assert 'groq_key' in d and d['groq_key'] == ''


def test_coklu_saglayici(fake_keyring):
    d = {'groq_key': 'g', 'openrouter_key': 'o', 'ollama_key': 'm'}
    assert sorted(app._duz_metin_anahtarlari_tasi(d)) == ['groq', 'ollama', 'openrouter']
    assert not any(k.endswith('_key') and d.get(k) for k in d)


def test_kaynak_pinleri():
    v44 = (ROOT / 'src' / 'pdf_chat_app_v44.py').read_text(encoding='utf-8')
    assert v44.count('def _duz_metin_anahtarlari_tasi(') == 1
    assert '_duz_metin_anahtarlari_tasi(self._settings)' in v44
    assert "Düz-metin anahtarlar keyring'e taşındı" in v44          # log-anahtarsız
    rq = (ROOT / 'requirements.txt').read_text(encoding='utf-8')
    assert 'keyring>=' in rq
