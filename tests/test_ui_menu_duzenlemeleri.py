"""UI menü düzenlemeleri: taşınan düğmeler, tema seçimi ve sistem promptu yerleşimi."""
from test_kutuphane import GUI, _kur


@GUI
def test_arac_cubugu_dugmeleri_tasindi(monkeypatch, tmp_path):
    app = _kur(monkeypatch, tmp_path)
    try:
        keys = [k for _, k in app._tb_metin_dugmeleri]
        assert "tb_yedek" not in keys
        assert "tb_sistem_prompt" not in keys
        assert "tb_gecmis" in keys
        # Anahtar durumu düğmesi Ayarlar > Araçlar'da duruyor.
        assert str(app.key_doctor_btn.cget("text")) == "Anahtar durumu"
    finally:
        app.destroy()


@GUI
def test_tema_kutusu_ve_arac_cubugu_senkron(monkeypatch, tmp_path):
    app = _kur(monkeypatch, tmp_path)
    try:
        assert app._settings.get("theme", "dark") == "dark"
        app._ayarlar_tema_var.set(True)
        app._set_theme("light")
        assert app._settings["theme"] == "light"
        assert app._ayarlar_tema_var.get() is True
        assert str(app._theme_btn.cget("text")) == "☀"
        app._toggle_theme()
        assert app._settings["theme"] == "dark"
        assert app._ayarlar_tema_var.get() is False
        assert str(app._theme_btn.cget("text")) == "☾"
    finally:
        app.destroy()


@GUI
def test_sistem_promptu_ayarlar_genel_ve_fallback(monkeypatch, tmp_path):
    app = _kur(monkeypatch, tmp_path)
    try:
        app._ayarlar_prompt_box.delete("1.0", "end")
        app._ayarlar_prompt_box.insert("1.0", "genel kural")
        app._genel_prompt_kaydet()
        assert app._settings["custom_system_prompt"] == "genel kural"
        assert app._pdf_sistem_promptu("/x/a.pdf") == "genel kural"
        app._settings["pdf_system_prompts"] = {"/x/a.pdf": "belge kuralı"}
        assert app._pdf_sistem_promptu("/x/a.pdf") == "belge kuralı"
        assert app._pdf_sistem_promptu("/x/b.pdf") == "genel kural"
        # Boş kaydetmek global promptu siler.
        app._ayarlar_prompt_box.delete("1.0", "end")
        app._genel_prompt_kaydet()
        assert "custom_system_prompt" not in app._settings
    finally:
        app.destroy()


def _tum_metinler(widget):
    try:
        out = [str(widget.cget("text"))]
    except Exception:
        out = []
    for child in widget.winfo_children():
        out.extend(_tum_metinler(child))
    return out


@GUI
def test_ayarlar_kisayolu_ve_veri_klasoru_dugmesi(monkeypatch, tmp_path):
    app = _kur(monkeypatch, tmp_path)
    try:
        assert app.bind("<Control-comma>")
        assert hasattr(app, "_veri_klasoru_ac")
        ayar_win = app._ayarlar_refs["win"]
        assert "Veri klasörünü aç" in _tum_metinler(ayar_win)
    finally:
        app.destroy()
