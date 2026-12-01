"""Tema yeniden boyama yineleyicisi CTk'nin desteklenmeyen cget'ine toleranslı olmalı.

Gerçek makine izi (2026-11-07): CustomTkinter cget'i desteklenmeyen argümanda
TclError değil ValueError fırlatır (ör. CTkFrame + 'text_color'); _rebuild_ui_colors
ilk CTkFrame'de kesiliyor ve tema düğmesi hiç çalışmıyordu (4 tık = 4 aynı traceback).
"""
from __future__ import annotations

import os
import types

import pytest

import pdf_chat_app_v44 as app

customtkinter = pytest.importorskip("customtkinter")

GUI = pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 gerekli')

# Yalnızca bu haritadaki ESKİ renge boyanan widget yenilenir (gerçek map gibi eski→yeni).
COLOR_MAP = {"#112233": "#aabbcc"}


@pytest.fixture()
def root():
    value = customtkinter.CTk()
    value.withdraw()
    yield value
    try:
        app.flush_pending_tk_deletions()
    finally:
        value.destroy()


def _recursor():
    """__init__ olmadan yalnız yöntem testi: yineleyici örnek durumu kullanmıyor."""
    return app.App.__new__(app.App)


@GUI
def test_ctkframe_unsupported_text_color_does_not_abort(root):
    a = _recursor()
    frame = customtkinter.CTkFrame(root, fg_color="#112233")
    frame.pack()
    # Kullanıcı makinesindeki birebir tetikleyici: CTkFrame'e text_color sorulması
    a._update_widget_colors_recursive(frame, COLOR_MAP)  # yükseltmemeli
    assert str(frame.cget("fg_color")) == "#aabbcc"


@GUI
def test_sibling_widgets_still_recolored_after_unsupported_widget(root):
    a = _recursor()
    parent = customtkinter.CTkFrame(root, fg_color="#112233")
    parent.pack()
    broken = customtkinter.CTkFrame(parent, fg_color="#112233")  # text_color desteklemez
    broken.pack()
    label = customtkinter.CTkLabel(parent, text="deneme", text_color="#112233")
    label.pack()
    a._update_widget_colors_recursive(parent, COLOR_MAP)  # yükseltmemeli
    assert str(broken.cget("fg_color")) == "#aabbcc"
    assert str(label.cget("text_color")) == "#aabbcc"


# ── Tam kapsam tema: palet girişleri ve yeniden çizim ──


def test_palettes_carry_every_theme_color():
    assert set(app.C_DARK) == set(app.C_LIGHT)
    assert len(app.C_DARK) >= 20
    for key in ("user_border", "accent_deep"):
        assert app.C_DARK[key] != app.C_LIGHT[key]
    # Palet değerleri her temada benzersiz olmalı (harita çift yönlü çalışsın)
    assert len(set(app.C_DARK.values())) == len(app.C_DARK)
    assert len(set(app.C_LIGHT.values())) == len(app.C_LIGHT)


@GUI
def test_hardcoded_user_border_and_deep_hover_follow_palette(root):
    a = _recursor()
    frame = customtkinter.CTkFrame(root, fg_color="#112233", border_color=app.C_DARK["user_border"], border_width=1)
    frame.pack()
    button = customtkinter.CTkButton(root, text="➤", fg_color=app.C_DARK["accent"], hover_color=app.C_DARK["accent_deep"])
    button.pack()
    color_map = {app.C_DARK[k]: app.C_LIGHT[k] for k in app.C_DARK}
    a._update_widget_colors_recursive(frame, color_map)
    a._update_widget_colors_recursive(button, color_map)
    assert str(frame.cget("border_color")) == app.C_LIGHT["user_border"]
    assert str(button.cget("hover_color")) == app.C_LIGHT["accent_deep"]


def _rebuild_instance(theme, history, streaming):
    inst = app.App.__new__(app.App)
    inst._settings = {"theme": theme}
    inst.history = history
    inst.msg_area = types.SimpleNamespace(_streaming_active=streaming)
    calls = {"walk": 0, "rerender": 0}
    inst._update_widget_colors_recursive = lambda widget, m: calls.__setitem__("walk", calls["walk"] + 1)
    inst._load_history_to_ui = lambda h: calls.__setitem__("rerender", calls["rerender"] + 1)
    return inst, calls


@GUI
def test_rebuild_rerenders_chat_bubbles_when_idle(root):
    inst, calls = _rebuild_instance("dark", [{"role": "user", "content": "s"}], streaming=False)
    inst._rebuild_ui_colors()
    assert calls["walk"] == 1 and calls["rerender"] == 1


@GUI
def test_rebuild_skips_rerender_while_streaming(root):
    inst, calls = _rebuild_instance("light", [], streaming=True)
    inst._rebuild_ui_colors()
    assert calls["rerender"] == 0  # yazma göstergesi korunur
