"""Çalışma-anı indirme envanteri — data kuralı denetimi (işlik: taşınabilir data).

Kural: Uygulamanın çalışma anında indirdiği HER DOSYA data dizinine gider
ve sonraki koşularda oradan kullanılır; data klasörü başka bir kuruluşa
taşındığında hiçbir şey indirilmez. Uygulamanın kendi içeriği (src/,
gömülü paketler) ise indirme değildir: imaj/AppImage ile gelir.

Bu test kaynak düzeyinde sabitler:
  1) nltk.download çağrıları data hedefli (download_dir=...)
  2) FastEmbed TextEmbedding çağrıları cache_dir=fastembed_dir() kullanır
  3) tiktoken ve spaCy çözümleyicileri system_dir altına kopyalar
  4) Zeyrek sözlükleri yalnız uygulama ağacından okunur (indirme yok)
  5) requests.get yalnız bilinen üç noktada (API kontrol ×2, URL-PDF ×1)
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'src'


def _oku(ad: str) -> str:
    return (SRC / ad).read_text(encoding='utf-8')


def test_nltk_indirmeleri_data_hedefli():
    app = _oku('pdf_chat_app_v44.py')
    models = _oku('pdfchat_models.py')
    # Uygulamadaki tek nltk.download çağrısı (dış zeyrek yedeği) data'ya indirir.
    assert 'nltk.download("punkt_tab", download_dir=_SYSTEM_NLTK_DIR' in app
    # Modüldeki indirme, hazırlanan nltk data köküne (system_dir/nltk_data) yapılır.
    assert 'download_dir=root' in models
    assert "system_dir() / 'nltk_data'" in models


def test_fastembed_cache_data_altinda():
    models = _oku('pdfchat_models.py')
    assert "system_dir() / 'fastembed'" in models
    # Tüm TextEmbedding kurulumları bu cache'i kullanır.
    assert models.count('cache_dir=str(cache)') >= 3
    # Pinli modelin kalıcı kopyası da system_dir altındadır.
    assert "system_dir() / 'models' / 'fastembed-pinned'" in models


def test_tiktoken_ve_spacy_data_kopyali():
    models = _oku('pdfchat_models.py')
    assert "system_dir() / 'tiktoken_cache'" in models
    assert "system_dir() / 'spacy' / 'xx_sent_ud_sm'" in models
    app = _oku('pdf_chat_app_v44.py')
    assert 'os.environ["TIKTOKEN_CACHE_DIR"] = _tiktoken_dir' in app


def test_zeyrek_sozlukleri_uygulama_agacindan():
    """Zeyrek indirme DEĞİLDİR: birincil backend sözlükleri kendi yanındaki
    resources/ klasöründen okur (src/resources/tr — ZIP/imaj/AppImage ile
    gelir); dış zeyrek paketi de imaj içinde site-packages'tadır."""
    combined = _oku('zeyrek_combined.py')
    assert "def _zeyrek_resources_dir" in combined
    assert "kok / 'resources'" in combined
    assert "kok / 'zeyrek' / 'resources'" in combined
    kaynaklar = SRC / 'resources' / 'tr'
    for ad in ('master-dictionary.dict', 'non-tdk.dict', 'proper.dict',
               'proper-from-corpus.dict', 'abbreviations.dict', 'person-names.dict'):
        assert (kaynaklar / ad).is_file(), ad
    # Ağ erişimi yok: modülde istek/indirme çağrısı bulunmaz.
    for yasak in ('requests.', 'urlopen', 'nltk.download'):
        assert yasak not in combined, yasak


def test_requests_get_yalniz_bilinen_noktalarda():
    """Yeni bir çalışma-anı indirme noktası eklenirse test uyarır; data
    kuralına girmesi için pdfchat_models altındaki desenlerden biri izlenmeli."""
    app = _oku('pdf_chat_app_v44.py')
    # 5 nokta, hepsi kullanıcı istekli ve veri klasörüne çalışma-anı verisi
    # indirmez (aday-168):
    #   1 Ollama Cloud kullanım ucu (anahtar denetimi; PDF/sohbet gitmez)
    #   2 Groq + Cohere /v1/models (anahtar denetimi)
    #   3 OpenRouter /api/v1/auth/key (anahtar denetimi)
    #   4 NVIDIA /v1/models kataloğu (anahtar denetiminin ön adımı, anahtarsız)
    #   5 kullanıcının başlattığı URL→PDF indirmesi (sekme-sekme hedef denetimi)
    assert app.count('requests.get(') == 5
    for nokta in ('/api/usage?range=24h',
                  'https://api.groq.com/openai/v1/models',
                  'https://api.cohere.com/v1/models',
                  'https://openrouter.ai/api/v1/auth/key',
                  'https://integrate.api.nvidia.com/v1/models'):
        assert nokta in app, f'requests.get noktası eksik: {nokta}'
    # İşlik: çevrimdışı çeviri — indirme noktası pdfchat_ayna'ya taşındı
    # (birincil argos-net + Drive aynası; ikisi de SHA-256 pinli).
    ceviri = _oku('pdfchat_translate.py')
    assert ceviri.count('requests.get(') == 0
    assert 'https://argos-net.com/v1/' in ceviri
    assert 'drive.usercontent.google.com/download?' in ceviri  # çift başına ayna
    assert 'system_dir() / "translate"' in ceviri
    # TEK ağ noktası: pinli_indir (akış + Range resume + ayna fallback + pin)
    ayna = _oku('pdfchat_ayna.py')
    assert ayna.count('requests.get(') == 1
    assert 'sha256' in ayna.lower() and 'hexdigest()' in ayna


# ── Docker/data zinciri: çeviri paketi yükleyicisi (2026-11-09 kullanıcı kararı) ──
# "Docker konteyner çalışınca paketleri DATA KLASÖRÜNE kaydetsin; uygulama
# var mı yok mu kontrol etsin, varsa asla sormasın."

YUKLEYICI = ROOT / 'scripts' / 'install_translate_paketleri.py'


def test_ceviri_paketi_yukleyici_betiği_var_ve_pinli_manifestten_besleniyor():
    assert YUKLEYICI.is_file(), 'scripts/install_translate_paketleri.py paket içinde olmalı'
    icerik = YUKLEYICI.read_text(encoding='utf-8')
    # Tek doğruluk kaynağı pdfchat_translate.PAKETLER'dir; betik kopya pin tutmaz.
    assert 'PAKETLER' in icerik and 'paket_indir' in icerik and 'paket_durumu' in icerik
    # Docker kanca bağlantıları: --run ve --models data klasörünü beslemeli.
    sh = (ROOT / 'pdf-chat.sh').read_text(encoding='utf-8')
    assert 'install_translate_paketleri.py' in sh
    assert sh.count('ensure_ceviri_paketleri') >= 3  # tanım + models + run_gui


def test_ceviri_paketi_yukleyici_diskte_paketi_ag_siz_gecerir(tmp_path, monkeypatch):
    """Paket data klasöründeyse yükleyici 'yüklü' der, ağ/indirme açmaz, RC=0."""
    import os
    import subprocess
    import sys
    paket = tmp_path / 'translate' / 'tr_en'
    (paket / 'model').mkdir(parents=True)
    (paket / 'model' / 'model.bin').write_bytes(b'm' * 64)
    (paket / 'sentencepiece.model').write_bytes(b's' * 32)
    ortam = dict(os.environ)
    ortam['PDFCHAT_SYSTEM_DIR'] = str(tmp_path)
    ortam['PYTHONPATH'] = str(SRC)
    ortam.pop('PDFCHAT_DEBUG_RAISE', None)
    proc = subprocess.run(
        [sys.executable, str(YUKLEYICI), 'tr_en'],
        capture_output=True, text=True, env=ortam, timeout=120)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert 'yüklü (atlandı, ağ kullanılmadı)' in proc.stdout
    assert 'altında hazır' in proc.stdout


def test_yukleyici_varsayilan_kumesi_en_it_icermaz():
    """Varsayılan küme: tr↔en + it→tr köprüsü (it_en).

    Argos'ta doğrudan it_tr yok; it→tr = it_en + en_tr pivotu. en_it yalnız
    en→it içindir ve kullanıcı kararıyla varsayılan küme dışındadır.
    """
    icerik = YUKLEYICI.read_text(encoding='utf-8')
    assert "VARSAYILAN_PAKETLER = (\"tr_en\", \"en_tr\", \"it_en\")" in icerik
    # argv boşsa varsayılan küme kullanılmalı; PAKETLER'in tamamı değil.
    assert "list(argv) or list(VARSAYILAN_PAKETLER)" in icerik


def test_ceviri_paketi_yukleyici_bilinmeyen_ciftte_rc2(tmp_path):
    import os
    import subprocess
    import sys
    ortam = dict(os.environ)
    ortam['PDFCHAT_SYSTEM_DIR'] = str(tmp_path)
    ortam['PYTHONPATH'] = str(SRC)
    proc = subprocess.run(
        [sys.executable, str(YUKLEYICI), 'xx_yy'],
        capture_output=True, text=True, env=ortam, timeout=60)
    assert proc.returncode == 2
    assert 'Bilinmeyen paket çifti' in proc.stderr
