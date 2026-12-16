"""aday-90i: görüntüleyici araç-çubuğu UYUMLU-sabit-düzen (üç-mod).

Yolculuk: 90a akış-reflow → 90b ilk-yerleşim → 90c esneme → 90d pompa →
90e değişim-kaydı → 90f row2-parcel-kapanı (log-kanıtı: satır-0px'ti) →
90g hızlı-yol → 90h sabit-iki-satır → **90i (FINAL): kullanıcı-isteği
"tam pencerede tek satıra düşsün" — üç-mod: tam=tek-satır+ipucu (geniş),
orta=tek-satır-ipucusuz, cift=90h-hizalı-iki-satır (dar). Mod-değişiminde-
tek-kurulum; drag-mod-içi-tamamen-sessiz (gecikme-yok); satır2-slotu-90f-
rezervi (yükseklik-1↔40, pack_forget-yok); hizalama-her-modda-sağa-sabit
(Çevir sağ-kenarı == Kapat sağ-kenarı, cift-modda-birebir-üstüste).
"""
import logging
import pathlib
import textwrap
import types

import pytest

APP = pathlib.Path(__file__).resolve().parents[1] / "src" / "pdf_chat_app_v44.py"
SRC = APP.read_text(encoding="utf-8")

GUI = pytest.mark.skipif(not __import__("os").environ.get("DISPLAY"),
                         reason="X11 gerekli")

_BAS = ("        # ── Okuma konumu + yer imleri"
        " (2026-11-09, aday 6; aday-90i düzen) ─")
_SON = "        win.after(120, _tb_pompala)"


def _reflow_blok() -> str:
    bas_i = SRC.index(_BAS)
    son_i = SRC.index(_SON, bas_i) + len(_SON)
    return textwrap.dedent(SRC[bas_i:son_i])


# ════════════════ pinler ════════════════

def test_90i_pinleri():
    # üç-mod uyumu + esikler + 90f-slot + 90b-ilk-kurulum + 100ms-pompa
    assert "# aday-90i: UYUMLU-sabit-düzen" in SRC
    assert "_tb_esik_dar" in SRC
    # esik_tam-lazy (reqwidth-layout-öncesi-yanlış-ölçülür — 90i-dersi)
    assert "esik_tam = (_tb_esik_dar + _tb_ipucu.winfo_reqwidth()" in SRC
    assert 'mod = "tam"' in SRC and 'mod = "orta"' in SRC and 'mod = "cift"' in SRC
    assert "# aday-90f: 2.-satır-sloti HTML-frame'den ÖNCE rezerve" in SRC
    assert "_tb_row2.pack_propagate(False)" in SRC
    assert "_tb_row2.configure(height=1 if bol == 8 else 40)" in SRC
    assert "_tb_row2.pack_forget()" not in SRC
    assert "_tb_kur(\"orta\")" in SRC
    assert "win.after(100, _tb_pompala)" in SRC
    assert "win.after(120, _tb_pompala)" in SRC
    assert "aday-90i uyumlu-düzen" in SRC
    assert "win.minsize(680, 440)" in SRC
    # sessiz-pass yok (blok-sınırlı — aday-66-hijyeni)
    assert "except tk.TclError:\n                pass" not in _reflow_blok()
    # translate-pin-uyumu: Çevir-bağlantısı tek-satırda (aday-90h-dersi)
    assert "_viewer_ceviri_penceresi(pdf_path, toplam_sayfa, page_entry)" in SRC


# ════════════════ GUI: gerçek-blok-exec-harness ════════════════

def _pump(w, ms=900):
    import time
    end = time.time() + ms / 1000
    while time.time() < end:
        w.update()
        time.sleep(0.01)


def _harness_kur(tmp_path, okuma=None):
    import tkinter as tk
    import customtkinter as ctk

    kök = ctk.CTk()
    kök.withdraw()
    win = ctk.CTkToplevel(kök)
    win.geometry("1600x500")
    toolbar = ctk.CTkFrame(win, fg_color="#2b2b2b", corner_radius=0)
    toolbar.pack(side="bottom", fill="x")
    # aday-90f simülasyonu: row2 blok-DIŞINDA, toolbar.pack'ın-hemen-ardında
    _tb_row2 = ctk.CTkFrame(win, fg_color="#2b2b2b", corner_radius=0, height=1)
    _tb_row2.pack(side="bottom", fill="x")
    _tb_row2.pack_propagate(False)
    _tb_ipucu = ctk.CTkLabel(
        toolbar,
        text="ℹ  Metin seçmek için sürükleyin, kopyalamak için Ctrl+C kullanın",
        font=ctk.CTkFont(size=10))
    _tb_ipucu.pack(side="left", padx=15, pady=8)
    kapat = ctk.CTkButton(toolbar, text="✕ Kapat", width=80, height=28,
                          command=lambda: None)
    kapat.pack(side="right", padx=10, pady=6)

    from pdfchat_ui_text import metin as _ui_metin
    ctx: dict = dict(
        Any=object, ctk=ctk, tk=tk, log=logging.getLogger("aday90-harness"),
        _ui_metin=_ui_metin, _ui_dili=lambda: "tr",
        win=win, toolbar=toolbar, _tb_ipucu=_tb_ipucu, _tb_row2=_tb_row2,
        C={"surface2": "#2b2b2b"},
        DATA_DIR=str(tmp_path), Path=pathlib.Path, pdf_path="x.pdf",
        toplam_sayfa=5, page_entry=None,
        self=types.SimpleNamespace(_viewer_ceviri_penceresi=lambda *a: None),
        _okuma_konum_oku=lambda *a, **k: okuma,
        _not_ekle_diyalogu=lambda: None, _notlar_listesi=lambda: None,
        _not_vurgula=lambda v: None, _sec_cevir=lambda: None,
        _sayfaya_git=lambda s: None, _im_diyalogu=lambda: None,
        _imler_penceresi=lambda: None,
    )
    exec(_reflow_blok(), ctx)  # noqa: S102 — kendi-kaynağımız, izole-harness
    return (kök, win, toolbar, ctx["_tb_row2"], ctx["_tb_ipucu"], kapat, ctx)


def _btn_metinler(w):
    import customtkinter as ctk
    return {str(c.cget("text")) for c in w.winfo_children()
            if isinstance(c, ctk.CTkButton)}


@GUI
def test_90i_uc_mod_uyumu(tmp_path, caplog):
    caplog.set_level(logging.INFO, logger="aday90-harness")
    (kök, win, toolbar, row2, ipucu, kapat,
     ctx) = _harness_kur(tmp_path, okuma=None)
    _pump(kök)

    # ── 1600px → TAM: tek-satır (7-düğme+Kapat) + ipucu ──
    beklenen = {"✎ Not ekle", "▣ Notlarım", "◆ Vurgula", "⚡ Seç-Çevir",
                "❖ Yer İmi", "❖ Yer İmleri", "⊕ Çevir"}
    assert _btn_metinler(toolbar) == beklenen | {"✕ Kapat"}
    assert _btn_metinler(row2) == set()
    assert int(row2.cget("height")) == 1
    assert ipucu.winfo_ismapped() == 1

    # ── 1000px → ORTA: tek-satır, ipucu-gizli ──
    win.geometry("1000x500")
    _pump(kök)
    assert _btn_metinler(toolbar) == beklenen | {"✕ Kapat"}
    assert int(row2.cget("height")) == 1
    assert ipucu.winfo_ismapped() == 0

    # ── 700px → CIFT: 90h-hizalı-iki-satır ──
    win.geometry("700x500")
    _pump(kök)
    assert _btn_metinler(toolbar) == {"✎ Not ekle", "▣ Notlarım", "◆ Vurgula",
                                      "⚡ Seç-Çevir", "✕ Kapat"}
    assert _btn_metinler(row2) == {"❖ Yer İmi", "❖ Yer İmleri", "⊕ Çevir"}
    assert int(row2.cget("height")) == 40
    # hizalama: Çevir sağ-kenarı == Kapat sağ-kenarı (±4px)
    cevir = next(c for c in row2.winfo_children()
                 if str(c.cget("text")) == "⊕ Çevir")
    assert abs((kapat.winfo_rootx() + kapat.winfo_width())
               - (cevir.winfo_rootx() + cevir.winfo_width())) <= 4

    # ── 1366px → geri-TAM (kullanıcı-senaryosu: tam-pencerede-tek-satır) ──
    win.geometry("1366x500")
    _pump(kök)
    assert _btn_metinler(toolbar) == beklenen | {"✕ Kapat"}
    assert int(row2.cget("height")) == 1
    assert ipucu.winfo_ismapped() == 1

    # mod-geçişleri logda (90e-mirası)
    assert any("aday-90i reflow" in r.getMessage() for r in caplog.records)
    # açılış-telemetrisi
    assert any("aday-90i uyumlu-düzen" in r.getMessage()
               for r in caplog.records)

    # pompa-kapanış-güvenli
    win.destroy()
    ctx["_tb_pompala"]()
    kök.destroy()


@GUI
def test_90i_son_okunan_ortada(tmp_path):
    (kök, win, toolbar, row2, ipucu, kapat,
     ctx) = _harness_kur(tmp_path, okuma={"sayfa": 12})
    _pump(kök)
    # cift-mod-simülasyonu: 700px → Son-okunan satır2'de (Yer-İmi'nin-solunda)
    win.geometry("700x500")
    _pump(kök)
    metinler = _btn_metinler(row2)
    assert "⌂ Son okunan: s.12" in metinler
    assert len(metinler) == 4
    son = next(c for c in row2.winfo_children()
               if str(c.cget("text")).startswith("⌂"))
    yimi = next(c for c in row2.winfo_children()
                if str(c.cget("text")) == "❖ Yer İmi")
    # 90h-görseli: satır2 [Son-okunan, Yer-İmi, Yer-İmleri, Çevir] —
    # Son-okunan EN-SOLDA (side=right-reversed-pack; Çevir-en-sağda-hizalı)
    assert son.winfo_rootx() < yimi.winfo_rootx()
    win.destroy()
    kök.destroy()
