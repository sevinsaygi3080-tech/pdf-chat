"""Gömülü çalışma-anı verisi kuralı testleri.

Kural: Docker derlemesinde inen çalışma-anı verileri (NLTK punkt_tab +
stopwords) hem imajda hem AppImage'de gömülüdür; yönetilen nltk_data
dizinine bir kez kopyalanır, yalnız gömülü kopya yoksa indirilir.
"""
import re
from pathlib import Path

import nltk
import pytest

import pdfchat_models as m

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def managed_env(monkeypatch, tmp_path):
    system = tmp_path / 'system'
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(system))
    monkeypatch.setenv('NLTK_DATA', str(system / 'nltk_data'))
    monkeypatch.delenv('PDFCHAT_BUNDLED_NLTK_DATA', raising=False)
    monkeypatch.setattr(nltk.data, 'path', list(nltk.data.path))
    return system


def fake_bundled(tmp_path: Path) -> Path:
    bundled = tmp_path / 'gomulu' / 'nltk-data'
    turkish = bundled / 'tokenizers' / 'punkt_tab' / 'turkish'
    turkish.mkdir(parents=True)
    (turkish / 'ortho_context.tab').write_text('x\t1\n', encoding='utf-8')
    stop = bundled / 'corpora' / 'stopwords'
    stop.mkdir(parents=True)
    (stop / 'turkish').write_text('ve\nile\n', encoding='utf-8')
    # Gömülü ağaç imajda 755/644'tür (root kurulumu). Umask 0002 ile 775/664
    # olursa NLTK onu da reddeder; test o durumu değil imajı taklit eder.
    for yol in [bundled, *bundled.rglob('*')]:
        yol.chmod(0o755 if yol.is_dir() else 0o644)
    return bundled


def test_gomulu_veri_yonetilen_klasore_bir_kez_kopyalanir(managed_env, monkeypatch, tmp_path):
    bundled = fake_bundled(tmp_path)
    monkeypatch.setenv('PDFCHAT_BUNDLED_NLTK_DATA', str(bundled))

    assert m.ensure_nltk(True) == 'kopyalandı'
    assert (managed_env / 'nltk_data' / 'tokenizers' / 'punkt_tab' / 'turkish' /
            'ortho_context.tab').is_file()
    assert m.ensure_nltk(True) == 'yüklü'

    assert m.ensure_stopwords(True) == 'kopyalandı'
    assert (managed_env / 'nltk_data' / 'corpora' / 'stopwords' / 'turkish').is_file()
    assert m.ensure_stopwords(True) == 'yüklü'


def test_kopyalama_engellenirse_yerlesik_salt_okunur_kullanilir(managed_env, monkeypatch, tmp_path):
    bundled = fake_bundled(tmp_path)
    monkeypatch.setenv('PDFCHAT_BUNDLED_NLTK_DATA', str(bundled))
    # tokenizers bir dosya olursa copytree yazamaz; gömülü veri okunur kullanılır.
    (managed_env / 'nltk_data').mkdir(parents=True)
    (managed_env / 'nltk_data' / 'tokenizers').write_text('engel', encoding='utf-8')

    assert m.ensure_nltk(True) == 'yerleşik'
    assert str(bundled) in nltk.data.path


def test_gomulu_kopya_yoksa_eski_davranis_korunur(managed_env):
    root = managed_env / 'nltk_data'
    turkish = root / 'tokenizers' / 'punkt_tab' / 'turkish'
    turkish.mkdir(parents=True)
    (turkish / 'ortho_context.tab').write_text('x\n', encoding='utf-8')

    assert m.ensure_nltk(False) == 'yüklü'
    with pytest.raises(RuntimeError):
        m.ensure_stopwords(False)


def test_dockerfile_apprun_ve_yonetici_entegrasyonu():
    dockerfile = (ROOT / 'Dockerfile').read_text(encoding='utf-8')
    assert 'PDFCHAT_BUNDLED_NLTK_DATA=/usr/local/share/pdfchat/nltk-data' in dockerfile
    # İki zip de sha256 sabitli ve açılışta içerik denetimli.
    assert 'e57f64187974277726a3417ca6f181ec5403676c717672eef6a748a7b20e0106' in dockerfile
    assert '48c0e52d8b52546e827f53761fb30300c0ab94f70660d28bd65ba0a86270946b' in dockerfile
    assert 'punkt_tab/turkish/ortho_context.tab' in dockerfile

    builder = (ROOT / 'scripts' / 'appdir_builder.sh').read_text(encoding='utf-8')
    assert 'cp -a /usr/local/share/pdfchat/nltk-data/. "$app/usr/share/pdfchat/nltk-data/"' in builder
    assert 'export PDFCHAT_BUNDLED_NLTK_DATA="$HERE/usr/share/pdfchat/nltk-data"' in builder
    assert 'ensure_nltk(True).startswith(("kopyalandı", "yüklü"))' in builder

    manager = (ROOT / 'pdf-chat.sh').read_text(encoding='utf-8')
    # ensure_image'ın her iki doğrulamasında (sessiz + görünür) da gömülü denetimi var.
    assert manager.count('PDFCHAT_BUNDLED_NLTK_DATA') == 2
    assert 'corpora/stopwords/turkish' in manager


def test_on_yukleyici_yeni_durumlari_hazir_sayiyor():
    source = (ROOT / 'src' / 'pdf_chat_app_v44.py').read_text(encoding='utf-8')
    tuples = [t for t in re.findall(r'startswith\(\(([^)]*)\)', source) if 'yüklü' in t]
    assert len(tuples) >= 2
    assert all('kopyalandı' in t and 'yerleşik' in t for t in tuples)
