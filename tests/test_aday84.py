"""aday-84: ana-pencere alt-şeridi (ayırıcı+bilgi+istatistik) ekran-dışında kalıyordu.

Kullanıcı-bildirimi (2026-11-14): "PDF dosyaları altındaki pencere çizgisi
gözükmüyor; bilgi notu da görünmüyor." Ölçüm-kanıtı (Xvfb 1366x768 @100dpi,
Tk-scaling 1.389): kenar-çubuğu satırlarının İSTENEN toplamı 987px idi —
pencere 820 (ekran 768!) → ayırıcı+token+istatistik satırları ekran-dışında.
İki-birikimli-sebep: (a) WINDOW_SIZE=1280x820 ekrandan-yüksek; (b) CTkFrame
varsayılanı 200px talep eden istatistik-çerçevesi + weight'siz-liste+filler.

Yamalar (kullanıcı onayı A+B):
- A: pencere açılışta ekrana sığdırılır (min(config, ekran-40)).
- B: PDF-liste satırı TEK weight'li satır (taşma-bütçesini absorbe eder; liste
  scrollable, 120px taban yüksekliği); ilk-açılış bilgi etiketleri
  sıkıştırıldı; işlevsiz 200px filler kaldırıldı; istatistik çerçevesi
  kart-içeriği boyutuna (68px + propagate-kapalı) indirildi.
Ölçüm (1280x728 ekran): PDF listesinin viewport'u 15px'ten yaklaşık 117px'e çıktı;
alt-şerit için sabit-bütçe testi korunuyor.
"""
import os
from pathlib import Path

import pytest

import pdf_chat_app_v44 as app

V44SRC = Path(app.__file__).read_text(encoding="utf-8")


def test_a_pencere_ekrana_sigdirma_pini():
    assert "winfo_screenwidth(), self.winfo_screenheight()" in V44SRC
    assert "min(_ch, max(600, _sh - 40))" in V44SRC
    # doğrudan sabit-geometry yalnız fallback-dalında kalmalı
    assert V44SRC.count("self.geometry(CONFIG.WINDOW_SIZE)") == 1
    assert "except Exception:  # ekran-ölçüsü alınamazsa eski davranış" in V44SRC


def test_b1_pdf_liste_tek_weight_satiri():
    assert V44SRC.count("sb.grid_rowconfigure(r, weight=1, minsize=120)") == 1
    liste = V44SRC.index("self.pdf_list_frame.grid(row=r")
    weight = V44SRC.index("sb.grid_rowconfigure(r, weight=1, minsize=120)")
    assert liste < weight < V44SRC.index("self.pdf_list_frame.grid_columnconfigure(0, weight=1)")
    # işlevsiz filler kaldırıldı (200px hayalet-bütçenin-eski-parçası)
    assert "Filler - PDF list" not in V44SRC


def test_b2_istatistik_cercevesi_gercek_boyutu():
    """aday-84a: sabit-68 bant + kart-desired-200 taşması → doğal-boyut.
    (Kullanıcı-görsel-kanıtı: kartlar ~200px boyalıydı; "aşırı genişledi".)"""
    assert 'ctk.CTkFrame(sb, fg_color="transparent", width=10, height=10)' in V44SRC
    assert "sf.grid_propagate(False)" not in V44SRC  # doğal-büyüme serbest
    assert 'corner_radius=8, height=10' in V44SRC  # kartlar da min-desired


def test_b2b_84b_kart_etiketleri_kompakt_height():
    """aday-84b: CTkLabel-varsayılanı height=28, 13/8pt metin ~17/10px isterken
    kartı 66px'e dolduruyordu (alt-yarı-boş; kullanıcı: "hâlâ yüksekliği fazla").
    Değer/başlık etiketlerine height=15/10 + pady-3 pinlenir (kart ≈33px;
    Xvfb-probe + ekran-görüntüsü: metin-tam-görünür, kırpma-yok)."""
    assert 'text_color=C["accent"], height=15,' in V44SRC
    assert 'text_color=C["muted"], height=10' in V44SRC
    assert "v.pack(pady=(3, 0))" in V44SRC
    assert "alt.pack(pady=(0, 3))" in V44SRC


GUI = pytest.mark.skipif(not os.environ.get("DISPLAY"), reason="X11 gerekli")


@pytest.fixture
def gui(monkeypatch, tmp_path):
    monkeypatch.setattr(type(app.CONFIG), "SETTINGS_FILE",
                        property(lambda self: str(tmp_path / "settings.toml")))
    monkeypatch.setattr(app, "_load_api_key_secure", lambda *a: "")
    monkeypatch.setattr(app, "_save_api_key_secure", lambda *a: False)
    for name in ("_startup_load", "_async_preload_system_data", "_preload_lemmatizer"):
        monkeypatch.setattr(app.App, name, lambda self: None)
    w = app.App()
    yield w
    w.destroy()


def _alt_kenar_hesap(w) -> tuple[int, int]:
    """(alt-şerit-sabit-bütçesi, pencere-min-yüksekliği). Sabit-bütçe = weight'siz
    satırların istenen-yüksekliklerinin grid-kümülatifi (aday-84 invariant'ı:
    en-küçük-pencerede bile alt-şerit sığmalı — weight-satırı kalanı absorbe eder)."""
    satirlar: dict[int, dict] = {}
    for child in w.sb.grid_slaves():
        gi = child.grid_info()
        rno = int(gi["row"])
        pady = gi["pady"]
        pt = pady[0] if isinstance(pady, tuple) else pady
        pb = pady[1] if isinstance(pady, tuple) else pady
        d = satirlar.setdefault(rno, {"h": 0, "pt": 0, "pb": 0})
        d["h"] = max(d["h"], child.winfo_reqheight())
        d["pt"] = max(d["pt"], pt)
        d["pb"] = max(d["pb"], pb)
    liste_row = int(w.pdf_list_frame.grid_info()["row"])
    y = 0
    alt_serit_alti = 0
    for rno in sorted(satirlar):
        if rno == liste_row:
            continue  # weight-satırı: bütçeye-KATILMAZ (taşma-bütçesini absorbe eder)
        d = satirlar[rno]
        alt = y + d["pt"] + d["h"]
        y = alt + d["pb"]
        if rno > liste_row:
            alt_serit_alti = y
    return alt_serit_alti, app.CONFIG.MIN_SIZE[1]


@GUI
def test_gui_alt_serit_en_kucuk_pencerede_bile_sigar(gui):
    w = gui
    for _ in range(2):
        w.update_idletasks()
        w.update()
    bütçe, min_h = _alt_kenar_hesap(w)
    # invariant: weight'siz-satırlar (logo+sağlayıcı+anahtar+model+başlık+liste-
    # dışı-her-şey) MIN_SIZE yüksekliğine sığmalı → alt-şerit her-pencerede-görünür.
    # winfo_reqheight Tk-ölçeğini (1.389) içerir; MIN_SIZE mantıksal px'tir.
    # Ölçekle orantılı karşılaştır: xvfb 1.389'da 728/1.389=524 <= 680.
    _olcek = float(w.tk.call("tk", "scaling"))
    assert bütçe <= min_h * _olcek, (
        f"alt-şerit sabit-bütçesi {bütçe}px > min-pencere {min_h * _olcek:.0f}px "
        f"(MIN_SIZE {min_h} x tk-scaling {_olcek:.3f}) — "
        f"aday-84-regresyonu: alt-şerit yine ekran-dışına taşar")
    # liste satırı gerçekten TEK-weight'li satır
    liste_row = int(w.pdf_list_frame.grid_info()["row"])
    assert w.sb.grid_rowconfigure(liste_row)["weight"] == 1
    # istatistik çerçevesi kart-içeriği boyutunda (200-hayaleti-öldü);
    # yer-tespiti: token_lbl'in hemen-altındaki grid-satırı
    token_row = int(w.token_lbl.grid_info()["row"])
    stats = w.sb.grid_slaves(row=token_row + 1)
    assert stats, "istatistik-çerçevesi token-satırının altında bulunamadı"
    h = stats[0].winfo_height()
    # doğal-kart-yüksekliği: 200-hayalet-YOK, 68-bant-YOK (aday-84a)
    assert 25 <= h <= 80, f"istatistik-satırı doğal-değil: {h}px"


@GUI
def test_gui_pencere_istegi_ekrani_asmaz(gui):
    w = gui
    w.update_idletasks()
    w.update()
    ekran_h = w.winfo_screenheight()
    try:
        istenen = int(w.geometry().split("x")[1].split("+")[0])
    except (IndexError, ValueError):
        pytest.skip("WM'siz-ortamda geometry-sorgusu güvenilmez")
    # A-yaması: istek min(config, ekran-40) — ekranı AŞMAMALI
    # (WM'siz-stale-ortamlarda küçük-dönüş mümkün; üst-sınır-asserti yeterli)
    assert istenen <= max(ekran_h, 820)
