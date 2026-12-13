"""Pinned model installation, interrupted downloads and offline selection."""
import hashlib
import importlib.util
import sys
import types
from pathlib import Path
import pytest
import pdfchat_models as m

spec = importlib.util.spec_from_file_location('install_fastembed_model', Path(__file__).resolve().parents[1] / 'scripts/install_fastembed_model.py')
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


def test_interrupted_download_resumes_and_atomic_verification(monkeypatch, tmp_path):
    content = b'abcdefghijklmnopqrstuvwxyz'; digest = hashlib.sha256(content).hexdigest()
    requests = []
    class Response:
        def __init__(self, data, status, start=0):
            self.data = data; self.status = status; self.headers = {'Content-Range': f'bytes {start}-{len(content)-1}/{len(content)}'}
            self.broken = status == 200
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def read(self, _):
            if self.broken and len(self.data) <= len(content)-7:
                raise OSError('connection dropped')
            if not self.data: return b''
            n = 7 if self.broken else len(self.data)
            out, self.data = self.data[:n], self.data[n:]
            return out
    def urlopen(req, timeout):
        offset = int(req.headers.get('Range', 'bytes=0-').split('=')[1].split('-')[0]); requests.append(offset)
        return Response(content[offset:], 206 if offset else 200, offset)
    monkeypatch.setattr(installer.urllib.request, 'urlopen', urlopen)
    monkeypatch.setattr(installer.time, 'sleep', lambda x: None)
    installer.install_file(tmp_path, 'test.bin', len(content), digest, 3)
    assert requests == [0, 7] and (tmp_path/'test.bin').read_bytes() == content
    assert not (tmp_path/'test.bin.part').exists()
    requests.clear(); installer.install_file(tmp_path, 'test.bin', len(content), digest, 3)
    assert not requests


def test_server_ignoring_range_restarts_instead_of_appending(monkeypatch, tmp_path):
    content=b'complete file'; (tmp_path/'x.part').write_bytes(b'comp')
    digest=hashlib.sha256(content).hexdigest()
    class Response:
        status=200; headers={}
        def __init__(self): self.data=content
        def __enter__(self): return self
        def __exit__(self,*a): pass
        def read(self,n): d=self.data; self.data=b''; return d
    monkeypatch.setattr(installer.urllib.request, 'urlopen', lambda req, timeout: Response())
    installer.install_file(tmp_path, 'x', len(content), digest, 1)
    assert (tmp_path/'x').read_bytes() == content


def test_bad_checksum_keeps_existing_file_and_never_promotes_corrupt(monkeypatch, tmp_path):
    (tmp_path/'x').write_bytes(b'prior')
    class Response:
        status=200; headers={}
        def __enter__(self): return self
        def __exit__(self,*a): pass
        def __init__(self): self.data=b'wrong'
        def read(self,n): d=self.data; self.data=b''; return d
    monkeypatch.setattr(installer.urllib.request, 'urlopen', lambda *a, **k: Response())
    with pytest.raises(RuntimeError): installer.install_file(tmp_path, 'x', 5, hashlib.sha256(b'right').hexdigest(), 1)
    assert (tmp_path/'x').read_bytes() == b'prior'


def test_bundled_model_is_selected_offline_for_all_default_uses(monkeypatch, tmp_path):
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(tmp_path / 'sys'))
    monkeypatch.setenv('PDFCHAT_BUNDLED_FASTEMBED', str(tmp_path))
    monkeypatch.setenv('FASTEMBED_CACHE_DIR', str(tmp_path / 'cache'))
    monkeypatch.setenv('PDFCHAT_AUTO_DOWNLOAD', '1')
    monkeypatch.setattr(m, 'BUNDLED_FILES', {'model_optimized.onnx': 4, 'tokenizer.json': 3})
    (tmp_path/'model_optimized.onnx').write_bytes(b'mock'); (tmp_path/'tokenizer.json').write_bytes(b'tok')
    calls=[]
    class Embedding:
        def __init__(self, **kw): calls.append(kw)
        def embed(self, texts): return iter([[0.0]*384])
    monkeypatch.setitem(sys.modules, 'fastembed', types.SimpleNamespace(TextEmbedding=Embedding))
    assert m.ensure_fastembed() == 'yerleşik, çevrimdışı doğrulandı'
    # Gömülü veri kuralı: model kullanıcı verisine bir kez kopyalanır (kalıcıdır).
    kopya = tmp_path/'sys'/'models'/'fastembed-pinned'
    assert (kopya/'model_optimized.onnx').read_bytes() == b'mock'
    assert calls[0]['specific_model_path'] == str(kopya) and calls[0]['local_files_only'] is True
    assert m.fastembed_kwargs()['specific_model_path'] == str(kopya)
    # A different configured model must not load MiniLM's ONNX as if it matched.
    assert 'specific_model_path' not in m.fastembed_kwargs('custom/model')
    # Gömülü kaynak bozulsa bile geçerli veri kopyası kullanılmaya devam eder.
    (tmp_path/'tokenizer.json').write_bytes(b'broken')
    assert m.fastembed_kwargs()['specific_model_path'] == str(kopya)
    # Kopya da bozulur ve kaynak bozuksa açık hata verilir.
    (kopya/'tokenizer.json').write_bytes(b'broken')
    with pytest.raises(RuntimeError, match='eksik/bozuk'): m.fastembed_kwargs()


def test_bundled_model_copy_status_and_unwritable_data_falls_back(monkeypatch, tmp_path):
    """Çözümleme durumu: 'kopyalandı' → sonraki çağrı 'yüklü'; veri yazılamazsa 'yerleşik'."""
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(tmp_path / 'sys'))
    monkeypatch.setattr(m, 'BUNDLED_FILES', {'model_optimized.onnx': 4, 'tokenizer.json': 3})
    kaynak = tmp_path / 'kaynak'; kaynak.mkdir()
    (kaynak / 'model_optimized.onnx').write_bytes(b'mock')
    (kaynak / 'tokenizer.json').write_bytes(b'tok')
    monkeypatch.setenv('PDFCHAT_BUNDLED_FASTEMBED', str(kaynak))
    dizin, durum = m.resolve_bundled_fastembed()
    assert durum == 'kopyalandı' and dizin == tmp_path / 'sys' / 'models' / 'fastembed-pinned'
    dizin2, durum2 = m.resolve_bundled_fastembed()
    assert durum2 == 'yüklü' and dizin2 == dizin
    # Hedef yazılamaz/bozuksa kopyalama engellenir; gömülü kaynak doğrudan kullanılır.
    ro = tmp_path / 'ro' / 'models'; ro.mkdir(parents=True)
    (ro / 'fastembed-pinned').write_bytes(b'dosya-dizin-degil')
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(tmp_path / 'ro'))
    dizin3, durum3 = m.resolve_bundled_fastembed()
    assert durum3 == 'yerleşik' and dizin3 == kaynak


def test_app_preloader_does_not_load_extra_onnx_session_for_baked_model(monkeypatch):
    import pdf_chat_app_v44 as app
    monkeypatch.setenv('PDFCHAT_BUNDLED_FASTEMBED', '/bundle')
    calls=[]
    monkeypatch.setattr(m, 'fastembed_kwargs', lambda: calls.append('check') or {})
    monkeypatch.setattr(m, 'resolve_bundled_fastembed', lambda: (None, 'yüklü'))
    monkeypatch.setattr(m, 'ensure_fastembed', lambda *a: pytest.fail('unnecessary second ONNX session'))
    p = app.SystemDataPreloader(); p._check_and_download_fastembed()
    assert calls == ['check'] and p.results['FastEmbed ONNX'].startswith('yüklü')


def test_app_preloader_first_run_reports_kopyalandi(monkeypatch, tmp_path):
    """İlk koşu: model veriye kopyalanır ve durum 'kopyalandı' raporlanır.

    Regresyon: fastembed_kwargs içinden gelen ikinci çözümleme ilk
    çağrının 'kopyalandı' durumunu maskeliyordu (2026-11-09 kullanıcı
    günlüğünde ilk koşuda 'yüklü' görüldü).
    """
    import pdf_chat_app_v44 as app
    sysdir = tmp_path / 'sys'
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(sysdir))
    monkeypatch.setattr(m, 'BUNDLED_FILES', {'model_optimized.onnx': 4, 'tokenizer.json': 3})
    kaynak = tmp_path / 'kaynak'; kaynak.mkdir()
    (kaynak / 'model_optimized.onnx').write_bytes(b'mock')
    (kaynak / 'tokenizer.json').write_bytes(b'tok')
    monkeypatch.setenv('PDFCHAT_BUNDLED_FASTEMBED', str(kaynak))
    cagrilar = []
    gercek = m.resolve_bundled_fastembed

    def sayan():
        cagrilar.append(1)
        return gercek()

    monkeypatch.setattr(m, 'resolve_bundled_fastembed', sayan)
    p = app.SystemDataPreloader()
    p._check_and_download_fastembed()
    assert p.results['FastEmbed ONNX'] == 'kopyalandı (data/system/models/fastembed-pinned)'
    assert (sysdir / 'models' / 'fastembed-pinned' / 'model_optimized.onnx').read_bytes() == b'mock'


def test_incomplete_download_remains_available_for_next_run(monkeypatch, tmp_path):
    content=b'abcdefghijklmnopqrstuvwxyz'; digest=hashlib.sha256(content).hexdigest(); calls=[]
    class Response:
        def __init__(self, offset):
            self.data=content[offset:]; self.status=206 if offset else 200
            self.headers={'Content-Range':f'bytes {offset}-{len(content)-1}/{len(content)}'}
            self.first=offset==0
        def __enter__(self): return self
        def __exit__(self,*a): pass
        def read(self,n):
            if self.first and len(self.data)==len(content)-5: raise OSError('disconnected')
            d=self.data[:5] if self.first else self.data; self.data=self.data[len(d):]; return d
    def get(req,timeout):
        offset=int(req.headers.get('Range','bytes=0-').split('=')[1].split('-')[0]); calls.append(offset); return Response(offset)
    monkeypatch.setattr(installer.urllib.request,'urlopen',get)
    with pytest.raises(RuntimeError): installer.install_file(tmp_path,'x',len(content),digest,1)
    assert (tmp_path/'x.part').read_bytes() == content[:5]
    installer.install_file(tmp_path,'x',len(content),digest,1)
    assert calls == [0,5] and (tmp_path/'x').read_bytes() == content


def test_legacy_partial_is_copied_and_preserved_then_resumed(monkeypatch, tmp_path):
    content=b'abcdefghijklmnopqrstuvwxyz'; digest=hashlib.sha256(content).hexdigest()
    old=tmp_path/'legacy'/'models--qdrant--paraphrase-multilingual-MiniLM-L12-v2-onnx-Q'/'blobs'
    old.mkdir(parents=True); source=old/(digest+'.incomplete'); source.write_bytes(content[:7])
    new=tmp_path/'new'; new.mkdir()
    assert installer.import_legacy_blob(new,tmp_path/'legacy','x',len(content),digest)
    assert source.read_bytes()==content[:7] and (new/'x.part').read_bytes()==content[:7]
    offsets=[]
    class Response:
        status=206; headers={'Content-Range':f'bytes 7-{len(content)-1}/{len(content)}'}
        def __init__(self): self.data=content[7:]
        def __enter__(self): return self
        def __exit__(self,*a): pass
        def read(self,n): d=self.data; self.data=b''; return d
    def get(req,timeout): offsets.append(req.headers['Range']); return Response()
    monkeypatch.setattr(installer.urllib.request,'urlopen',get)
    installer.install_file(new,'x',len(content),digest,1)
    assert offsets==['bytes=7-'] and (new/'x').read_bytes()==content
    assert source.read_bytes()==content[:7]


def test_existing_partial_not_overwritten_by_legacy(tmp_path):
    old=tmp_path/'legacy'/'models--qdrant--paraphrase-multilingual-MiniLM-L12-v2-onnx-Q'/'blobs'
    old.mkdir(parents=True); (old/('a'*64+'.incomplete')).write_bytes(b'legacy')
    new=tmp_path/'new'; new.mkdir(); (new/'x.part').write_bytes(b'ours')
    assert not installer.import_legacy_blob(new,tmp_path/'legacy','x',10,'a'*64)
    assert (new/'x.part').read_bytes()==b'ours'


def _sahte_spacy(monkeypatch, tmp_path):
    """Gerçek xx_sent_ud_sm yerine sahte kaynak paket + sahte spacy.load.

    Sistem python3'ünde gerçek model olmayabilir; kopyalama davranışı
    için yalnız config.cfg/meta.json'lu bir dizin ve cümle üreten
    sahte bir yükleyici yeterli.
    """
    paket = tmp_path / 'pkg' / 'xx_sent_ud_sm'
    surum = paket / 'xx_sent_ud_sm-3.8.0'
    surum.mkdir(parents=True)
    (paket / '__init__.py').write_text('')
    (surum / 'config.cfg').write_text('[nlp]')
    (surum / 'meta.json').write_text('{}')
    sahte_paket = types.ModuleType('xx_sent_ud_sm')
    sahte_paket.__file__ = str(paket / '__init__.py')
    monkeypatch.setitem(sys.modules, 'xx_sent_ud_sm', sahte_paket)
    yuklenenler = []

    class SahteNlp:
        def __call__(self, _metin):
            return types.SimpleNamespace(sents=['cümle'])

    def yukle(ad):
        yuklenenler.append(ad)
        return SahteNlp()

    mod = types.ModuleType('spacy')
    mod.load = yukle
    mod.util = types.SimpleNamespace(get_installed_models=lambda: ['xx_sent_ud_sm'])
    monkeypatch.setitem(sys.modules, 'spacy', mod)
    monkeypatch.setitem(sys.modules, 'spacy.util', mod.util)
    return yuklenenler


def test_spacy_model_copied_to_data_then_reused(monkeypatch, tmp_path):
    """data taşınabilirliği: spaCy modeli site-packages'tan veriye kopyalanır.

    data/system/spacy/xx_sent_ud_sm kalıcıdır; ikinci çağrı 'yüklü' der ve
    model o kopyadan yüklenip cümle üretir.
    """
    yuklenenler = _sahte_spacy(monkeypatch, tmp_path)

    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(tmp_path / 'sys'))
    dizin, durum = m.resolve_spacy_model()
    assert durum == 'kopyalandı'
    assert dizin == tmp_path / 'sys' / 'spacy' / 'xx_sent_ud_sm'
    assert (dizin / 'meta.json').is_file() and (dizin / 'config.cfg').is_file()
    dizin2, durum2 = m.resolve_spacy_model()
    assert durum2 == 'yüklü' and dizin2 == dizin
    assert m.ensure_spacy() == 'yüklü'
    assert yuklenenler == [str(dizin)]


def test_ensure_spacy_uses_data_copy(monkeypatch, tmp_path):
    _sahte_spacy(monkeypatch, tmp_path)
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(tmp_path / 'sys'))
    assert m.ensure_spacy() == 'kopyalandı'
    assert m.ensure_spacy() == 'yüklü'


def test_tiktoken_blob_copied_to_data_and_env_repointed(monkeypatch, tmp_path):
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(tmp_path / 'sys'))
    kaynak = tmp_path / 'img'; kaynak.mkdir()
    (kaynak / m.TIKTOKEN_BLOB).write_bytes(b'cl100k-verisi')
    dizin, durum = m.resolve_tiktoken_cache(str(kaynak))
    assert durum == 'kopyalandı'
    assert (Path(dizin) / m.TIKTOKEN_BLOB).read_bytes() == b'cl100k-verisi'
    # Veride blob varken kaynak gerekmez; 'yüklü' ile çözülür.
    assert m.resolve_tiktoken_cache(None) == (dizin, 'yüklü')
    # Kaynakta blob yoksa (taze veri diziniyle) env dokunulmaz: 'yok'.
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR', str(tmp_path / 'sys2'))
    ozel = tmp_path / 'ozel'; ozel.mkdir()
    assert m.resolve_tiktoken_cache(str(ozel)) == (str(ozel), 'yok')


def test_app_import_repoints_tiktoken_cache_to_data():
    src = (Path(__file__).resolve().parents[1] / 'src' / 'pdf_chat_app_v44.py').read_text(encoding='utf-8')
    assert 'resolve_tiktoken_cache' in src
    assert 'os.environ["TIKTOKEN_CACHE_DIR"] = _tiktoken_dir' in src
