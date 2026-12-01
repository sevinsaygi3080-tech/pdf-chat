"""Tablo grid kapagı: X pixmap kaynak koruması.

Gerçek makine izi (2026-11-07): 2 saatlik oturumda 500 hücreye kadar CTk grid
tablo yeniden çizimleri X_CreatePixmap BadAlloc ile süreci öldürdü. Grid artık
yalnız ≤150 hücrede kurulur; üzeri kaydırılabilir metin görünümüne düşer.
"""
from __future__ import annotations

import os

import pytest

import merged_auxiliary_modules as aux
import pdf_chat_app_v44 as app  # noqa: F401  (C paleti ve flush kurulumu için)

customtkinter = pytest.importorskip("customtkinter")

GUI = pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 gerekli')


def _table(rows: int, cols: int) -> aux.TableBlock:
    header = [f"S{i}" for i in range(cols)]
    body = [[f"h{r}c{c}" for c in range(cols)] for r in range(rows)]
    return aux.TableBlock(header=header, rows=body, raw_markdown="| test |")


@pytest.fixture()
def root():
    value = customtkinter.CTk()
    value.withdraw()
    yield value
    try:
        app.flush_pending_tk_deletions()
    finally:
        value.destroy()


@GUI
def test_table_at_cap_renders_grid(root):
    widget = aux.build_table_widget(root, _table(rows=36, cols=4), app.C)  # 148 hücre
    assert isinstance(widget, customtkinter.CTkFrame)


@GUI
def test_table_over_cap_renders_scrollable_text(root):
    widget = aux.build_table_widget(root, _table(rows=40, cols=4), app.C)  # 164 hücre
    assert isinstance(widget, customtkinter.CTkTextbox)


@GUI
def test_wide_table_renders_scrollable_text(root):
    widget = aux.build_table_widget(root, _table(rows=3, cols=8), app.C)
    assert isinstance(widget, customtkinter.CTkTextbox)
