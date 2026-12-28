"""aday-55: dış-rapor-5'in kalan kararı — Y1+Y2 (rapor-tasarımı (a): yedek/
geri-yükleme ayar+anahtarları TAŞIMAZ) + A5 (keyring-düşme uyarısı).

Kullanıcı "devam et" ile bu maddelerin bana devrini onayladı (aday-54'te
özel-karar diye bekletmiştim). Tasarım: Y2 — yedekteki settings.toml'dan
yalnız *_key satırları çıkarılır (kalan ayarlar arşivde kalır); Y1 — geri
yükleme settings.toml / index_cache/ / *.pkl yol-atlar (kullanıcının güncel
ayarları ezilmez; A5 uyarısıyla birleşince plaintext-riski kapılır). G9
manifest-sayısı arşiv-integriteti ölçer → skip-listeyle çelişmez.
"""
import tempfile
import zipfile
from pathlib import Path

import pytest

import pdf_chat_app_v44 as app
import pdfchat_yedek as yedek

ROOT = Path(__file__).resolve().parent.parent


def _kullanici_klasoru(tmp_path, ayar=None):
    data = tmp_path / "kullanici"
    data.mkdir()
    if ayar is not None:
        (data / "settings.toml").write_text(ayar, encoding="utf-8")
    return data


_AYAR_ANAHTARI = "-".join(("GIZLI", "ANAHTAR"))
AYAR = (f'groq_key = "{_AYAR_ANAHTARI}"\ngroq_key_source = "settings"\n'
        "ollama_base_url = \"http://localhost:11434\"\ntema = \"dark\"\n")


# ─────────────── Y2: yedekte anahtar yok ───────────────

def test_y2_anahtar_satirlari_yedekte_yok_digerleri_korunur(tmp_path):
    data = _kullanici_klasoru(tmp_path, AYAR)
    (data / "veri.txt").write_text("v")
    ok, yol, _n = yedek.yedek_olustur(data, tmp_path / "y.zip")
    assert ok
    with zipfile.ZipFile(yol) as z:
        ayar = z.read("user/settings.toml").decode("utf-8")
    assert "groq_key = " not in ayar and _AYAR_ANAHTARI not in ayar
    assert 'groq_key_source = "settings"' in ayar
    assert "ollama_base_url" in ayar and 'tema = "dark"' in ayar


def test_y2_okunamayan_ayar_yedege_alinmaz(tmp_path):
    # aday-66 (dr9-S1): eski-davranış (HAM-kopya) anahtar-sızıntı-potansiyeli
    #ydi; okunamayan ayar dosyası artık ARŞİVE ALINMAZ + warning.
    data = _kullanici_klasoru(tmp_path)
    (data / "veri.txt").write_text("meşru")
    (data / "settings.toml").write_bytes(b"\xff\xfe\x00bozuk")
    with _pdfchat_log_yakala() as kayitlar:
        ok, yol, n = yedek.yedek_olustur(data, tmp_path / "y.zip")
    assert ok and n == 1  # yalnız meşru-dosya (yazilan-sayacı)
    with zipfile.ZipFile(yol) as z:
        adlar = z.namelist()
        assert "user/settings.toml" not in adlar  # HAM-giriş YOK
        assert "user/veri.txt" in adlar
        assert z.read("pdf-chat-yedek-manifest.json")  # manifest-tutarlı
    import json as _json
    with zipfile.ZipFile(yol) as z:
        assert _json.loads(z.read("pdf-chat-yedek-manifest.json"))["dosya_sayisi"] == 1
    assert any("ALINMADI" in r.message for r in kayitlar)


def test_y2_kaynak_pini():
    kaynak = (ROOT / 'src' / 'pdfchat_yedek.py').read_text(encoding='utf-8')
    assert '_AYAR_ADI = "settings.toml"' in kaynak
    assert 'def _anahtar_satiri_mi' in kaynak
    assert 'z.writestr(_arc, _temiz)' in kaynak


# ─────────────── Y1: geri-yükleme skip-listesi ───────────────

def test_y1_ayar_indexcache_pkl_geri_yuklenmez(tmp_path):
    data = _kullanici_klasoru(tmp_path, AYAR)
    (data / "veri.txt").write_text("v")
    (data / "index_cache").mkdir()
    (data / "index_cache" / "x.pkl").write_text("önbellek")
    (data / "embed.pkl").write_text("pkl")
    ok, yol, _n = yedek.yedek_olustur(data, tmp_path / "y.zip")
    assert ok
    hedef = tmp_path / "hedef"
    hedef.mkdir()
    kullanici_ayar = ('groq_key = "'
                      + "-".join(("KULLANICININ", "GUNCEL")) + '"\n')
    (hedef / "settings.toml").write_text(kullanici_ayar, encoding="utf-8")
    ok2, _ileti, n2 = yedek.yedekten_geri_yukle(yol, hedef)
    assert ok2 and n2 == 1  # yalnız veri.txt yazıldı
    assert (hedef / "settings.toml").read_text(encoding="utf-8") == \
        kullanici_ayar   # EZİLMEDİ (Y1'in amacı)
    assert not (hedef / "index_cache").exists()
    assert not (hedef / "embed.pkl").exists()
    assert (hedef / "veri.txt").read_text() == "v"


def test_y1_taze_hedefe_tam_geri_yukleme_manifest_tutarli(tmp_path):
    data = _kullanici_klasoru(tmp_path, AYAR)
    (data / "veri.txt").write_text("v")
    ok, yol, n = yedek.yedek_olustur(data, tmp_path / "y.zip")
    assert ok and n == 2
    hedef = tmp_path / "hedef2"
    hedef.mkdir()
    ok2, _ileti, n2 = yedek.yedekten_geri_yukle(yol, hedef)  # G9-uyumu: ok
    assert ok2 and n2 == 1  # settings skip; arşiv-integriteti yine doğrulandı


def test_y1_kaynak_pini():
    kaynak = (ROOT / 'src' / 'pdfchat_yedek.py').read_text(encoding='utf-8')
    assert '"/index_cache/" in bilgi.filename' in kaynak
    assert 'bilgi.filename.endswith(".pkl")' in kaynak
    assert 'bilgi.filename == _ONEK + _AYAR_ADI' in kaynak


# ─────────────── A5: keyring-düşme uyarısı ───────────────

def test_a5_kaynak_pini():
    kaynak = (ROOT / 'src' / 'pdf_chat_app_v44.py').read_text(encoding='utf-8')
    assert "_duz_metin = False" in kaynak
    assert "ayar dosyasına DÜZ METİN kaydedildi" in kaynak
    assert '"● Anahtar kaydedildi (keyring yok — ayar dosyasında düz metin)"' in (ROOT / 'src' / 'pdfchat_ui_text.py').read_text(encoding='utf-8')
    # ok-durumu düz-metin-düşmede 'warn' olmalı (ezilme yok)
    blok = kaynak[kaynak.index("if _duz_metin:"):
                  kaynak.index("if key and validate:")]
    assert 'self._set_status("warn"' in blok
    assert '"ok" if key else ""' in blok  # normal yol aynen


# ── aday-66-düzeltme (8.-koşum-4F): caplog root-propagation'a-bağımlı;
# Docker-pytest-sürümünde records boş kalıyordu. Kaynak-logger'a doğrudan
# handler → tüm ortamlarda deterministik yakalama.
import logging as _logging
from contextlib import contextmanager as _contextmanager


class _KayitYakala(_logging.Handler):
    def __init__(self):
        super().__init__()
        self.kayitlar = []

    def emit(self, record):
        self.kayitlar.append(record)


@_contextmanager
def _pdfchat_log_yakala(seviye=_logging.WARNING):
    logger = _logging.getLogger("pdfchat")
    yakala = _KayitYakala()
    eski = logger.level
    logger.addHandler(yakala)
    logger.setLevel(seviye)
    try:
        yield yakala.kayitlar
    finally:
        logger.removeHandler(yakala)
        logger.setLevel(eski)
