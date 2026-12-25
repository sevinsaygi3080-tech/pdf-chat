"""NLTK and FastEmbed cache setup used by the application and Docker commands.

All downloads are explicit, fail visibly, and go to a writable user data directory.
"""
from __future__ import annotations

import logging
import os
import shutil
import stat
import tempfile
import threading
import zipfile
from pathlib import Path

log = logging.getLogger(__name__)

# HTTP üzerinden indirme container dosya sistemlerinde daha taşınabilirdir.
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")

VARSAYILAN_MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
# Aday-210b: Türkçe-güçlü model A/B seçimi için env geçersiz kılması.
# Varsayılan değişmez; gömülü model yolu yalnız VARSAYILAN_MODEL_NAME için kullanılır.
MODEL_NAME = (os.environ.get("PDFCHAT_EMBEDDING_MODEL") or VARSAYILAN_MODEL_NAME).strip()


def system_dir() -> Path:
    # env → PDFCHAT_DATA_DIR/../system → XDG_DATA_HOME yedeği.
    # Path.home() yedeği kalmamalı: testler HOME'u geçici klasöre
    # çevirse de bu yol yalnız gerçek düzenle hizalanır (madde-8).
    env = os.environ.get('PDFCHAT_SYSTEM_DIR')
    if env:
        return Path(env)
    data = os.environ.get('PDFCHAT_DATA_DIR')
    if data:
        return Path(data).expanduser().parent / 'system'
    xdg = os.environ.get('XDG_DATA_HOME') or str(Path.home() / '.local/share')
    return Path(xdg).expanduser() / 'pdf-chat/data/system'


def nltk_dir() -> Path:
    return Path(os.environ.get('NLTK_DATA') or system_dir() / 'nltk_data')


def fastembed_dir() -> Path:
    return Path(os.environ.get('FASTEMBED_CACHE_DIR') or system_dir() / 'fastembed')


_NLTK_PACKAGE_SUBDIR = {'punkt_tab': 'tokenizers', 'stopwords': 'corpora'}

# Dockerfile/AppDir ile aynı: cl100k_base kodlama dosyasının tiktoken önbellek adı.
TIKTOKEN_BLOB = '9b5ad71b2ce5302211f9c61530b329a4922fc6a4'


def tiktoken_cache_dir() -> Path:
    """tiktoken önbelleğinin kullanıcı verisindeki kalıcı konumu (data kuralı)."""
    return system_dir() / 'tiktoken_cache'


def resolve_tiktoken_cache(bundled_dir: str | None) -> tuple[str | None, str]:
    """Gömülü tiktoken blob'unu kullanıcı verisine kopyalayıp çözer.

    Öncelik: veri kopyası ('yüklü') > gömülü dizinden bir kez kopyalama
    ('kopyalandı') > kaynak yoksa ('yok', çağıran mevcut dizini kullanır) >
    kopyalama engellendiyse gömülü ('yerleşik'). Blob yoksa indirme yapılmaz;
    tiktoken kendi davranışında kalır.
    """
    target = tiktoken_cache_dir()
    if (target / TIKTOKEN_BLOB).is_file():
        return str(target), 'yüklü'
    if not bundled_dir:
        return None, 'yok'
    blob = Path(bundled_dir) / TIKTOKEN_BLOB
    if not blob.is_file():
        return str(bundled_dir), 'yok'
    try:
        target.mkdir(parents=True, exist_ok=True)
        if not os.access(target, os.W_OK):
            raise OSError('tiktoken önbellek dizini yazılabilir değil')
        shutil.copy2(blob, target / TIKTOKEN_BLOB)
        return str(target), 'kopyalandı'
    except OSError:
        return str(bundled_dir), 'yerleşik'


# tiktoken cl100k_base: Dockerfile'daki pinlerin birebir aynısı; gömülü
# blob yokken pinli birincil + Drive aynası zinciri kullanılır.
TIKTOKEN_KAYNAK_URL = 'https://openaipublic.blob.core.windows.net/encodings/cl100k_base.tiktoken'
TIKTOKEN_AYNA_URL = 'https://drive.usercontent.google.com/download?id=1hhl2eFpON08nYGOpSsAnIZlYxWwLjO5w&export=download&confirm=t'
TIKTOKEN_SHA256 = '223921b76ee99bde995b7ff738513eef100fb51d18c93597a113bcffe865b2a7'
TIKTOKEN_BOYUT = 1681126


def ensure_tiktoken_blob(download: bool = True) -> str:
    """cl100k_base blob'unu veri önbelleğine getirir (pinli birincil + ayna).

    'yüklü' (blob zaten data'da) / 'yok (isteğe bağlı…)' (download=False) /
    'indirildi' / 'yok (indirme başarısız…)'. Ağ hatasında tiktoken kendi
    davranışına bırakılır (açılış asla bloklanmaz).
    """
    target = tiktoken_cache_dir()
    if (target / TIKTOKEN_BLOB).is_file():
        return 'yüklü'
    if not download:
        return 'yok (isteğe bağlı; ilk kullanımda gerektiğinde iner)'
    try:
        from pdfchat_ayna import pinli_indir as _pinli_indir, AynaHata as _AynaHata
    except ImportError:
        return 'yok (ayna modülü yok)'
    try:
        target.mkdir(parents=True, exist_ok=True)
        _pinli_indir(target / TIKTOKEN_BLOB, TIKTOKEN_SHA256, TIKTOKEN_BOYUT,
                     [TIKTOKEN_KAYNAK_URL, TIKTOKEN_AYNA_URL])
        return 'indirildi'
    except (_AynaHata, OSError) as exc:
        log.debug('tiktoken blob ayna indirmesi başarısız: %s', type(exc).__name__)
        return 'yok (indirme başarısız; tiktoken kendi yedeğini kullanabilir)'


# The same pinned revision is installed by scripts/install_fastembed_model.py.
BUNDLED_FILES = {
    'config.json': 673, 'special_tokens_map.json': 964, 'tokenizer_config.json': 1416,
    'tokenizer.json': 17083009, 'model_optimized.onnx': 235052644,
}


def _env_thread_count() -> int:
    """PDFCHAT_EMBEDDING_THREADS ortam değişkeni; geçersizse 2, aralık 1..16."""
    raw = os.environ.get('PDFCHAT_EMBEDDING_THREADS', '').strip()
    if raw:
        try:
            return max(1, min(16, int(raw)))
        except ValueError:
            pass
    return 2


_BUNDLED_COPY_LOCK = threading.Lock()


def bundled_fastembed_copy_dir() -> Path:
    """Gömülü FastEmbed modelinin kullanıcı verisine kopyalandığı kalıcı konum.

    Docker ve AppImage aynı yeri kullanır: data/system/models/fastembed-pinned.
    """
    return system_dir() / 'models' / 'fastembed-pinned'


def _first_invalid_bundled_file(directory: Path) -> str | None:
    """BUNDLED_FILES boyut koşulunu bozan ilk dosya adı; hepsi geçerliyse None."""
    for name, size in BUNDLED_FILES.items():
        try:
            file = directory / name
            if not file.is_file() or file.stat().st_size != size:
                return name
        except OSError:
            return name
    return None


def resolve_bundled_fastembed() -> tuple[Path | None, str]:
    """Gömülü FastEmbed modelini kullanıcı verisine kopyalayıp çözer.

    Öncelik: veri kopyası ('yüklü') > gömülüden bir kez kopyalama
    ('kopyalandı') > kopyalama engellendiyse imaj içi doğrudan ('yerleşik').
    PDFCHAT_BUNDLED_FASTEMBED yoksa (eski HF-önbellek kurulumu) (None, 'yok').
    Kopya içerikle özdeş olduğu için embedding kimliği ve disk cache
    değişmez; dosyalar data/system/models/fastembed-pinned altında kalıcıdır.
    """
    target = bundled_fastembed_copy_dir()
    if _first_invalid_bundled_file(target) is None:
        return target, 'yüklü'
    source_raw = os.environ.get('PDFCHAT_BUNDLED_FASTEMBED', '')
    if not source_raw:
        return None, 'yok'
    source = Path(source_raw)
    if _first_invalid_bundled_file(source) is not None:
        # Bozuk kaynak: fastembed_kwargs çağıranı 'eksik/bozuk' ile uyarır.
        return source, 'bozuk'
    with _BUNDLED_COPY_LOCK:
        if _first_invalid_bundled_file(target) is None:
            return target, 'yüklü'
        tmp = target.parent / '.fastembed-pinned.tmp'
        try:
            shutil.rmtree(tmp, ignore_errors=True)
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp.mkdir(parents=True, exist_ok=True)
            for name in BUNDLED_FILES:
                shutil.copy2(source / name, tmp / name)
            shutil.rmtree(target, ignore_errors=True)
            os.replace(tmp, target)
            return target, 'kopyalandı'
        except OSError:
            shutil.rmtree(tmp, ignore_errors=True)
            return source, 'yerleşik'


def fastembed_kwargs(model_name: str = MODEL_NAME, threads: int | None = None) -> dict:
    """Resolve the packaged model first; legacy installations keep persistent HF cache."""
    result = {'model_name': model_name,
              'threads': threads if threads and int(threads) > 0 else _env_thread_count(),
              'cache_dir': str(fastembed_dir()),
              'local_files_only': os.environ.get('PDFCHAT_AUTO_DOWNLOAD', '1') == '0'}
    if model_name == VARSAYILAN_MODEL_NAME:
        # Gömülü model önce kullanıcı verisine bir kez kopyalanır (kalıcıdır);
        # kopya varsa imaj/AppImage silinse de model veri dizininden yaşar.
        directory, _status = resolve_bundled_fastembed()
        if directory is not None:
            invalid = _first_invalid_bundled_file(directory)
            if invalid is not None:
                raise RuntimeError(f'Yerleşik FastEmbed modeli eksik/bozuk: {invalid}; imajı yeniden oluşturun')
            result['specific_model_path'] = str(directory)
            result['local_files_only'] = True
    return result


def prepare_nltk_data_dir(package: str) -> Path:
    """Tighten only our managed NLTK tree, without following symlinks or chown.

    NLTK 3.10+ refuses directories and files writable by group/other, and
    files owned by an unrelated uid. Do not alter custom path permissions.
    """
    dest = nltk_dir()
    default = system_dir() / 'nltk_data'
    managed = os.path.abspath(str(dest)) == os.path.abspath(str(default))
    if dest.is_symlink():
        raise RuntimeError(f'NLTK veri dizini sembolik bağlantı: {dest}; güvenli gerçek dizin kullanın')
    # Check before mkdir too: a symlinked parent may lead outside the project.
    if os.name == 'posix' and managed and dest.resolve() != Path(os.path.abspath(str(dest))):
        if not dest.is_dir():
            raise RuntimeError(f'NLTK yolu sembolik bağlantılı bir üst dizinden geçiyor: {dest}')
        return dest
    dest.mkdir(mode=0o700, parents=True, exist_ok=True)
    if os.name != 'posix' or not managed:
        return dest

    uid = os.geteuid()
    def inspect(path: Path) -> None:
        st = path.lstat()
        if stat.S_ISLNK(st.st_mode):
            # Never chmod a symlink's target; reject foreign-owned links.
            if st.st_uid not in (uid, 0):
                raise PermissionError(f'NLTK bağlantısının sahibi farklı: {path} (uid={st.st_uid}, siz={uid})')
            return
        if st.st_uid not in (uid, 0):
            raise PermissionError(f'NLTK dosyasının sahibi farklı: {path} (uid={st.st_uid}, siz={uid}); sahiplik ve izinleri kontrol edin')
        if st.st_mode & 0o022:
            if st.st_uid != uid:
                raise PermissionError(f'NLTK yolu grup/diğer kullanıcılarca yazılabilir ve size ait değil: {path}; sahiplik ve izinleri kontrol edin')
            # No recursive chmod outside this tree, no owner change, no link traversal.
            os.chmod(path, stat.S_IMODE(st.st_mode) & ~0o022, follow_symlinks=False)

    inspect(dest)
    # Only the requested app-managed corpus and its direct parent/archive.
    subdir = _NLTK_PACKAGE_SUBDIR.get(package)
    if not subdir:
        return dest
    parent = dest / subdir
    if not parent.exists() and not parent.is_symlink():
        return dest
    if parent.is_symlink():
        raise RuntimeError(f'NLTK alt dizini sembolik bağlantı: {parent}; güvenli gerçek dizin kullanın')
    inspect(parent)
    archive = parent / (package + '.zip')
    if archive.exists() or archive.is_symlink():
        inspect(archive)
    corpus = parent / package
    if corpus.is_symlink():
        raise RuntimeError(f'NLTK veri dizini sembolik bağlantı: {corpus}; güvenli gerçek dizin kullanın')
    if corpus.exists():
        inspect(corpus)
        def walk_error(exc):
            raise exc
        for root, directories, files in os.walk(corpus, topdown=True, followlinks=False, onerror=walk_error):
            for name in directories + files:
                inspect(Path(root) / name)
    return dest


def bundled_nltk_root() -> Path | None:
    """İmaj/AppImage içinde gömülü NLTK veri kökü (yoksa None).

    Docker'da PDFCHAT_BUNDLED_NLTK_DATA=/usr/local/share/pdfchat/nltk-data,
    AppImage'da AppRun aynı klasörü $HERE/usr/share/pdfchat/nltk-data olarak
    ayarlar. Çalışma anında ağ indirmesi yerine buradan kopyalanır.
    """
    path = os.environ.get('PDFCHAT_BUNDLED_NLTK_DATA', '')
    directory = Path(path) if path else None
    return directory if directory is not None and directory.is_dir() else None


def _copy_bundled_nltk_package(bundled: Path, dest: Path, package: str) -> bool:
    """Gömülü paket ağacını yönetilen nltk_data altına bir kez kopyalar."""
    subdir = _NLTK_PACKAGE_SUBDIR.get(package)
    source = bundled / subdir / package if subdir else None
    if source is None or not source.is_dir():
        return False
    target = dest / subdir / package
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, target, dirs_exist_ok=True)
    return True


# İkinci kaynak (Drive aynası) — Dockerfile'daki pinlerin birebir aynısı;
# tests/test_ikinci_kaynaklar.py çapraz pin eşliğini denetler.
NLTK_AYNA_ZIPLERI = {
    'punkt_tab': {
        'kaynaklar': [
            'https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/tokenizers/punkt_tab.zip',
            'https://drive.usercontent.google.com/download?id=1GtBkJSV3MVKUMDFDJDfPksClL93olHBX&export=download&confirm=t',
        ],
        'sha256': 'e57f64187974277726a3417ca6f181ec5403676c717672eef6a748a7b20e0106',
        'boyut': 4319076,
        'alt': 'tokenizers',
    },
    'stopwords': {
        'kaynaklar': [
            'https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/corpora/stopwords.zip',
            'https://drive.usercontent.google.com/download?id=1Gxg8SjfADUyS1BKDGH4Xsmzvg0WpkMll&export=download&confirm=t',
        ],
        'sha256': '48c0e52d8b52546e827f53761fb30300c0ab94f70660d28bd65ba0a86270946b',
        'boyut': 37733,
        'alt': 'corpora',
    },
}


def _nltk_aynadan_kopyala(package: str, dest: Path) -> bool:
    """Pinli NLTK zip'ini birincil/ayna zincirinden indirip data altına açar.

    Gömülü kopya yokken nltk.download'in (pinsiz sunucu) ÖNÜNDE tercih edilir:
    her iki kaynak da SHA-256 pinli olduğu için içerik garantilidir.
    """
    bilgi = NLTK_AYNA_ZIPLERI.get(package)
    if not bilgi:
        return False
    try:
        from pdfchat_ayna import pinli_indir as _pinli_indir
    except ImportError:
        return False
    try:
        with tempfile.TemporaryDirectory(prefix='pdfchat-nltk-ayna-') as gecici:
            hedef_zip = Path(gecici) / f'{package}.zip'
            _pinli_indir(hedef_zip, bilgi['sha256'], bilgi['boyut'], bilgi['kaynaklar'])
            with zipfile.ZipFile(hedef_zip) as zf:
                zf.extractall(dest / bilgi['alt'])
        log.info('NLTK %s ayna/birincil zincirden indirildi (pinli)', package)
        return True
    except Exception as exc:
        log.debug('NLTK %s ayna indirmesi atlandı: %s', package, type(exc).__name__)
        return False


def ensure_nltk_resource(package: str, resource: str, download: bool = True) -> str:
    import nltk
    dest = prepare_nltk_data_dir(package)
    root = str(dest)
    if root not in nltk.data.path:
        nltk.data.path.insert(0, root)

    def var(yol: str) -> bool:
        """Aramadan önce izinleri onarır: kopya ve indirme 775/664 açabilir."""
        prepare_nltk_data_dir(package)
        try:
            nltk.data.find(resource, paths=[yol])
            return True
        except LookupError:
            return False

    if var(root):
        return 'yüklü'
    bundled = bundled_nltk_root()
    if bundled is not None:
        # Gömülü kopyadan bir kez kopyala (ağ kullanılmaz). Kopyalama
        # engellenirse gömülü veri salt-okunur kullanılır.
        try:
            copied = _copy_bundled_nltk_package(bundled, dest, package)
        except OSError:
            copied = False
        if var(root):
            return 'kopyalandı'
        if not copied:
            if str(bundled) not in nltk.data.path:
                nltk.data.path.insert(0, str(bundled))
            if var(str(bundled)):
                return 'yerleşik'
    if not download:
        raise RuntimeError(f'NLTK {package} bulunamadı')
    # Pinli birincil + Drive aynası zinciri önce denenir; nltk.download
    # (pinsiz sunucu) yalnız bu başarısızsa son çare olarak kalır.
    if _nltk_aynadan_kopyala(package, dest) or nltk.download(
            package, download_dir=root, quiet=True, raise_on_error=True):
        prepare_nltk_data_dir(package)  # indirme yeni klasörleri umask ile açar
        nltk.data.find(resource, paths=[root])
        return 'indirildi'
    raise RuntimeError(f'NLTK {package} indirmesi başarısız')


def ensure_nltk(download: bool = True) -> str:
    return ensure_nltk_resource('punkt_tab', 'tokenizers/punkt_tab/turkish/', download)


def ensure_stopwords(download: bool = True) -> str:
    return ensure_nltk_resource('stopwords', 'corpora/stopwords/turkish', download)


def spacy_model_dir() -> Path:
    """spaCy modelinin kullanıcı verisindeki kalıcı konumu (data kuralı)."""
    return system_dir() / 'spacy' / 'xx_sent_ud_sm'


def _valid_spacy_model(path: Path) -> bool:
    return (path / 'config.cfg').is_file() and (path / 'meta.json').is_file()


def bundled_spacy_source() -> Path | None:
    """İmaj/AppImage içindeki site-packages model dizini (yoksa None).

    Wheel düzeni paket içi sürüm dizinini kullanır
    (xx_sent_ud_sm/xx_sent_ud_sm-3.8.0/ → config.cfg); doğrudan paket
    dizininde config.cfg varsa o da kabul edilir.
    """
    try:
        import xx_sent_ud_sm as _pkg
    except Exception:
        return None
    file = getattr(_pkg, '__file__', '')
    if not file:
        return None
    package = Path(file).parent
    if _valid_spacy_model(package):
        return package
    try:
        for child in sorted(package.iterdir()):
            if child.is_dir() and _valid_spacy_model(child):
                return child
    except OSError:
        pass
    return None


_SPACY_COPY_LOCK = threading.Lock()


def resolve_spacy_model() -> tuple[Path | None, str]:
    """spaCy modelini kullanıcı verisine kopyalayıp çözer (FastEmbed kuralı).

    Öncelik: veri kopyası ('yüklü') > site-packages'tan bir kez kopyalama
    ('kopyalandı') > kopyalama engellendiyse imaj içi ('yerleşik').
    data/system/spacy/xx_sent_ud_sm kalıcıdır; data klasörü taşındığında
    model de onunla taşınır ve oradan doğrulanarak yüklenir.
    """
    target = spacy_model_dir()
    if _valid_spacy_model(target):
        return target, 'yüklü'
    source = bundled_spacy_source()
    if source is None:
        return None, 'yok'
    with _SPACY_COPY_LOCK:
        if _valid_spacy_model(target):
            return target, 'yüklü'
        tmp = target.parent / '.xx_sent_ud_sm.tmp'
        try:
            shutil.rmtree(tmp, ignore_errors=True)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(source, tmp)
            shutil.rmtree(target, ignore_errors=True)
            os.replace(tmp, target)
            return target, 'kopyalandı'
        except OSError:
            shutil.rmtree(tmp, ignore_errors=True)
            return source, 'yerleşik'


def ensure_spacy() -> str:
    try:
        import spacy
    except ImportError:
        return 'yok (bu çalıştırmada spaCy paketi yok; cümle bölme regex ile)'
    model_dir, status = resolve_spacy_model()
    if model_dir is not None and status in ('yüklü', 'kopyalandı'):
        # Model must actually tokenize a sentence, not merely contain a meta.json.
        nlp = spacy.load(str(model_dir))
        if list(nlp('Bu bir deneme.').sents):
            return status
    try:
        kurulu = list(spacy.util.get_installed_models())
    except Exception:
        kurulu = []
    if 'xx_sent_ud_sm' not in kurulu:
        return 'yok (bu çalıştırmada xx_sent_ud_sm modeli yok; cümle bölme regex ile)'
    nlp = spacy.load('xx_sent_ud_sm')
    if not list(nlp('Bu bir deneme.').sents):
        raise RuntimeError('spaCy modeli cümle üretemedi')
    return 'yüklü (imaj/AppImage)'


def ensure_fastembed(download: bool = True) -> str:
    try:
        from fastembed import TextEmbedding
    except ImportError:
        return 'yok (bu çalıştırmada fastembed paketi yok; arama sözcük tabanlı)'
    cache = fastembed_dir()
    cache.mkdir(parents=True, exist_ok=True)
    if os.environ.get('PDFCHAT_BUNDLED_FASTEMBED'):
        model = TextEmbedding(**fastembed_kwargs())
        vector = next(iter(model.embed(['Türkçe test cümlesi.'])), None)
        if vector is None or len(vector) != 384:
            raise RuntimeError('Yerleşik FastEmbed model doğrulaması başarısız')
        return 'yerleşik, çevrimdışı doğrulandı'
    if download and not any(cache.iterdir()):
        # Boş önbellekte gereksiz offline denemesi FastEmbed'in ERROR logu üretir.
        model = TextEmbedding(model_name=MODEL_NAME, cache_dir=str(cache), threads=2)
        status = 'indirildi'
    else:
        try:
            model = TextEmbedding(model_name=MODEL_NAME, cache_dir=str(cache), threads=2,
                                  local_files_only=True)
            status = 'yüklü'
        except Exception as first:
            if not download:
                raise RuntimeError(f'FastEmbed modeli yerel önbellekte kullanılamıyor: {first}') from first
            model = TextEmbedding(model_name=MODEL_NAME, cache_dir=str(cache), threads=2)
            status = 'indirildi'
    vector = next(iter(model.embed(['Türkçe test cümlesi.'])), None)
    if vector is None or len(vector) == 0:
        raise RuntimeError('FastEmbed model doğrulaması boş vektör döndürdü')
    return status


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description='PDF Chat model kontrolü / kurulumu')
    parser.add_argument('--offline', action='store_true', help='İnternetten indirme yapma')
    args = parser.parse_args()
    failures = []
    for name, action in (
        ('NLTK punkt_tab', lambda: ensure_nltk(not args.offline)),
        ('NLTK stopwords', lambda: ensure_stopwords(not args.offline)),
        ('spaCy xx_sent_ud_sm', ensure_spacy),
        ('FastEmbed ONNX', lambda: ensure_fastembed(not args.offline)),
    ):
        try:
            print(f'{name}: {action()}', flush=True)
        except Exception as exc:
            failures.append(name)
            print(f'{name}: BAŞARISIZ: {type(exc).__name__}: {exc}', flush=True)
    if failures:
        raise SystemExit('Eksik/bozuk modeller: ' + ', '.join(failures))


if __name__ == '__main__':
    main()
