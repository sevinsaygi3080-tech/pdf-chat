from pathlib import Path
import subprocess
import sys
import os

import fitz
import pytest
import merged_auxiliary_modules as aux
import pdf_chat_app_v44 as app


def test_first_run_import_and_config(tmp_path):
    env = os.environ.copy()
    env['PDFCHAT_DATA_DIR'] = str(tmp_path / 'user')
    env['PDFCHAT_SYSTEM_DIR'] = str(tmp_path / 'system')
    env['PYTHONPATH'] = os.pathsep.join(sys.path)
    p = subprocess.run([sys.executable, '-c', 'import pdf_chat_app_v44 as a; assert not a.check_required_packages(); assert not a._run_startup_regression_guards()'], env=env, capture_output=True, text=True, timeout=45)
    assert p.returncode == 0, p.stderr
    assert (tmp_path / 'system/config/config.toml').is_file()


def test_auxiliary_uses_configured_data_path():
    assert Path(aux.DATA_DIR) == Path(os.environ['PDFCHAT_DATA_DIR'])


@pytest.mark.parametrize('encoding', ['utf-8', 'utf-16', 'cp1254'])
def test_text_encodings(tmp_path, encoding):
    f = tmp_path / 'turkce.txt'
    f.write_text('İstanbul ve Türkçe güzel', encoding=encoding)
    result = aux.TXTProcessor().extract_content(str(f))
    assert result.content == 'İstanbul ve Türkçe güzel'


def test_turkish_lowercase():
    assert aux.tr_lower('İSTANBUL IĞDIR') == 'istanbul ığdır'
    assert app.tr_lower('İSTANBUL IĞDIR') == 'istanbul ığdır'


def test_pdf_and_cache(tmp_path):
    pdf = tmp_path / 'sample.pdf'
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), 'Hello PDF Chat')
    doc.new_page()
    doc.save(pdf)
    doc.close()
    aux.clear_pdf_cache()
    text, pages = aux.read_pdf_cached(str(pdf))
    assert pages == 2 and 'Hello PDF Chat' in text and 'Sayfa 2' in text
    assert aux.read_pdf_cached(str(pdf)) == (text, pages)
    aux.invalidate_pdf_cache(str(pdf))
    assert aux.read_pdf_cached(str(pdf)) == (text, pages)


def test_broken_pdf_is_not_silently_cached(tmp_path):
    bad = tmp_path / 'bad.pdf'
    bad.write_bytes(b'not a pdf')
    for _ in range(2):
        with pytest.raises(Exception):
            aux.read_pdf_cached(str(bad))


def test_toml_round_trip(tmp_path, monkeypatch):
    import tomllib
    c = app.sys_cfg
    monkeypatch.setattr(c, '_file_path', str(tmp_path / 'test.toml'))
    monkeypatch.setattr(c, '_data', dict(c._data))
    c.set('gguf.n_ctx', 2048)
    assert c.save()
    with open(c._file_path, 'rb') as f:
        assert tomllib.load(f)['gguf']['n_ctx'] == 2048


def test_without_keyring_uses_environment(monkeypatch):
    import builtins
    real_import = builtins.__import__
    def no_keyring(name, *args, **kwargs):
        if name == 'keyring':
            raise ImportError('keyring yok')
        return real_import(name, *args, **kwargs)
    monkeypatch.setattr(builtins, '__import__', no_keyring)
    monkeypatch.setenv('GROQ_API_KEY', 'test-key')
    assert app._load_api_key_secure('groq', {}) == 'test-key'
    assert app._save_api_key_secure('groq', 'test-key') is False
