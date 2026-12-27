"""Kitap Çevir arayüz testleri: Araçlar düğmesi, pencere ve önizleme açılışı."""
import pdf_chat_app_v44 as app_mod
from test_kutuphane import GUI, _kur


def _tum_metinler(pencere):
    out = []
    try:
        out.append(str(pencere.cget("text")))
    except Exception:
        pass
    for child in pencere.winfo_children():
        out.extend(_tum_metinler(child))
    return out


@GUI
def test_kitap_cevir_dugmesi_ve_penceresi(monkeypatch, tmp_path):
    app = _kur(monkeypatch, tmp_path)
    try:
        assert hasattr(app, "kitap_cevir_btn")
        assert str(app.kitap_cevir_btn.cget("text")) == "Kitap Çevir"
        win = app._kitap_cevir_penceresi()
        win.update()
        assert win.winfo_exists()
        assert "Kitap Çevir" in win.title()
        metinler = _tum_metinler(win)
        assert "Örnekle dene" in metinler
        assert "Terim çıkar" in metinler
        assert "Düşük OCR kalitesine rağmen devam et" in metinler
        win.destroy()
    finally:
        app.destroy()


@GUI
def test_kitap_onizleme_penceresi(monkeypatch, tmp_path):
    app = _kur(monkeypatch, tmp_path)
    try:
        jd, _, _ = app_mod._kitap_cevirisi.yeni_is(
            tmp_path / "translations", "kitap.pdf", "Bir cümle.\n\nİkinci paragraf.",
            source_lang="English", target_lang="Turkish", provider="particle",
            model="particle-1")
        win = app._kitap_onizleme_penceresi(jd)
        win.update()
        assert win.winfo_exists()
        assert "Önizleme" in win.title()
        win.destroy()
    finally:
        app.destroy()
