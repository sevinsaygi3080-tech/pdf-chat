import gc
import os
import sys
import tempfile
from pathlib import Path

import pytest

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'src'))
# fitz→pymupdf uyumu: test süreçlerinde deprecation uyarısı basılmasın.
import pdfchat_fitz_compat

pdfchat_fitz_compat.uygula()
_test_data = tempfile.TemporaryDirectory(prefix='pdfchat-tests-')
os.environ['PDFCHAT_DATA_DIR'] = str(Path(_test_data.name) / 'user')
os.environ['PDFCHAT_SYSTEM_DIR'] = str(Path(_test_data.name) / 'system')
# Ordinary unit tests never depend on the container's baked model path.
os.environ.pop('PDFCHAT_BUNDLED_FASTEMBED', None)
os.environ.pop('PDFCHAT_BUNDLED_NLTK_DATA', None)


def _gercek_evi_koru():
    """Her testten önce gerçek evi korur.

    Veri yolu test geçici klasöründe değilse veya gerçek ev içindeyse
    koşuyu hemen durdurur; böylece testler gerçek oturum dosyalarını
    yazamaz veya silemez.
    """
    gecici = Path(tempfile.gettempdir()).resolve()
    ev = Path.home().resolve()
    degerler = ('PDFCHAT_DATA_DIR', 'PDFCHAT_SYSTEM_DIR')
    for anahtar in degerler:
        deger = os.environ.get(anahtar, '')
        if not deger:
            pytest.fail(f"{anahtar} taniimli degil; testler gecici klasor kullanmali")
        yol = Path(deger).resolve()
        if not str(yol).startswith(str(gecici) + os.sep):
            pytest.fail(f"{anahtar} gecici klasorda degil: {yol}")
        if yol == ev or str(yol).startswith(str(ev) + os.sep):
            pytest.fail(f"{anahtar} gercek ev icinde: {yol}")


@pytest.fixture(autouse=True)
def _test_veri_yolu_korumasi():
    _gercek_evi_koru()
    yield
    _gercek_evi_koru()


@pytest.fixture(autouse=True)
def clear_key_check_cache_between_tests():
    # aday-156: önbellek süreç geneli; testler birbirinin kaydını görmesin.
    try:
        import pdf_chat_app_v44 as _app
        _app._ANAHTAR_KONTROL_ONBELLEGI.clear()
    except Exception:
        pass
    yield
    try:
        import pdf_chat_app_v44 as _app
        _app._ANAHTAR_KONTROL_ONBELLEGI.clear()
    except Exception:
        pass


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
