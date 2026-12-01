"""Çevrimdışı ekstraktif yanıt ve base-URL testleri (işlik 4).

Ekstraktif yanıt üretimi, otomatik düşme kapısı (yalnız bağlantı/limit
sınıfı hatalar), ayar/env anahtarları ve Ollama taban URL'sinin env >
ayar > varsayılan önceliği.
"""
from pathlib import Path

import pytest

import pdfchat_offline_answers as off
import pdf_chat_app_v44 as v44

ROOT = Path(__file__).resolve().parent.parent

_PAGES = [
    'Bu belge deneme amaçlı hazırlanmıştır. Giriş bölümünde genel bilgiler vardır.',
    'Zeyrek çözümleyicisi Türkçe ek çözümlemesi yapar. Zeyrek sözlükleri pakette taşınır.',
    'BM25 indeksi sayfaları skorlar. BM25 sorgu terimlerini köklerle eşler.',
    'Semantic arama FastEmbed vektörleriyle yapılır. Vektörler 384 boyutludur.',
]


def test_cevrimdisi_yanit_basli_sayfa_ve_kapsam_icerir():
    answer = off.build_offline_answer('Zeyrek', '\f'.join(_PAGES), 4, reason='test')
    assert answer.startswith('◉ Çevrimdışı ekstraktif yanıt (test).')
    assert 'Üretken model çağrılmadı' in answer
    assert '[Sayfa 2]' in answer  # Zeyrek geçen sayfa
    assert 'Seçilen cümlelerle temsil edilen sayfalar' in answer
    assert 'tüm bilgi veya doğruluk garanti edilmez' in answer


def test_sorgu_terimleri_yanitda_bulunur():
    # Sayfa-dengeli seçki her sayfadan en az bir cümle alır; sorgu terimi
    # geçen cümle, o sayfanın en yüksek skorlusu olarak yanıta girer.
    for term in ('Zeyrek', 'FastEmbed', 'BM25'):
        answer = off.build_offline_answer(term, '\f'.join(_PAGES), 4)
        assert term in answer, term


def test_bos_metin_deger_hatasi():
    with pytest.raises(ValueError):
        off.build_offline_answer('herhangi', '', 0)


def test_sayfa_isaretleriyle_fiziksel_numara():
    marked = ''.join(f'--- Sayfa {i + 1} ---\n{_PAGES[i]}\n' for i in range(4))
    answer = off.build_offline_answer('BM25', marked, 4)
    assert '[Sayfa 3]' in answer


def test_dusme_kapisi_yalniz_baglanti_sinifi_hatalarda():
    retry = v44.RetryableAPIError('bağlantı yok', 0)
    auth = v44.APIError('Groq HTTP 401', code='AUTH_FAILED')
    tpm = v44.APIError('TPM overflow', code='TPM_OVERFLOW')
    assert off.should_fall_offline(retry) is True
    assert off.should_fall_offline(auth) is False
    assert off.should_fall_offline(tpm) is False
    assert off.should_fall_offline(ValueError('x')) is False


def test_ayar_ve_env_anahtarlari(monkeypatch):
    monkeypatch.delenv('PDFCHAT_OFFLINE_FALLBACK', raising=False)
    assert off.offline_fallback_enabled({}) is True
    assert off.offline_fallback_enabled({'offline_fallback_enabled': True}) is True
    assert off.offline_fallback_enabled({'offline_fallback_enabled': False}) is False
    # Env kapatması ayarın önüne geçer.
    monkeypatch.setenv('PDFCHAT_OFFLINE_FALLBACK', '0')
    assert off.offline_fallback_enabled({'offline_fallback_enabled': True}) is False
    monkeypatch.setenv('PDFCHAT_OFFLINE_FALLBACK', '1')
    assert off.offline_fallback_enabled(None) is True


def test_ollama_base_url_varsayilan_env_ve_ayar(monkeypatch):
    monkeypatch.delenv('PDFCHAT_OLLAMA_BASE_URL', raising=False)
    monkeypatch.setattr(v44, 'load_settings', lambda: {})
    assert v44._ollama_base_url() == 'https://ollama.com'

    # Ayar dosyası
    monkeypatch.setattr(v44, 'load_settings',
                        lambda: {'ollama_base_url': 'localhost:11434/'})
    assert v44._ollama_base_url() == 'http://localhost:11434'

    # Env önceliği + şema ve sondaki eğik çizgi normalleştirme
    monkeypatch.setenv('PDFCHAT_OLLAMA_BASE_URL', 'https://yerel.example.com/')
    assert v44._ollama_base_url() == 'https://yerel.example.com'

    # Ayar geçersiz tipteyse yok sayılır
    monkeypatch.delenv('PDFCHAT_OLLAMA_BASE_URL', raising=False)
    monkeypatch.setattr(v44, 'load_settings', lambda: {'ollama_base_url': 42})
    assert v44._ollama_base_url() == 'https://ollama.com'


def test_ollama_endpoints_taban_url_kullanir(monkeypatch):
    monkeypatch.setenv('PDFCHAT_OLLAMA_BASE_URL', 'http://localhost:11434')
    endpoints = v44._ollama_endpoints('test-model', [{'role': 'user', 'content': 'selam'}], 256)
    assert endpoints, 'uç nokta listesi boş'
    for ep in endpoints:
        assert ep['url'].startswith('http://localhost:11434/'), ep['url']
    assert any(ep['url'].endswith('/v1/chat/completions') for ep in endpoints)
    assert any(ep['url'].endswith('/api/chat') for ep in endpoints)


def test_entegrasyon_noktalari_kaynak_duzeyinde():
    source = (ROOT / 'src' / 'pdf_chat_app_v44.py').read_text(encoding='utf-8')
    # aday-90m: akış ana-uç native /api/chat; OpenAI-uyumlu uç yalnız
    # _ollama_endpoints listesinde kaldı (streaming openai_ep kalktı)
    assert source.count('_ollama_base_url() + "/v1/chat/completions"') == 1
    # Ekonomik tek-istek yolu + akış ana-uç (toplam 2 /api/chat POST'u)
    assert source.count('url=_ollama_base_url() + "/api/chat"') == 1
    # 3 olgu: _ollama_endpoints native + ekonomik-yol + streaming native_ep
    assert source.count('_ollama_base_url() + "/api/chat"') == 3
    # aday-90q (kullanıcı-onaylı DIŞ-ANALİZ-12 maddesi "ollama-key→
    # _ollama_base_url"): key-check artık chat-trafiğiyle AYNI tabanı
    # hedefler; default yapılandırmada URL eskisiyle birebir aynıdır
    # (https://ollama.com/api/usage?range=24h). Eski "kasıtlı sabit" kararı
    # bununla güncellendi — default-davranış değişmedi.
    assert source.count('_ollama_base_url() + "/api/usage?range=24h"') == 1
    assert source.count('https://ollama.com/api/usage') == 0
    # Otomatik düşme yalnız RetryableAPIError sınıfıyla çalışır
    assert 'should_fall_offline as _should_fall_offline' in source
