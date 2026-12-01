"""İşçi evresinde çöp toplanan Tk font/görselleri ana evrede silinir.

Gerçek Docker Xvfb koşusunda bir işçi evresi ``Font.__del__``'i Tcl'e
götürürken ana evrenin çöp toplama duraklamasıyla karşılıklı bekleyip
tuttuğu 'pdf' kilidini bırakamadı; üç GUI testi zaman aşımına düştü.
Yıkıcılar artık ana evre dışında Tcl'e dokunmaz; istek kuyruğa alınır ve
ana evrede uygulanır. Bu testler sözleşmeyi denetler; eski davranışın
kilitlenmesi zamana bağlı olduğundan deterministik kırmızı üretilemez.
"""
import gc
import os
import threading
import time
import types
import weakref

import pytest
import tkinter as tk
from tkinter import font as tkfont

import pdf_chat_app_v44 as app

GUI = pytest.mark.skipif(not os.environ.get('DISPLAY'), reason='X11 gerekli')


@pytest.fixture()
def root():
    value = tk.Tk()
    value.withdraw()
    yield value
    try:
        app.flush_pending_tk_deletions()
    finally:
        value.destroy()


def _run_collector(box, root, make_names):
    """box.payload'ı yalnız işçi evresinin çöptüne bırak.

    Döndürür: (isimler_öncesi, işçi_sonucu). Testin kendi yerelinde nesneye
    güçlü referans kalmamalı; yoksa nesne ana evrede toplanır.
    """
    payload = box.payload
    if isinstance(payload, (tkfont.Font, tk.PhotoImage)):
        probes = (weakref.ref(payload),)
    elif isinstance(payload, list):
        probes = tuple(weakref.ref(item) for item in payload)
    else:
        probes = ()
    payload = None  # Yardımcının kendi güçlü referansı burada biter.
    names_before = make_names()
    done = threading.Event()
    outcome = {}

    def worker(container=box, watch=probes, finish=done, out=outcome):
        try:
            value = container.payload
            container.payload = None
            del value, container  # Son güçlü referans artık işçi evresindeydi.
            deadline = time.monotonic() + 10
            while any(p() is not None for p in probes) and not finish.is_set() and time.monotonic() < deadline:
                gc.collect()
                time.sleep(0.005)
            out['gone'] = not any(p() is not None for p in probes)
        except BaseException as exc:
            out['error'] = repr(exc)
            finish.set()

    thread = threading.Thread(target=worker, name='tk_destructor_worker')
    gc.collect()
    assert all(p() is not None for p in probes), 'nesne işçi başlamadan ana evrede toplandı'
    thread.start()
    try:
        deadline = time.monotonic() + 15
        while thread.is_alive() and time.monotonic() < deadline:
            root.update()
            time.sleep(0.005)
        thread.join(5)
        assert not thread.is_alive(), 'işçi evresi Tk nesnesi yok ederken takıldı'
        assert 'error' not in outcome, outcome
        assert outcome.get('gone'), 'nesne işçi evresinde toplanamadı'
    finally:
        done.set()
        thread.join(5)
    return names_before


@GUI
def test_worker_collected_font_is_deleted_on_main_thread(root):
    box = types.SimpleNamespace(payload=tkfont.Font(root=root, family='TkDefaultFont', size=13))
    name = str(box.payload)
    names = lambda: set(root.tk.call('font', 'names'))  # noqa: E731
    assert name in names()
    before = _run_collector(box, root, names)
    assert name in before
    # Kuyruğa alındı: ana evre boşaltana kadar Tcl'de yaşamaya devam eder.
    assert name in names()
    assert app.flush_pending_tk_deletions() >= 1
    assert name not in names()


@GUI
def test_main_thread_collected_font_is_deleted_immediately(root):
    font = tkfont.Font(root=root, family='TkFixedFont', size=11)
    name = str(font)
    assert name in set(root.tk.call('font', 'names'))
    font = None
    gc.collect()
    assert name not in set(root.tk.call('font', 'names'))
    assert app.flush_pending_tk_deletions() == 0


@GUI
def test_worker_collected_photo_image_is_deleted_on_main_thread(root):
    box = types.SimpleNamespace(payload=tk.PhotoImage(master=root, width=3, height=3))
    name = str(box.payload)
    names = lambda: set(root.tk.call('image', 'names'))  # noqa: E731
    assert name in names()
    before = _run_collector(box, root, names)
    assert name in before
    assert name in names()
    assert app.flush_pending_tk_deletions() >= 1
    assert name not in names()


@GUI
def test_many_worker_collected_fonts_keep_main_thread_responsive(root):
    fonts = [tkfont.Font(root=root, family='Helvetica', size=8 + (i % 5))
             for i in range(200)]
    names_all = {str(f) for f in fonts}
    box = types.SimpleNamespace(payload=fonts)
    del fonts
    names = lambda: set(root.tk.call('font', 'names'))  # noqa: E731
    assert names_all <= names()
    before = _run_collector(box, root, names)
    assert names_all <= before
    app.flush_pending_tk_deletions()
    assert not (names_all & names())
