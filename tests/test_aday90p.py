"""aday-90p: render-worker → ana-thread köprüsü kuyruk+poll (DIŞ-ANALİZ-12 #P2-4).

Eski: PdfVisualViewer._render_async'in worker'i arka thread'den
``self.after(0, …)`` çağırıyordu — Tk.after thread-güvenli DEĞİLDİR
(Tkinter tek-thread varsayımı; çoğu-ortamda-çalışır-kırılgan). Uygulamanın
kendi doğru-deseni (_start_provider_key_check): queue.SimpleQueue +
ana-thread after-poll. Yama: worker ``self._render_sonuc.put(...)`` yazar;
``_render_sonuc_pompala`` (60ms zincir, __init__'ten-başlar) YALNIZ ana
thread'de drenajlar: ok→_display_b64, hata→_set_status; widget-ölü/
kapanışta zincir-susar. PDFCHAT-uyarı doktrini: merged'e-dokunulan-tek-
etkileşim-noktası bu-sınıfın-async-köprüsü; senkron-yollar-dokunulmadı.
"""
import pathlib
import time

import pytest

aux = pytest.importorskip("merged_auxiliary_modules")

MERGED = (pathlib.Path(__file__).resolve().parents[1] / "src"
          / "merged_auxiliary_modules.py").read_text(encoding="utf-8")

GUI = pytest.mark.skipif(not __import__("os").environ.get("DISPLAY"),
                         reason="X11 gerekli")


# ════════════════ pinler ════════════════

def test_90p_pinleri():
    # _render_async bölgesi: kuyruk-var, Tk.after-YOK
    b0 = MERGED.index("def _render_async")
    b1 = MERGED.index("def _render_page_to_b64", b0)
    govde = MERGED[b0:b1]
    assert govde.count("self._render_sonuc.put(") == 2   # ok + hata
    assert "self.after(" not in govde
    # poller: ana-thread-drenaj + zincir + kapanış-güvenliği
    assert MERGED.count("def _render_sonuc_pompala") == 1
    # __init__-başlatma + poller-iç-replan (ikisi-de-aynı-literal)
    assert MERGED.count("self.after(60, self._render_sonuc_pompala)") == 2
    # kuyruk-attr __init__'te
    assert "self._render_sonuc: queue.SimpleQueue = queue.SimpleQueue()" in MERGED


# ════════════════ GUI: gerçek-Viewer ════════════════

@pytest.fixture
def viewer_gui(tmp_path, monkeypatch):
    import customtkinter as ctk
    import pdf_chat_app_v44 as app
    fitz = pytest.importorskip("pymupdf", reason="fikstür: pymupdf gerekli (shim yazamaz)")
    yolu = tmp_path / "belge90p.pdf"
    with fitz.open() as doc:
        sayfa = doc.new_page()
        sayfa.insert_text((72, 72), "aday-90p render kuyruk testi")
        doc.save(str(yolu))
    kok = ctk.CTk()
    w = aux.PdfVisualViewer(kok, str(yolu), app.C)
    kok.update()
    # aday-90p (koşum-86-GRUP-3-dersi 2026-11-17): init-planlı-render worker'ı
    # kok.update() İÇİNDE başlar; test-gövdesindeki monkeypatch'e kadar worker
    # GERÇEK-render'ı kuyruğa yazabilir (tam-suit yükünde thread-boot yarışı →
    # gerçek-b64 dağıtımı all(==FAKEB64)-assert'ini kırar) → yield ÖNCESİ
    # init-zincirini tüket: pump→join→drenaj. Sonrasında test-öncesi-üretici-YOK.
    t_son = time.time() + 2
    while w._render_thread is None and time.time() < t_son:
        kok.update()
        time.sleep(0.02)
    if w._render_thread is not None:
        w._render_thread.join(timeout=10)
    w._render_sonuc_pompala()  # kuyruk-drenajı
    kok.update()
    yield kok, w
    if w._render_thread and w._render_thread.is_alive():
        w._render_thread.join(timeout=3)
    w._on_close()
    for _ in range(3):
        kok.update()
        time.sleep(0.01)
    kok.destroy()


@GUI
def test_90p_basari_kuyruktan_dagitilir(viewer_gui, monkeypatch):
    kok, w = viewer_gui
    gorunen: list[tuple[str, int]] = []
    monkeypatch.setattr(w, "_display_b64",
                        lambda b64, sayfa: gorunen.append((b64, sayfa)))
    monkeypatch.setattr(w, "_render_page_to_b64",
                        lambda p, s, z: "FAKEB64")
    w._render_async()
    son = time.time() + 3
    while time.time() < son and not gorunen:
        kok.update()
        time.sleep(0.01)
    # init-planlı-ilk-render da aynı-mock'tan-FAKEB64-üretir → içerik-dayanıklı
    assert gorunen and all(g == ("FAKEB64", 0) for g in gorunen)


@GUI
def test_90p_hata_kuyruktan_duruma_dagitilir(viewer_gui, monkeypatch):
    kok, w = viewer_gui
    durumlar: list[str] = []
    monkeypatch.setattr(w, "_set_status", lambda m: durumlar.append(m))
    gorunen: list = []
    monkeypatch.setattr(w, "_display_b64",
                        lambda b64, sayfa: gorunen.append((b64, sayfa)))

    def _patla(*a, **k):
        raise ValueError("render-patlama-90p")

    monkeypatch.setattr(w, "_render_page_to_b64", _patla)
    w._render_async()
    son = time.time() + 3
    while time.time() < son and not any("✕ Hata" in m for m in durumlar):
        kok.update()
        time.sleep(0.01)
    assert any("render-patlama-90p" in m for m in durumlar)
    assert gorunen == []          # hata-yolunda-görüntü-YOK


@GUI
def test_90p_kapanista_pompala_zinciri_susar(viewer_gui, monkeypatch):
    kok, w = viewer_gui
    # _on_close ÇİFT-çağrılmaz (fitz-closed-doc bool'u raise eder — mevcut-
    # davranış); kapanış-yarışı _shutting_down-bayrağıyla-SİMÜLE edilir
    w._shutting_down = True
    # kuyrukta-öğe + dağıtım-patlaması → 90p-guard zinciri-korumalı
    w._render_sonuc.put(("ok", "FAKE", 0))

    def _patla(*a, **k):
        raise ValueError("document closed")

    monkeypatch.setattr(w, "_display_b64", _patla)
    w._render_sonuc_pompala()     # raise-ETMEMELİ
    kok.update()
