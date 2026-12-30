import copy
import gc
import os
import signal
import subprocess
import sys
import tempfile
import threading
import traceback
from pathlib import Path

try:
    import tkinter
except ModuleNotFoundError:
    tkinter = None

import pytest

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'src'))
# fitz→pymupdf uyumu: test süreçlerinde deprecation uyarısı basılmasın.
import pdfchat_fitz_compat

pdfchat_fitz_compat.uygula()


# Tk kökü yok edildikten sonra Tcl yorumlayıcısını ana evrede bırak.
# Aksi durumda işçi evresindeki çöp toplama yorumlayıcıyı silince
# Tcl_AsyncDelete ile süreç çöküyor. Yorumlayıcıya bir referans da
# saklanır; böylece arka plan işi bitince son Tk sarmalayıcısını işçi
# evresi serbest bıraksa bile Tcl yıkımı orada tetiklenmez.
_PDFCHAT_TK_YORUMLAYICILARI = []
if tkinter is not None and not getattr(tkinter.Tk.destroy, '_pdfchat_tk_guvenli', False):
    _ORIJINAL_TK_DESTROY = tkinter.Tk.destroy

    def _guvenli_tk_destroy(self):
        _ORIJINAL_TK_DESTROY(self)
        tk_app = getattr(self, 'tk', None)
        if tk_app is not None:
            _PDFCHAT_TK_YORUMLAYICILARI.append(tk_app)
            self.tk = None

    _guvenli_tk_destroy._pdfchat_tk_guvenli = True
    tkinter.Tk.destroy = _guvenli_tk_destroy

_test_data = tempfile.TemporaryDirectory(prefix='pdfchat-tests-')
# Gerçek eve yazmayı kapat: Path.home() ve ~ bu geçici klasörü görür.
# Test araçları .venv'de olmalı (ci_yerel.sh requirements-dev.txt kurar);
# kullanıcı sitesine (~/.local) PYTHONPATH sabitleme artık gerekmez.
os.environ['HOME'] = _test_data.name
# XDG_* doğrudan okunur; üst süreç gerçek eve şartlanmışsa testler
# yine oraya yazabilir. Silme yerine geçici klasöre al: kod yolları
# expanduser() ile HOME altına düşer, testler gerekirse kendi setenv'i
# ile üstüne yazabilir (bkz. test_data_layout_migration).
os.environ['XDG_CONFIG_HOME'] = str(Path(_test_data.name) / 'xdg-config')
os.environ['XDG_DATA_HOME'] = str(Path(_test_data.name) / 'xdg-data')
os.environ['PDFCHAT_DATA_DIR'] = str(Path(_test_data.name) / 'user')
os.environ['PDFCHAT_SYSTEM_DIR'] = str(Path(_test_data.name) / 'system')
# Ordinary unit tests never depend on the container's baked model path.
os.environ.pop('PDFCHAT_BUNDLED_FASTEMBED', None)
os.environ.pop('PDFCHAT_BUNDLED_NLTK_DATA', None)
# Gerçek anahtarlar testlere sızmasın: temp HOME, OS anahtar deposunu
# (keyring) ve *_API_KEY ortam değişkenlerini gizlemez. Tests assume
# 'no key' in several chain/gosterim cases; real keys then call extra
# providers or mislabel the source. The fake keyring below is empty.
# Tests that need a keyring install their own fake via
# monkeypatch.setitem(sys.modules, 'keyring', ...) and override it.
# Provider env vars are removed here (tests setenv their own when
# needed); PROVIDERS['default_key'] snapshots them at import, so
# clearing env before app import also clears those snapshots.
import types as _types

for _env_key in ('GROQ_API_KEY', 'OLLAMA_API_KEY', 'COHERE_API_KEY',
                 'OPENROUTER_API_KEY', 'NVIDIA_API_KEY'):
    os.environ.pop(_env_key, None)


def _bos_keyring_get(_svc, _user):
    return None


def _bos_keyring_put(_svc, _user, _val):
    return None


def _bos_keyring_del(_svc, _user):
    return None


sys.modules['keyring'] = _types.SimpleNamespace(
    get_password=_bos_keyring_get,
    set_password=_bos_keyring_put,
    delete_password=_bos_keyring_del,
)


def _yol_gecici_icinde_mi(deger):
    """Yol izinli test klasöründe mi? (symlink sonrası dahil)

    İzinli kökler: sistem geçici klasörü ve CI basetemp kökü
    (`ci_yerel.sh` `PDFCHAT_CI_BASETEMP` ile export eder). Desen
    kolu yok: kök yoksa proje içi basetemp de izinli değildir.
    """
    try:
        yol = Path(deger).resolve()
    except (OSError, RuntimeError):
        return False
    kokler = [Path(tempfile.gettempdir()).resolve()]
    basetemp_env = os.environ.get('PDFCHAT_CI_BASETEMP', '')
    if basetemp_env:
        try:
            kokler.append(Path(basetemp_env).expanduser().resolve())
        except (OSError, RuntimeError):
            pass
    return any(str(yol).startswith(str(kok) + os.sep) for kok in kokler)


def _gercek_evi_koru():
    """Her testten önce veri yollarının geçici klasörde olduğunu doğrular.

    Bir yol eksikse veya geçici klasör dışında ise koşuyu hemen
    durdurur; böylece testler gerçek oturum dosyalarını yazamaz
    veya silemez. HOME geçici klasöre ayarlı olduğu için ayrı bir
    ev kontrolü gerekmez (ev zaten geçici klasördür).

    Ayrıca app.DATA_DIR ve aux.DATA_DIR modul-değerleri de
    denetlenir: bazı testler env'i değil modul-değişkenini yamar.
    Env-deneyimi tek başına modul-değerini bağlamaz; bu denetim
    bypass'ı kapatır. Yazma noktası bu modul-değerini okur.
    """
    degerler = ('PDFCHAT_DATA_DIR', 'PDFCHAT_SYSTEM_DIR')
    for anahtar in degerler:
        deger = os.environ.get(anahtar, '')
        if not deger:
            pytest.fail(f"{anahtar} taniimli degil; testler gecici klasor kullanmali")
        if not _yol_gecici_icinde_mi(deger):
            pytest.fail(f"{anahtar} izinli test klasorunde degil: {Path(deger).resolve()}")
    # modul-değeri denetimi: yalnız import edilmişse; yoksa atla
    # (bazı testler app'i geç import eder, autouse fixture sırası değişebilir)
    for mod_adi in ('pdf_chat_app_v44', 'merged_auxiliary_modules'):
        mod = sys.modules.get(mod_adi)
        if mod is not None and hasattr(mod, 'DATA_DIR'):
            deger = str(getattr(mod, 'DATA_DIR'))
            if not _yol_gecici_icinde_mi(deger):
                pytest.fail(f"{mod_adi}.DATA_DIR izinli test klasorunde degil: {deger}")


@pytest.fixture(scope='session')
def bm25_paylasilan_lemma():
    # Zeyrek sözlüğü pahalı (~4-6 sn): BM25 modülleri aynı örneği paylaşır.
    # Testler örneği yalnız okur; geçici yamalar monkeypatch ile geri alınır.
    import pdf_chat_app_v44 as _app
    value = _app.TurkishLemmatizer()
    assert value._ensure_loaded()
    return value


@pytest.fixture(autouse=True)
def _test_veri_yolu_korumasi(monkeypatch):
    # Ön-deneyim: test gövdesinden önce env + modul-değerleri geçici
    # klasörde olmalı.
    _gercek_evi_koru()
    yield
    # Son-deneyim: test gövdesi app/aux DATA_DIR'i geçici dışına
    # yamadıyısa kaynak testte yakala. Bu fixture monkeypatch'e
    # bağımlı: kapanış sırası yield sonrası önce denetimi, sonra
    # monkeypatch geri-almasını koşar — yama silinmeden görünür.
    # Testin kendi monkeypatch'i ile yaptığı yamalar test gövdesinde
    # geri alınır; kapanışta hâlâ duran tehlikeli yama kırmızı olur.
    _gercek_evi_koru()


@pytest.fixture(autouse=True)
def _paylasilan_sistem_ayarlarini_izole_et():
    mod = sys.modules.get("pdf_chat_app_v44")
    cfg = getattr(mod, "sys_cfg", None) if mod is not None else None
    if cfg is None:
        yield
        return
    veri = copy.deepcopy(getattr(cfg, "_data", {}))
    kirli = getattr(cfg, "_dirty", False)
    yield
    if isinstance(getattr(cfg, "_data", None), dict):
        cfg._data.clear()
        cfg._data.update(veri)
    if hasattr(cfg, "_dirty"):
        cfg._dirty = kirli


@pytest.fixture(autouse=True)
def clear_key_check_cache_between_tests():
    # aday-156: önbellek süreç geneli; testler birbirinin kaydını görmesin.
    try:
        import pdf_chat_app_v44 as _app
        _app._ANAHTAR_KONTROL_ONBELLEGI.clear()
        _app._BOZUK_MODEL_ATLAMA.clear()
    except Exception:
        pass
    yield
    try:
        import pdf_chat_app_v44 as _app
        _app._ANAHTAR_KONTROL_ONBELLEGI.clear()
        _app._BOZUK_MODEL_ATLAMA.clear()
    except Exception:
        pass


@pytest.fixture(autouse=True)
def _test_dis_aktarim_onayi_tohumu(monkeypatch):
    # Belgeli akışlar gerçek onay penceresine girmemeli (xvfb altında
    # App köprüyü kendi yöntemine bağlar, 600 sn bekler). Köprü
    # değişkenleri tohuma bağlanır; consent-dialog testi gerçek yöntemi
    # doğrudan çağırır ve pencereyi GUI akışıyla sürer. Yalnız-yerel
    # (aday-130) köprüsü de tohuma bağlanır. (2026-12-15 kanıtları.)
    try:
        import pdf_chat_app_v44 as _app
    except Exception:
        yield
        return
    _gercek_kvkk = _app.App._kvkk_dis_aktarim_onayi
    _kapi_code = _app._dis_aktarim_onayi_iste.__code__

    def _tohum_dis(*a, **k):
        return "allow_chat"

    def _tohum_yerel(*a, **k):
        return "oturum"

    monkeypatch.setattr(_app, "_DIS_AKTARIM_ONAYI", _tohum_dis)
    monkeypatch.setattr(_app, "_YALNIZ_YEREL_ONAYI", _tohum_yerel)

    def _yonlendir_dis(self, *a, **k):
        # Doğrudan çağrı gerçek yöntemi sürer; köprü üzerinden gelen
        # çağrı tohumu alır. Köprü App.__init__'te bu yönteme bağlansa
        # bile özyineleme yok. (2026-12-15 takılma kanıtları.)
        if sys._getframe(1).f_code is _kapi_code:
            return "allow_chat"
        return _gercek_kvkk(self, *a, **k)

    def _yonlendir_yerel(self, *a, **k):
        return "oturum"

    monkeypatch.setattr(_app.App, "_kvkk_dis_aktarim_onayi", _yonlendir_dis)
    monkeypatch.setattr(_app.App, "_yalniz_yerel_onayi", _yonlendir_yerel)
    yield


@pytest.fixture(autouse=True)
def collect_closed_tk_roots_between_gui_tests(request):
    # Testler tek süreçte çok sayıda bağımsız Tk kökü oluşturuyor. Önceki
    # testten kalmış döngüleri yeni GUI işçisi başlamadan ana thread'de topla;
    # işçi içinde eski tkinter.font.Font.__del__ birikmesi gecikmeye yol açabilir.
    # Yalnız X11 olarak işaretlenmiş testlerde; tüm testlerde değil. Bu, tek
    # test içindeki veya gerçek uygulamadaki bütün GC yarışlarının çözümü değil.
    is_gui = any('X11' in str(mark.kwargs.get('reason', ''))
                 for mark in request.node.iter_markers('skipif'))
    if is_gui and os.environ.get('DISPLAY'):
        # İşçi evrelerinde çöpe düşen Tk font/görsellerinin silme istekleri
        # kuyruktadır; ana evrede burada da boşaltılır.
        try:
            import pdf_chat_app_v44 as _app
            _app.flush_pending_tk_deletions()
        except Exception:
            pass
        gc.collect()


# ── GUI takılma kanıtı ─────────────────────────────────────────────
# PDFCHAT_TEST_TIMEOUT=sn (varsayılan 0 = kapalı). CI açık verir.
# Süre dolunca: pencere başlıkları + tüm iplik yığınları
# ci-sonuclari/takilma-<test>.txt dosyasına yazılır, test fail olur.
_KOK = Path(__file__).resolve().parents[1]
_TAKILMA_KLASOR = _KOK / 'ci-sonuclari'
_KILIT = threading.Lock()


def _pencere_basliklari():
    """Açık pencerelerin başlıkları: önce Tk kökleri, sonra X11 araçları."""
    satirlar = []
    try:
        import tkinter as _tk
        kok_veya_cocuklar = []
        try:
            kok_veya_cocuklar = (
                list(_tk._default_root.children.values())
                if _tk._default_root else [])
        except Exception:
            kok_veya_cocuklar = []
        kokler = []
        if _tk._default_root is not None:
            kokler.append(_tk._default_root)
        kokler.extend(w for w in kok_veya_cocuklar
                      if w.winfo_class() in ('Tk', 'Toplevel'))
        _seen = set()
        for w in kokler:
            try:
                t = w.winfo_toplevel()
                if id(t) in _seen:
                    continue
                _seen.add(id(t))
                satirlar.append(f"Tk pencere: {t.title()!r}")
            except Exception:
                pass
    except Exception:
        pass
    for arac, komut in (('wmctrl', ['wmctrl', '-l']),
                        ('xwininfo', ['xwininfo', '-root', '-tree'])):
        try:
            c = subprocess.run(komut, capture_output=True, text=True,
                               timeout=5)
            if c.returncode == 0 and c.stdout.strip():
                satirlar.append(f"{arac}:")
                satirlar.extend('  ' + s
                                for s in c.stdout.splitlines()[:60])
                break
        except Exception:
            continue
    return satirlar or ['(pencere başlığı alınamadı)']


def _takilma_kaniti_yaz(test_adi, sure_sn):
    """Kanıt dosyasını yazar ve yolunu döndürür."""
    _TAKILMA_KLASOR.mkdir(parents=True, exist_ok=True)
    guvenli = ''.join(c if c.isalnum() or c in '._-' else '_'
                      for c in test_adi)
    yol = _TAKILMA_KLASOR / f"takilma-{guvenli[-120:]}.txt"
    satirlar = [
        f"Test: {test_adi}",
        f"Süre aşımı: {sure_sn} sn (PDFCHAT_TEST_TIMEOUT)",
        '',
        'PENCERE BAŞLIKLARI:',
        *_pencere_basliklari(),
        '',
        'İPLİK YIĞINLARI:',
    ]
    for tid, cerceve in sys._current_frames().items():
        ad = next((t.name for t in threading.enumerate()
                   if t.ident == tid), '<bilinmiyor>')
        satirlar.append(f"\n--- iplik {ad} ({tid}) ---")
        satirlar.append(''.join(traceback.format_stack(cerceve)))
    yol.write_text('\n'.join(satirlar), encoding='utf-8')
    return yol


@pytest.fixture(autouse=True)
def _takilma_korumasi(request):
    """Test takılırsa kanıt bırakıp koşuyu kırmızı yapar."""
    try:
        sure = float(os.environ.get('PDFCHAT_TEST_TIMEOUT', '') or 0)
    except ValueError:
        sure = 0.0
    if sure <= 0 or threading.current_thread() is not threading.main_thread():
        yield
        return
    test_adi = request.node.nodeid

    def _tetikle(_signum, _frame):
        with _KILIT:
            try:
                yol = _takilma_kaniti_yaz(test_adi, sure)
                ipucu = f" (kanıt: {yol.relative_to(_KOK)})"
            except Exception:
                ipucu = ''
        pytest.fail(f"Test takıldı ({sure:g} sn aşıldı){ipucu}")

    eski_isleyici = signal.getsignal(signal.SIGALRM)
    signal.signal(signal.SIGALRM, _tetikle)
    signal.setitimer(signal.ITIMER_REAL, sure)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, eski_isleyici)
