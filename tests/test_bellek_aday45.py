"""aday-45 pinleri: canlı-sohbet widget-tavanı (_canli_tavan_kirp).

Kurallar:
- add_message (canlı yol) tavanı (3×sayfa) aşınca baştan bir-sayfa+fazla
  widget destroy edilir; _msg_widgets/_widget_sources paralel kalır.
- Sanal yol (set_messages → source'lu _register_widget) kırpma-dışıdır.
- Kırpılan widget'lar gerçekten yok edilir (winfo_exists False).
"""
import os

import customtkinter as ctk
import pytest

import pdf_chat_app_v44 as app

# aday-49: bu dosyanın TÜM testleri gerçek Tk pencere kurar — ekran-sız
# koşumda (pdf-chat.sh --test) atlanır; GUI-test-desenine uygun hale getirildi
# (zincir-6 koşumu 2026-11-11: 'no display name' ERROR'ları).
pytestmark = pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 gerekli')


@pytest.fixture()
def gui():
    root = ctk.CTk()
    root.withdraw()
    area = app.ScrollableChatFrame(root)
    yield root, area
    try:
        root.destroy()
    except Exception:
        pass


def _sahte_widget(area, i):
    w = ctk.CTkFrame(area, fg_color="transparent", width=10, height=10)
    return w


def test_canli_tavan_kirpar_ve_paralel_tut(gui):
    root, area = gui
    widgets = []
    for i in range(100):  # 90-tavan + 10 → kırpma tetiklenir
        w = _sahte_widget(area, i)
        widgets.append(w)
        area.add_message(w, scroll=False)
    tavan = app.CONFIG.VIRTUAL_SCROLL_PAGE * 3
    assert len(area._msg_widgets) == len(area._widget_sources)
    assert len(area._msg_widgets) <= tavan
    # en eskiler gerçekten yok edildi
    assert not widgets[0].winfo_exists()
    assert not widgets[30].winfo_exists()
    # kalanlar yaşıyor
    assert widgets[-1].winfo_exists()
    assert widgets[-1] is area._msg_widgets[-1]


def test_canli_kirpma_satirlari_yeniden_dizer(gui):
    root, area = gui
    for i in range(100):
        area.add_message(_sahte_widget(area, i), scroll=False)
    satirlar = []
    for w in area._msg_widgets:
        bilgi = w.grid_info()
        satirlar.append(bilgi["row"] if bilgi else None)
    assert satirlar == list(range(len(area._msg_widgets)))  # 0..n-1 sıkı


def test_sanal_yol_kirpmadan_etkilenmez(gui):
    root, area = gui
    mesajlar = [{"role": "assistant", "content": f"ileti {i}"}
                for i in range(80)]
    area.load_messages(mesajlar, render_callback=lambda m, s: _sahte_widget(area, 0))
    # pencere + 1 sentinel widget (bilinçli)
    assert len(area._msg_widgets) == app.CONFIG.VIRTUAL_SCROLL_PAGE + 1
    # sanal pencerede ileri sayfa yükle de tavan asılmadan büyüsün
    area._load_next_page()
    assert len(area._msg_widgets) <= (app.CONFIG.VIRTUAL_SCROLL_PAGE
                                      + app.CONFIG.VIRTUAL_SCROLL_BUFFER + 2)
    # sanal kaynaklar korunur: sources'ta gerçek indeksler var (None değil)
    assert any(s is not None for s in area._widget_sources)


def test_kaynak_pinleri():
    import inspect
    src = inspect.getsource(app)
    assert src.count("self._canli_tavan_kirp()") == 1
    assert "def _canli_tavan_kirp(self) -> None:" in src
    assert "tavan = CONFIG.VIRTUAL_SCROLL_PAGE * 3" in src
    assert "benchmark_widget_" in src  # ölçüm-atfı docstring'te
    # sanal yola dokunulmadı: _register_widget source'lu çağrı korunuyor
    assert "self._register_widget(widget, source=" in src


def test_benchmark_tavan_sabitlik():
    """150 canlı-ileti sonrası widget sayısı tavanda kalır (S12-yeniden)."""
    root = ctk.CTk()
    root.withdraw()
    area = app.ScrollableChatFrame(root)
    try:
        for i in range(150):
            area.add_message(
                ctk.CTkFrame(area, fg_color="transparent", width=10, height=10),
                scroll=False)
        assert len(area._msg_widgets) <= app.CONFIG.VIRTUAL_SCROLL_PAGE * 3
    finally:
        root.destroy()
