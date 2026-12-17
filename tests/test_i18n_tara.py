"""i18n bütünlük tarayıcısı testleri."""
from __future__ import annotations

import importlib.util
import pathlib

KOK = pathlib.Path(__file__).resolve().parents[1]


def _tarayici():
    spec = importlib.util.spec_from_file_location("_i18n_tara", KOK / "scripts" / "i18n_tara.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_sozluk_ve_kaynak_temiz():
    sonuc = _tarayici().tarama()
    assert sonuc["sozluk_hatalari"] == []
    assert sonuc["eksik"] == []


def test_eksik_anahtar_ve_bozuk_sozluk_yakalanir(tmp_path):
    kaynak = tmp_path / "app.py"
    kaynak.write_text('_ui_metin(dil, "yok")\n', encoding="utf-8")
    sozluk = tmp_path / "ui.py"
    sozluk.write_text(
        'METINLER = {"var": {"tr": "x", "en": "x"}}\n', encoding="utf-8")
    sonuc = _tarayici().tarama(kaynak, sozluk)
    assert sonuc["eksik"] == ["yok"]
    assert any("var" in h for h in sonuc["sozluk_hatalari"])


def test_yer_tutucu_uyumsuzlugu_yakalanir():
    mod = _tarayici()
    metinler = {"k": {"tr": "{ad} kişi", "en": "{ad} people", "de": "{ad} Personen"}}
    assert mod.sozluk_hatalari(metinler) == []
    metinler["k"]["de"] = "{ad} {fazla} Personen"
    assert any("yer tutucu" in h for h in mod.sozluk_hatalari(metinler))
