"""Kitap Çevir arayüz testleri: Araçlar düğmesi ve pencerenin açılışı."""
from test_kutuphane import GUI, _kur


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
        win.destroy()
    finally:
        app.destroy()
