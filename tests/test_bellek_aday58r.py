"""aday-58R: PDFCHAT_OCR_DPI kapısı (kullanıcı-kararı: swap-yok; OCR zirvesi
için güvenli-tek-lever). Varsayılan 300 = bugünkü davranış; 72-600 kilitli;
geçersiz → 300. Canlı-smoke: convert_from_path dpi-kwarg'ı kapıdan geçer
(150/300). Canlı-smoke: _try_ocr_fallback zaten tek-sayfa-anda + finally-close
(aday-33) — bayat-aday-58 kaydı: dogrulama/bellek-senaryolari-20261111.md.
"""
import sys
import types

import pytest

import pdf_chat_app_v44 as app

ROOT = __import__('pathlib').Path(__file__).resolve().parent.parent


# ─────────────── kapı-birim-testleri ───────────────

def test_dpi_varsayilan_300(monkeypatch):
    monkeypatch.delenv('PDFCHAT_OCR_DPI', raising=False)
    assert app._ocr_dpi() == 300


def test_dpi_gecersiz_degerler_300(monkeypatch):
    for ham in ('', 'cğer', '12.5', '1e3'):
        monkeypatch.setenv('PDFCHAT_OCR_DPI', ham)
        assert app._ocr_dpi() == 300, ham


def test_dpi_kilit_72_600(monkeypatch):
    for ham in ('10', '-3'):  # aday-58R: her-tam-sayı kilit-aralığına düşer
        monkeypatch.setenv('PDFCHAT_OCR_DPI', ham)
        assert app._ocr_dpi() == 72
    monkeypatch.setenv('PDFCHAT_OCR_DPI', '9999')
    assert app._ocr_dpi() == 600


def test_dpi_gecerli_deger_gecer(monkeypatch):
    for giris, beklenen in (('150', 150), ('200', 200), ('600', 600), ('72', 72)):
        monkeypatch.setenv('PDFCHAT_OCR_DPI', giris)
        assert app._ocr_dpi() == beklenen


# ─────────────── kaynak-pinleri ───────────────

def test_dpi_kaynak_pini():
    kaynak = (ROOT / 'src' / 'pdf_chat_app_v44.py').read_text(encoding='utf-8')
    assert 'scale=_ocr_dpi() / 72.0' in kaynak  # aday-82: render-scale
    assert kaynak.count('dpi=300') == 0            # eski sabit kalmadı
    assert kaynak.count('def _try_ocr_fallback(') == 1   # iscten_migration pin'i bozulmaz
    assert 'def _ocr_dpi()' in kaynak


# ─────────────── canlı-akış: dpi kwarg'ı kapıdan geçer ───────────────

class _FakeImage:
    def __init__(self):
        self.kapandi = False

    def close(self):
        self.kapandi = True


def _ocr_ortami_kur(monkeypatch, yakalanan):
    fake_pt = types.ModuleType('pytesseract')
    fake_pt.get_tesseract_version = lambda: '5.0'
    fake_pt.image_to_string = lambda img, **kw: 'OCR METİN'
    fake_p2i = types.ModuleType('pypdfium2')  # aday-82: render-API'si fake

    class _SahteBitmap:
        def to_pil(self):
            return _FakeImage()

    class _SahteSayfa:
        def render(self, scale):
            yakalanan['dpi'] = int(round(scale * 72))
            return _SahteBitmap()

    class _SahteBelge:
        def __init__(self, yol):
            pass

        def __getitem__(self, i):
            yakalanan['sayfa'] = i  # aday-82: doğrudan-indeks (tek-sayfa garanti)
            return _SahteSayfa()

        def close(self):
            pass

    fake_p2i.PdfDocument = _SahteBelge
    monkeypatch.setitem(sys.modules, 'pytesseract', fake_pt)   # metot-içi import
    monkeypatch.setitem(sys.modules, 'pypdfium2', fake_p2i)
    monkeypatch.setattr(app, 'iscten_after', lambda w, ms, fn, *a: None)


@pytest.mark.parametrize('env,dpi', [('150', 150), (None, 300)])
def test_dpi_akista_etkin(monkeypatch, env, dpi):
    yakalanan = {}
    _ocr_ortami_kur(monkeypatch, yakalanan)
    if env is None:
        monkeypatch.delenv('PDFCHAT_OCR_DPI', raising=False)
    else:
        monkeypatch.setenv('PDFCHAT_OCR_DPI', env)
    # _show_prog_indeterminate: çağrı-argümanı olarak ERİŞİLİR (iscten_after no-op olsa da)
    sahte = types.SimpleNamespace(_show_prog_indeterminate=None)
    sonuc = app.App._try_ocr_fallback(sahte, 'sahte.pdf', '', 1)
    assert yakalanan.get('dpi') == dpi
    assert 'OCR METİN' in sonuc and '--- Sayfa 1 ---' in sonuc
    assert yakalanan.get('sayfa') == 0  # aday-82: tek-sayfa (aday-33; doğrudan-indeks-render)
