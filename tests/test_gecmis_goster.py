"""Geçmiş oturum tarayıcısı: "Göster" penceresi (arama + gezinme) + HTML kopyası.

2026-11-09 kullanıcı bildirimleri:
  • 'geçmişi göster butonu başka bir pencere açmıyor' → webbrowser Docker/AppImage
    içinde tarayıcı bulamıyordu; artık her ortamda uygulama içi pencere açılır.
  • pencerede tam sayfa içerik + sayfa-içi arama (vurgu + sayaç + ▲/▼) bulunur;
    'Tarayıcıda aç (HTML)' düğmesi sistem tarayıcısını dener, yoksa yolu gösterir.
"""
import os
from pathlib import Path

import pytest

import pdf_chat_app_v44 as app

GUI = pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 gerekli')


def test_gecmis_html_arama_arayuzu_icerir(tmp_path):
    """Dışa aktarılan HTML'de arama kutusu, JS işlevleri ve vurgu stili var."""
    yol = tmp_path / 'gecmis.html'
    gecmis = [
        {'role': 'user', 'content': 'deney ne zaman tamamlandı?', 'sources': [3]},
        {'role': 'assistant', 'content': "Deney Mart 2019'da tamamlandı.",
         'sources': [3], 'confidence': 'yüksek'},
        {'role': 'assistant', 'content': '<script>alert(1)</script> kötü niyetli'},
    ]
    sonuc = app.export_chat_to_html(gecmis, str(yol), pdf_name='deneme.pdf')
    assert sonuc == str(yol)
    html = yol.read_text(encoding='utf-8')
    assert 'id="pdfchat-ara"' in html
    assert 'function _pdfchatAra()' in html
    assert '_pdfchatAraAtla' in html
    assert 'mark.pdfchat-arama' in html
    assert '{arama_arayuzu}' not in html and '{messages_html}' not in html
    assert '{title}' not in html
    assert 'deney ne zaman tamamlandı?' in html
    # html.escape kesme işaretini &#x27; yapar (doğru kaçış)
    assert 'Deney Mart 2019&#x27;da tamamlandı.' in html
    assert '<script>alert(1)</script>' not in html
    assert '&lt;script&gt;' in html


def test_oturum_tarayicisi_goster_ve_global_ara_kaynak_baglari():
    """Tarayıcı penceresinde 'Göster' + uygulama içi pencere + global arama."""
    kaynak = (Path(app.__file__).read_text(encoding='utf-8'))
    kaynak += (Path(app.__file__).with_name('pdfchat_oturum_tarayici_ui.py')
               .read_text(encoding='utf-8'))
    # Metinler pdfchat_ui_text sözlüğünden verilir (aday-173): sabit-literal
    # yerine sözlük anahtarı sabitlenir; tr çıktıları aynıdır.
    assert '_ui_metin(_ui_dili(), "goster")' in kaynak
    assert 'def make_shower(' in kaynak
    assert 'self._oturumu_html_goster(' in kaynak
    assert 'def _oturumu_html_goster(' in kaynak
    assert 'def _gecmis_goster_penceresi(' in kaynak
    assert '_ui_metin(_ui_dili(), "tarayicida_ac_html")' in kaynak
    assert '_ui_metin(_ui_dili(), "tum_oturumlarda_ara")' in kaynak
    assert 'command=self._open_history_search' in kaynak
    assert 'def _gecmis_html_klasoru(' in kaynak
    # Düzenle, eylem satırında (Kopyala·Sil·Düzenle·Seç)
    assert '_ui_metin(_ui_dili(), "duzenle")' in kaynak


@GUI
def test_goster_penceresi_acilir_arama_ve_tarayici_calisir(monkeypatch, tmp_path):
    """'Göster': her ortamda pencere açılır; arama vurgu+sayaçla bulunur;
    'Tarayıcıda aç' webbrowser'ı HTML yoluyla çağırır."""
    import webbrowser

    monkeypatch.setattr(app.App, '_async_preload_system_data', lambda self: None)
    monkeypatch.setattr(app.App, '_startup_load', lambda self: None)
    monkeypatch.setattr(app.App, '_preload_lemmatizer', lambda self: None)
    w = app.App()
    try:
        monkeypatch.setattr(w, '_autosave_async', lambda: None)
        monkeypatch.setattr(app, '_gecmis_html_klasoru', lambda: tmp_path / 'html')
        acilan = []
        monkeypatch.setattr(webbrowser, 'open', lambda y: acilan.append(y) or True)
        mesajlar = [
            {'role': 'user', 'content': 'anahtar soru', 'ts': '10:00', 'sources': [2]},
            {'role': 'assistant', 'content': 'tam yanıt metni', 'ts': '10:01'},
        ]
        win = w._oturumu_html_goster('deneme belge.pdf', mesajlar, '20260101_000000_abcd')
        try:
            assert win is not None and win.winfo_exists()
            # HTML kopyası data altında ve arama arayüzlü
            yazilan = list((tmp_path / 'html').glob('*.html'))
            assert len(yazilan) == 1
            icerik = yazilan[0].read_text(encoding='utf-8')
            assert 'anahtar soru' in icerik and 'id="pdfchat-ara"' in icerik
            # Uygulama içi pencere: içerik + başlık satırları
            gosterilen = win._goster_text.get('1.0', 'end-1c')
            assert 'anahtar soru' in gosterilen and 'tam yanıt metni' in gosterilen
            assert '── Sen · 10:00 · sayfa: 2 ──' in gosterilen
            assert '── AI · 10:01 ──' in gosterilen
            # Arama: vurgu + sayaç
            win._goster_entry.insert(0, 'anahtar')
            win._goster_ara_btn.invoke()
            assert win._goster_sayi_lbl.cget('text') == '1 sonuç · 1/1'
            # ▲/▼ gezinme etiketi günceller
            win._goster_sonraki_btn.invoke()
            assert '1/1' in win._goster_sayi_lbl.cget('text')
            # Tarayıcı düğmesi webbrowser'ı HTML yoluyla çağırır
            win._goster_tarayici_btn.invoke()
            assert acilan == [str(yazilan[0])]
        finally:
            win.destroy()
    finally:
        w.destroy()


@GUI
def test_goster_arama_sonuc_yok_etiketi(monkeypatch, tmp_path):
    """Aramada eşleşme yoksa 'Sonuç yok' yazar; vurgu kalıntısı bırakmaz."""
    monkeypatch.setattr(app.App, '_async_preload_system_data', lambda self: None)
    monkeypatch.setattr(app.App, '_startup_load', lambda self: None)
    monkeypatch.setattr(app.App, '_preload_lemmatizer', lambda self: None)
    w = app.App()
    try:
        monkeypatch.setattr(w, '_autosave_async', lambda: None)
        monkeypatch.setattr(app, '_gecmis_html_klasoru', lambda: tmp_path / 'html')
        win = w._oturumu_html_goster(
            'x.pdf', [{'role': 'user', 'content': 'merhaba dünya'}], '20260101_000000_abcd')
        try:
            win._goster_entry.insert(0, 'yoköylebirşey')
            win._goster_ara_btn.invoke()
            assert win._goster_sayi_lbl.cget('text') == 'Sonuç yok'
            vurgu = win._goster_text.tag_ranges('vurgu')
            assert not vurgu
        finally:
            win.destroy()
    finally:
        w.destroy()


@GUI
def test_oturumu_html_goster_bos_oturumda_dosya_yazmaz(monkeypatch, tmp_path):
    """Boş oturum: bilgi verilir; dosya yazılmaz, pencere açılmaz."""
    monkeypatch.setattr(app.App, '_async_preload_system_data', lambda self: None)
    monkeypatch.setattr(app.App, '_startup_load', lambda self: None)
    monkeypatch.setattr(app.App, '_preload_lemmatizer', lambda self: None)
    w = app.App()
    try:
        monkeypatch.setattr(w, '_autosave_async', lambda: None)
        monkeypatch.setattr(app, '_gecmis_html_klasoru', lambda: tmp_path / 'html')
        bilgi = []
        monkeypatch.setattr(app.messagebox, 'showinfo',
                            lambda *a, **k: bilgi.append(a))
        sonuc = w._oturumu_html_goster('x.pdf', [], '20260101_000000_abcd')
        assert sonuc is None
        assert bilgi, 'boş oturumda kullanıcı bilgilendirilmeli'
        assert not (tmp_path / 'html').exists()
    finally:
        w.destroy()


def test_html_export_includes_notes_and_highlights(tmp_path):
    yol = tmp_path / "notlu.html"
    app.export_chat_to_html(
        [{"role": "user", "content": "Soru"}], str(yol), pdf_name="deneme.pdf",
        notes=[{"sayfa": 3, "metin": "önemli <script>", "not": "yorum metni"},
               {"sayfa": 4, "metin": "başka vurgu", "belge": "diger.pdf"}],
    )
    html = yol.read_text(encoding="utf-8")
    assert "Notlar ve vurgular" in html
    assert "S.3" in html
    assert "önemli &lt;script&gt;" in html
    assert "yorum metni" in html
    assert "diger.pdf" in html and "S.4" in html
    assert "<script>alert" not in html
    assert "{notes_html}" not in html
