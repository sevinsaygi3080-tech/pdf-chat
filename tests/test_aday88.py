"""aday-88: görsel-görüntüleyici arama/seçim + HTML başlıkları.

Kullanıcı-bildirimi (2026-11-15): "görsel görünümde kelime seçme ve arama yok;
html görünümünde başlıklar gibi öğeler belirsiz." Teşhis: (1) PdfVisualViewer
PNG-bitharitası çiziyor — seçim/arama-widget'ları hiç yoktu; (2) pdfchat_pdf_html
tüm-metni tek <p class='paragraph'> basıyordu — font-boyutu/kalınlık okunmuyordu.

88a: arama (Entry+Enter, ‹ › gezinme, sayaç; sarı-kutular render'e baked —
cache-anahtarı vurgu-sayısıyla; PIL-yoksa kutusuz-görüntü-asla-bozulmaz).
88b: Seçim modu (web↔canvas geçişi; sürükle→kelime-kesişimi→kopyala-pop).
88c: get_text("dict") span-analizi → gövde-boyutuna-görel-eşiklerle
h1(≥2.0)/h2(≥1.6)/h3(≥1.3)/h4(kalın≥1.12)/strong(kalın-kısa) etiketleri.

aday-89 (2026-11-16): (89a) seçim-modunda sayfa görünmüyordu — gizli-canvas
dalı canvas/çubukları pack-etmiyordu (probe: mod-geçişi sonrası canvas
mapped=0, 1×1, item=0); artık gizli-konteynerin içine de kurulur.
(89b) web-görünümü max-width:100% tkinterweb'de GERÇEK uygulandı → zoom
arttıkça görüntü pencereye sıkışıyor, okunaklık ~%130'da tavan yapıyordu
(probe: zoom2-1190px → xview(0,1)); doğal-boyut gösterimine geçildi.
"""
import shutil
from pathlib import Path

import pytest

import pdfchat_pdf_html as phtml

MAM = open(Path(__file__).resolve().parents[1] / "src" / "merged_auxiliary_modules.py",
           encoding="utf-8").read()


# ════════════════ 88a/88b pinler ════════════════

def test_88a_arama_widgetlari_ve_cache_anahtari():
    assert 'self._arama_entry.bind("<Return>", self._pdf_ara)' in MAM
    assert "cache_key = (pdf_path, page_num, zoom, len(_vurgu))" in MAM
    assert "png_bytes = self._vurgula_png(png_bytes, _vurgu, zoom)" in MAM
    # PIL-yoksa görüntü-bozulmaz (best-effort-guard)
    assert "return png_bytes  # Pillow-yok" in MAM
    # sayfa-değişiminde oto-tazeleme
    assert "self._arama_tazele()" in MAM


def test_88b_secim_modu_pinleri():
    assert "def _secim_modu_degistir(self) -> None:" in MAM
    assert 'self._canvas.bind("<Button-1>", self._secim_basla)' in MAM
    assert 'self._canvas.bind("<ButtonRelease-1>", self._secim_bitir)' in MAM
    assert "self.clipboard_append(metin)" in MAM
    # gizli-canvas: web modunda da kurulu
    assert "self._build_canvas_viewer(gizli=True)" in MAM


# ════════════════ 88c: HTML başlık-sınıflandırma ════════════════

def _ornek_pdf(yol: Path) -> None:
    # ASCII-metin: base-14-PDF-fontlarının-Türkçe-glyph-maping'i test-konusu-değil
    # PDFium-only koşumda ``fitz`` shim olur; shim PDF YAZAMAZ. Fikstür gerçek
    # pymupdf ile yazılır (yoksa temiz skip); viewer yolu motorda sınanır.
    fitz = pytest.importorskip("pymupdf", reason="fikstür: pymupdf gerekli (shim yazamaz)")
    doc = fitz.open()
    sayfa = doc.new_page(width=420, height=600)
    # satırlar 60-70px aralıklı — PyMuPDF blok-merge'i ayrıştırılsın
    sayfa.insert_text((40, 60), "Ana Bolum", fontsize=26, fontname="hebo")    # 26/12≈2.17 → h1
    sayfa.insert_text((40, 130), "Alt Bolum", fontsize=20, fontname="hebo")   # 1.67 → h2
    sayfa.insert_text((40, 200), "Orta Baslik", fontsize=16)                   # 1.33 → h3
    sayfa.insert_text((40, 270), "Bolum Ozeti", fontsize=14, fontname="hebo")  # kalın 1.17 → h4
    sayfa.insert_text((40, 340), "Kalin Kisa Satir", fontsize=13, fontname="hebo")  # 1.08 kalın → strong
    sayfa.insert_text((40, 410), "Bu normal bir govde paragrafidir ve birkac kelime icerir.", fontsize=12)
    sayfa.insert_text((40, 435), "Devam eden ikinci govde satiri burada yer alir & <test>.", fontsize=12)
    doc.new_page(width=420, height=600)  # boş-sayfa → yer-tutucu
    doc.save(str(yol))
    doc.close()


def test_88c_baslik_etiketleri(tmp_path):
    yol = tmp_path / "ornek.pdf"
    _ornek_pdf(yol)
    hedef = tmp_path / "out.html"
    ok, hata, sayfa_n = phtml.convert_pdf_to_html(str(yol), str(hedef))
    assert ok and hata == "" and sayfa_n == 2
    html = hedef.read_text(encoding="utf-8")
    import re
    assert re.search(r"<h1>[^<]*Ana Bolum[^<]*</h1>", html)
    assert re.search(r"<h2>[^<]*Alt Bolum[^<]*</h2>", html)
    assert re.search(r"<h3>[^<]*Orta Baslik[^<]*</h3>", html)
    assert re.search(r"<h4>[^<]*Bolum Ozeti[^<]*</h4>", html)
    assert re.search(r"<strong>[^<]*Kalin Kisa Satir[^<]*</strong>", html)
    # normal-gövde hâlâ <p class='paragraph'> + kaçış-korunur
    assert "<p class='paragraph'>Bu normal bir govde paragrafidir" in html
    assert "&amp; &lt;test&gt;" in html
    # eski-invariant'lar: sayfa-çapa + başlık + boş-sayfa-notu
    assert "id='sayfa-1'" in html and "id='sayfa-2'" in html
    assert "Sayfa 2 / 2" in html
    assert "page-empty-note" in html


def test_88c_tek_fontlu_saf_metin_etiket_bombardimani_degil(tmp_path):
    fitz = pytest.importorskip("pymupdf", reason="fikstür: pymupdf gerekli (shim yazamaz)")
    yol = tmp_path / "duz.pdf"
    doc = fitz.open()
    sayfa = doc.new_page()
    for i in range(8):
        sayfa.insert_text((40, 60 + i * 18), f"normal metin satırı {i}", fontsize=12)
    doc.save(str(yol)); doc.close()
    hedef = tmp_path / "out.html"
    ok, _, _ = phtml.convert_pdf_to_html(str(yol), str(hedef))
    assert ok
    html = hedef.read_text(encoding="utf-8")
    assert "<h1" not in html and "<h2" not in html and "<h3" not in html
    assert html.count("<p class='paragraph'>") >= 1


# ════════════════ 88a/88b GUI (Xvfb/Masaüstü) ════════════════

GUI = pytest.mark.skipif(not __import__("os").environ.get("DISPLAY"),
                         reason="X11 gerekli")


# ════════════════ aday-89 pinleri ════════════════

def test_89a_gizli_canvas_kurulumu_ve_web_dogal_boyut():
    # 89a: gizli-dal da canvas+çubukları pack ediyor — mod-geçişi konteyneri
    # pack'leyince görüntü-unsurları da maplanır (eski-dal boş-konteyner-ydi).
    assert "# aday-89a: gizli-konteynerin İÇİNE de kur" in MAM
    # 89b: _display_html doğal-boyut — max-width-sıkıştırması-yok
    assert "max-width:100%" not in MAM
    assert 'f\'<img src="data:image/png;base64,{b64}">\'' in MAM
    # 89c: nw-çapası — görüntü-sol-kenarı == _canvas_goruntu[0] (seçim-eşlemesi)
    assert 'canvas.create_image(x, 20, anchor="nw", image=photo)' in MAM
    assert "x = max(cw // 2 - iw // 2, 20)" in MAM



@pytest.fixture
def ornek_pdf_88(tmp_path):
    yol = tmp_path / "v88.pdf"
    _ornek_pdf(yol)
    return str(yol)


@pytest.fixture
def viewer(monkeypatch, tmp_path, ornek_pdf_88):
    import tkinter as tk
    import customtkinter as ctk
    import merged_auxiliary_modules as mam
    kök = ctk.CTk()
    kök.withdraw()
    renk = {"bg": "#1a1a1a", "surface": "#242424", "surface2": "#2b2b2b",
            "surface3": "#3b3b3b", "border": "#444", "text": "#eee", "dim": "#999",
            "accent": "#4c6ef5", "accent_h": "#3b5bdb", "err": "#e03131"}
    w = mam.PdfVisualViewer(kök, ornek_pdf_88, renk)
    w.update_idletasks()
    yield w
    w._on_close()
    kök.destroy()


@GUI
def test_88a_arama_ve_vurgu(viewer):
    import io
    from PIL import Image
    w = viewer
    w._arama_var.set("Bolum")
    w._pdf_ara()
    n = len(w._arama_sonuclar)
    assert n >= 2  # "Bolum" h1/h2/h4-başlıklarda ≥3 kez; kutu-listesi-dolu
    assert w._arama_lbl.cget("text") == f"1/{n}"
    # vurgu PNG'yi değiştirir (iki-modda-da-baked)
    with w._doc_lock:
        pix = w._doc[0].get_pixmap(matrix=__import__("fitz").Matrix(1.5, 1.5), alpha=False)
    temiz = pix.tobytes("png")
    vurgulu = w._vurgula_png(temiz, w._arama_sonuclar, 1.5)
    assert vurgulu != temiz
    Image.open(io.BytesIO(vurgulu)).verify()  # bozuk-PNG-değil
    # gezinme
    w._arama_gecer(1)
    assert w._arama_lbl.cget("text") == f"2/{n}"


@GUI
def test_88b_secim_metni_ve_kopyala(viewer):
    w = viewer
    import fitz
    # "Alt Bolum" satırı: insert-baseline y=130 → gerçek-kutu y≈108.6-136.1
    rect = fitz.Rect(35, 110, 140, 134)
    metin = w._secim_metni(rect)
    assert "Alt" in metin and "Bolum" in metin
    # boş-bölge → boş
    assert w._secim_metni(fitz.Rect(400, 500, 415, 520)) == ""


# ════════════════ aday-89 GUI ════════════════

def _pump(w, ms=1400):
    import time
    end = time.time() + ms / 1000
    while time.time() < end:
        w.update()
        time.sleep(0.01)


@GUI
def test_89a_secim_modunda_sayfa_gorunur(viewer):
    import merged_auxiliary_modules as mam
    w = viewer
    web_modu = bool(getattr(mam, "TKWEB_AVAILABLE", False))
    _pump(w)
    if web_modu:
        assert w._canvas.winfo_ismapped() == 0  # web-modunda başta gizli
    w._secim_modu_degistir()
    _pump(w)
    assert w._secim_modu is True
    # aday-89a: görüntü-unsurları maplandı (eski: konteyner-görünür, canvas-1×1)
    assert w._canvas.winfo_ismapped() == 1
    assert w._canvas.winfo_width() > 100
    # sayfa-çizimi: async-render pytest'te mainloop'suz 'after' yapamaz
    # (uygulamada-mainloop-var) → senkron-render + doğrudan-gösterim
    b64 = w._render_page_to_b64(w._pdf_path, w._current_page, w._zoom)
    w._display_b64(b64, w._current_page)
    _pump(w, 400)
    assert len(w._canvas.find_all()) >= 1
    assert w._canvas.cget("scrollregion") != ""
    # geri-dönüş: canvas yeniden gizlenir
    w._secim_modu_degistir()
    _pump(w, 600)
    if web_modu:
        assert w._canvas.winfo_ismapped() == 0


@GUI
def test_89b_web_gorunum_dogal_boyut(viewer):
    import time
    import merged_auxiliary_modules as mam
    w = viewer
    if not getattr(mam, "TKWEB_AVAILABLE", False):
        pytest.skip("tkinterweb gerekli")
    # 420pt-sayfa × zoom 2.5 = 1050px > pencere-içeriği (~945px): doğal-boyutta
    # TAŞMA (max-width:100% eskisi gibi-olsaydı pencereye-sıkıştırıp
    # xview=(0,1) olurdu — eski-davranış-probe-kanıtı). tkhtml görüntüyü
    # asenkron-yükler → koşula-kadar-oranla.
    # aday-90p-dersi (probe-kanıtı 2026-11-17): __init__ render'ı
    # after(50)-ile PLANLAR — ilk update()'e kadar worker BAŞLAMAZ
    # (_render_thread None). Manuel-2.5x-display'den ÖNCE init-zincirini
    # tetikle+tüket; aksi-halde döngü-içindeki ilk update() init-sonucunu
    # kuyruktan dağıtım 2.5x-içeriğini EZİYOR (clobber: +16ms'de 12976-
    # baytlık-1.5x-b64; tkhtml-bekleyen-2.5x-load'u-iptal). Eski-after(0)
    # yolunda artifact pytest'te-sık-kayboluyordu → test-tesadüfen-geçiyordu
    # (flake-kökü); 90p teslimat-GÜVENİLİR → yarış-baskın-hale-geldi.
    son = time.time() + 2
    while w._render_thread is None and time.time() < son:
        w.update()
        time.sleep(0.02)
    if w._render_thread is not None:
        w._render_thread.join(timeout=10)
    w._render_sonuc_pompala()  # kuyruk-drenajı — sonraki-üretici-YOK
    w.update()
    b64 = w._render_page_to_b64(w._pdf_path, w._current_page, 2.5)
    w._display_b64(b64, w._current_page)
    xv = w._html_frame.html.xview()
    son = time.time() + 9
    while time.time() < son and xv[1] >= 0.99:
        w.update()
        time.sleep(0.05)
        xv = w._html_frame.html.xview()
    assert xv[1] < 0.99


@GUI
def test_89c_secim_eslemesi_goruntu_sol_kenari(viewer):
    import fitz
    import merged_auxiliary_modules as mam
    w = viewer
    if getattr(mam, "TKWEB_AVAILABLE", False) and not w._secim_modu:
        w._secim_modu_degistir()  # canvas-görünür
    zoom = 1.5
    b64 = w._render_page_to_b64(w._pdf_path, w._current_page, zoom)
    w._display_b64(b64, w._current_page)
    _pump(w, 400)
    item = w._canvas.find_all()[0]
    # aday-89c-INVARIANT: görüntü-sol-kenarı == _canvas_goruntu[0]
    # (eski "n"-çapası sol-kenarı ~iw/2 kaydırıyor → seçim-boş-dönüyordu)
    assert w._canvas.bbox(item)[0] == w._canvas_goruntu[0]
    # uçtan-uca: "Alt" kelimesinin-GERÇEK-canvas-konumu → formül → metin
    with w._doc_lock:
        kelime = next(kd for kd in w._doc[w._current_page].get_text("words")
                      if kd[4] == "Alt")
    gx, gy = w._canvas_goruntu
    pdf = fitz.Rect((gx + kelime[0] * zoom - gx) / zoom,
                    (gy + kelime[1] * zoom - gy) / zoom,
                    (gx + kelime[2] * zoom - gx) / zoom,
                    (gy + kelime[3] * zoom - gy) / zoom)
    metin = w._secim_metni(pdf)
    assert "Alt" in metin
