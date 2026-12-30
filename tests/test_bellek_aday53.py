"""aday-53: dış-rapor-5 GÜVENLİ-SET yamaları (A1,A2/A8,A4,A6,A11,A13,A14,Y3,Y5).

Kaynak: dogrulama/dis-rapor-5-dogrulamasi-20261111.md — bulgular canlı-repro'la
GERÇEK doğrulandı; kullanıcı yalnız güvenli-seti onayladı ("devam et").
Kararlı-set (A3,A7,A9,A12,Y1,Y2,Y4,A5) ONAYSIZ beklemede. G1 izin-listesi
ampirik envanterle kuruldu (gerçek _serialize_index çıktısı: builtins-
kapsayıcılar + numpy + bm25s).
"""
import gzip
import io
import json
import os
import pickle
import sys
import types
import zipfile
from collections import OrderedDict
from pathlib import Path

import pytest

import merged_auxiliary_modules as aux
import pdf_chat_app_v44 as app
import pdfchat_yedek as yedek

ROOT = Path(__file__).resolve().parent.parent


# ─────────────── G1: indeks-önbelleği kısıtlı unpickle ───────────────

def test_g1_izinli_veri_dogrudan_yuklenir(monkeypatch):
    pytest.importorskip("bm25s");pytest.importorskip("rank_bm25")
    monkeypatch.setattr(app, 'ZEYREK_AVAILABLE', False)
    lemma = app.TurkishLemmatizer()
    assert not lemma._ensure_loaded()
    idx = app.BM25PageIndex(lemma)
    idx.build('--- Sayfa 1 ---\nKitaplar ve balıklar hakkında ayrıntılar.\fİkinci sayfa.')
    assert idx.is_ready
    data = app._serialize_index(idx, 'bm25')
    disk = pickle.dumps(data)
    yuklenen = app._KisitliUnpickler(io.BytesIO(disk)).load()
    assert list(yuklenen.keys()) == list(data.keys())  # allowlist çıktının tamamına izin
    restored = app._deserialize_index(yuklenen, 'bm25', lemma)
    assert restored is not None and restored.is_ready
    assert restored._corpus_tokens == idx._corpus_tokens


def test_g1_numpy_dizi_ve_bayat_npy_izni():
    sem = {"embeddings": __import__('numpy').zeros((3, 8), dtype='float16'),
           "_dim": 8, "chunks": [{"text": "a", "page": 1}], "kimlik": "a" * 64}
    disk = pickle.dumps(sem)
    yuklenen = app._KisitliUnpickler(io.BytesIO(disk)).load()
    assert yuklenen["embeddings"].tobytes() == sem["embeddings"].tobytes()
    assert {k: v for k, v in yuklenen.items() if k != "embeddings"} == \
        {k: v for k, v in sem.items() if k != "embeddings"}


def test_g1_yabanci_global_reddedilir_cache_miss(monkeypatch, tmp_path):
    monkeypatch.setattr(app, '_INDEX_CACHE_DIR', str(tmp_path))
    anahtar = app._index_cache_key("/tmp/none.pdf", "bm25", "metin")
    (tmp_path / anahtar).write_bytes(pickle.dumps(eval))  # builtins.eval izinsiz
    assert app.load_index_from_disk("/tmp/none.pdf", "bm25", "metin") is None
    # beklenmedik istisna YOK: cache-miss + yeniden-build yolu


def test_g1_kaynak_pini():
    kaynak = (ROOT / 'src' / 'pdf_chat_app_v44.py').read_text(encoding='utf-8')
    assert 'data = pickle.load(f)' not in kaynak
    assert '_KisitliUnpickler(f).load()' in kaynak


# ─────────────── G3: oturum-decompress tavanı ───────────────

def _gz(dosya, icerik):
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb") as g:
        g.write(icerik)
    dosya.write_bytes(buf.getvalue())


def test_g3_gzip_bomba_corrupt_tasinir(tmp_path):
    p = tmp_path / "oturum.json.gz"
    _gz(p, b"\0" * (app._OTURUM_DECOMPRESS_UST_BAYT + 1))
    assert app.load_session_compressed(str(p)) is None
    assert (tmp_path / "oturum.json.gz.corrupt").exists()


def test_g3_lz4_bomba_corrupt_tasinir(tmp_path):
# aday-124: pytest-9.1 default exc_type=ModuleNotFoundError; skip-kontrati icin resmi-idiom (docs: exc_type=ImportError).
    lz4 = pytest.importorskip("lz4.frame", exc_type=ImportError)
    p = tmp_path / "oturum.json.gz"
    p.write_bytes(lz4.compress(b"\0" * (app._OTURUM_DECOMPRESS_UST_BAYT + 1)))
    assert app.load_session_compressed(str(p)) is None
    assert (tmp_path / "oturum.json.gz.corrupt").exists()


def test_g3_saglam_oturum_etkilenmez(tmp_path):
    # aday-9 pin: sağlam oturum + aday-9 except-düzeni bozulmadı
    p = tmp_path / "oturum.json.gz"
    _gz(p, b'session_id = "s1"\n[[messages]]\nrole = "user"\ncontent = "selam"\n')
    data = app.load_session_compressed(str(p))
    assert data and data["session_id"] == "s1"


# ─────────────── G2: sabit-.tmp siteleri mkstemp'e geçti ───────────────

def test_g2_kaynak_pini_sabit_tmp_yok():
    kaynak = (ROOT / 'src' / 'pdf_chat_app_v44.py').read_text(encoding='utf-8')
    assert 'path + ".tmp"' not in kaynak
    assert 'self._file_path + ".tmp"' not in kaynak
    assert 'pdf_session_path + ".tmp"' not in kaynak
    assert kaynak.count('tempfile.mkstemp(') >= 8  # ortak atomik yazıcı sonrası
    assert kaynak.count('os.fdopen(_fd, "wb")') >= 6


# ─────────────── G4: veri-dizinleri 0700 ───────────────

def test_g4_dizinler_0700(monkeypatch, tmp_path):
    monkeypatch.setattr(app, 'DATA_DIR', str(tmp_path / "data"))
    monkeypatch.setattr(app, '_SYSTEM_CONFIG_DIR', str(tmp_path / "cfg"))
    app.ensure_data_structure()
    assert (tmp_path / "data").stat().st_mode & 0o777 == 0o700
    assert (tmp_path / "data" / "sessions").stat().st_mode & 0o777 == 0o700


def test_g4_sahiplik_farkliyse_atlanir(monkeypatch, tmp_path):
    monkeypatch.setattr(app, 'DATA_DIR', str(tmp_path / "data"))
    monkeypatch.setattr(app, '_SYSTEM_CONFIG_DIR', str(tmp_path / "cfg"))
    app.ensure_data_structure()  # önce 0700 olur
    monkeypatch.setattr(os, 'getuid', lambda: -1)  # "başkasının" dizini
    (tmp_path / "data" / "sessions").chmod(0o755)
    app.ensure_data_structure()
    assert (tmp_path / "data" / "sessions").stat().st_mode & 0o777 == 0o755


# ─────────────── G5: file:// → as_uri ───────────────

def test_g5_kaynak_pini_ve_as_uri():
    kaynak = (ROOT / 'src' / 'pdf_chat_app_v44.py').read_text(encoding='utf-8')
    assert 'f"file://{html_path}"' not in kaynak
    assert '.resolve().as_uri()' in kaynak
    uri = Path("boş luk #etiket.pdf").resolve().as_uri()
    assert "%20" in uri and "#" not in uri.replace("%23", "")


# ─────────────── G6: görüntüleyici doc-kilidi + join ───────────────

def test_g6_kaynak_pini_doc_lock_ve_join():
    kaynak = (ROOT / 'src' / 'merged_auxiliary_modules.py').read_text(encoding='utf-8')
    assert kaynak.count('_doc_lock') >= 3  # __init__ + render + close
    assert 'if self._doc is None:' in kaynak
    assert '_rt.join(timeout=5.0)' in kaynak


# ─────────────── G7: PDFProcessor finally-close ───────────────

class _KapananDoc:
    def __init__(self, len_hata=False):
        self.kapanan = []
        self._len_hata = len_hata

    metadata = {"title": "t"}

    def __len__(self):
        if self._len_hata:
            raise RuntimeError("bozuk doc")
        return 1

    def __getitem__(self, i):
        t = types.SimpleNamespace()
        t.get_text = lambda: "metin"
        return t

    def close(self):
        self.kapanan.append(1)


def test_g7_len_istisnasinda_doc_kapanir(monkeypatch):
    doc = _KapananDoc(len_hata=True)
    fake = types.ModuleType("fitz")
    fake.open = lambda p: doc
    monkeypatch.setitem(sys.modules, "fitz", fake)  # metot-içi import sys.modules'tan
    proc = aux.PDFProcessor()
    proc.validate_file = lambda p: True
    with pytest.raises(ValueError):
        proc.extract_content("/tmp/sahte.pdf")
    assert doc.kapanan == [1]  # R6b sızıntısı kapandı


def test_g7_basarili_yol_onceki_gibi_kapanir(monkeypatch):
    doc = _KapananDoc()
    fake = types.ModuleType("fitz")
    fake.open = lambda p: doc
    monkeypatch.setitem(sys.modules, "fitz", fake)
    proc = aux.PDFProcessor()
    proc.validate_file = lambda p: True
    proc.get_file_info = lambda p: {"size": 1, "created_date": "dün",
                                    "modified_date": "bugün", "file_size": 1}
    sonuc = proc.extract_content("/tmp/sahte.pdf")
    assert sonuc.content == "metin" and doc.kapanan == [1]


def test_g7_info_istisnasinda_da_kapanir(monkeypatch):
    doc = _KapananDoc()
    fake = types.ModuleType("fitz")
    fake.open = lambda p: doc
    monkeypatch.setitem(sys.modules, "fitz", fake)
    proc = aux.PDFProcessor()
    proc.validate_file = lambda p: True
    proc.get_file_info = lambda p: (_ for _ in ()).throw(RuntimeError("info patladı"))
    with pytest.raises(ValueError):
        proc.extract_content("/tmp/sahte.pdf")
    assert doc.kapanan == [1]


# ─────────────── G8 + G9: yedek ───────────────

def test_g8_symlink_arseve_alinmaz(tmp_path):
    data = tmp_path / "dd"
    (data / "user").mkdir(parents=True)
    (data / "user" / "a.txt").write_text("ok")
    dis = tmp_path / "dis.txt"
    dis.write_text("GIZLI-DIS")
    (data / "user" / "bag").symlink_to(dis)
    ok, yol, n = yedek.yedek_olustur(data, tmp_path / "y.zip")
    assert ok and n == 1  # yalnız a.txt
    with zipfile.ZipFile(yol) as z:
        uye = [a for a in z.namelist() if a != yedek._MANIFEST]
        assert uye == ["user/user/a.txt"]
        assert all(b"GIZLI-DIS" not in z.read(a) for a in uye)


def _arxiv_yaz(zn, manifest):
    zn.writestr("user/user/settings.toml", "deger = 1\n")
    zn.writestr(yedek._MANIFEST, json.dumps(manifest))


def test_g9_yabanci_manifest_reddedilir(tmp_path):
    zp = tmp_path / "kotu.zip"
    with zipfile.ZipFile(zp, "w") as zn:
        _arxiv_yaz(zn, {"uygulama": "baska", "surum": 1, "dosya_sayisi": 1})
    hedef = tmp_path / "geri"
    hedef.mkdir()
    ok, ileti, n = yedek.yedekten_geri_yukle(zp, hedef)
    assert not ok and "uygulama kimliği" in ileti and n == 0
    assert list(hedef.iterdir()) == []  # hiçbir şey yazılmadı


def test_g9_sayi_ve_surum_uyusmazligi_reddedilir(tmp_path):
    hedef = tmp_path / "geri2"
    hedef.mkdir()
    for manifest in ({"uygulama": "pdf-chat", "surum": 1, "dosya_sayisi": 999},
                     {"uygulama": "pdf-chat", "surum": 99, "dosya_sayisi": 1}):
        zp = tmp_path / "k.zip"
        with zipfile.ZipFile(zp, "w") as zn:
            _arxiv_yaz(zn, manifest)
        ok, ileti, n = yedek.yedekten_geri_yukle(zp, hedef)
        assert not ok and n == 0
    assert list(hedef.iterdir()) == []


def test_g9_gercek_yedek_hala_kabul(tmp_path):
    data = tmp_path / "dd2"
    (data / "user").mkdir(parents=True)
    (data / "user" / "x.txt").write_text("veri")
    ok, yol, _n = yedek.yedek_olustur(data, tmp_path / "i.zip")
    assert ok
    hedef = tmp_path / "geri3"
    hedef.mkdir()
    ok2, ileti, n2 = yedek.yedekten_geri_yukle(yol, hedef)
    assert ok2 and n2 == 1
    assert (hedef / "user" / "x.txt").read_text() == "veri"
