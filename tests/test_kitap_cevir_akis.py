"""Kitap Çevir UI → worker uçtan uca akış testleri (sahte call_api)."""
from __future__ import annotations

import json
import threading
import time

import pytest

import pdf_chat_app_v44 as app_mod
from test_kutuphane import GUI, _kur


def _pump(win, kosul, sure=15.0):
    bitis = time.monotonic() + sure
    while time.monotonic() < bitis:
        try:
            win.update()
        except Exception:
            return False
        if kosul():
            return True
        time.sleep(0.02)
    return False


def _dosya_yaz(tmp_path, paragraf=45):
    metin = "\n\n".join(
        f"Paragraf {i}. " + ("Bu uzun bir deneme cumlesidir ve ceviri icindir. " * 8)
        for i in range(paragraf))
    yol = tmp_path / "kitap.txt"
    yol.write_text(metin, encoding="utf-8")
    return yol


def _ceviri_metni(kaynak):
    adet = max(1, len(kaynak.split()))
    return " ".join(f"k{i}" for i in range(1, adet + 1))


def _kurulum(monkeypatch, tmp_path, call_api_fn):
    app = _kur(monkeypatch, tmp_path)
    ayar = {"kvkk_dis_aktarim_onayi": True, "provider": "groq"}
    monkeypatch.setattr(app_mod, "load_settings", lambda: dict(ayar))
    monkeypatch.setattr(app_mod, "save_settings", lambda d: True)
    monkeypatch.setattr(app_mod, "_load_api_key_secure",
                        lambda p, s: "test-key")
    monkeypatch.setattr(app_mod, "_yalniz_yerel_kilidi", lambda *a, **k: True)
    monkeypatch.setattr(app_mod, "_ollama_yerel_mi", lambda: False)
    for ad in ("askyesno", "showinfo", "showwarning", "showerror"):
        monkeypatch.setattr(app_mod.messagebox, ad, lambda *a, **k: True)
    monkeypatch.setattr(app_mod, "call_api", call_api_fn)
    return app


def _ceviri_fn(cagrilar):
    def fake(provider, api_key, model, messages, system, max_completion=None,
             *args, **kwargs):
        if "connection test" in (system or "").lower():
            return "OK"
        kullanici = messages[0]["content"] if messages else ""
        kaynak = kullanici.split("Translate only the following text:\n\n")[-1]
        cagrilar.append(kaynak)
        return _ceviri_metni(kaynak)
    return fake


@GUI
@pytest.mark.slow
def test_kitap_cevir_baslat_tamamlanir_ve_devam_eder(monkeypatch, tmp_path):
    cagrilar = []
    app = _kurulum(monkeypatch, tmp_path, _ceviri_fn(cagrilar))
    try:
        dosya = _dosya_yaz(tmp_path)
        win = app._kitap_cevir_penceresi()
        win.update()
        win._kitap_dosya_var.set(str(dosya))
        win._kitap_baslat_btn.invoke()
        assert _pump(win, lambda: hasattr(win, "_kitap_job_bitis")
                     and not win._kitap_calisiyor)
        assert win._kitap_job_dir is not None
        assert (win._kitap_job_dir / "translation.md").exists()
        proje = json.loads((win._kitap_job_dir / "project.json")
                           .read_text(encoding="utf-8"))
        assert proje["status"] == "complete"
        assert len(cagrilar) >= 1
        assert "tamamlandı" in str(win._kitap_durum_lbl.cget("text")).lower()
        assert win._kitap_ilerleme.get() == 1.0

        # Bir parçayı inceleme bekliyor işaretle; yeniden Başlat yalnız onu çevirir.
        chunks_yol = win._kitap_job_dir / "chunks.jsonl"
        satirlar = [json.loads(s) for s in chunks_yol.read_text(encoding="utf-8").splitlines() if s.strip()]
        satirlar[0]["needs_review"] = True
        satirlar[0]["quality_issues"] = ["deneme"]
        chunks_yol.write_text("".join(json.dumps(s, ensure_ascii=False) + "\n" for s in satirlar),
                              encoding="utf-8")
        cagrilar.clear()
        if hasattr(win, "_kitap_job_bitis"):
            del win._kitap_job_bitis
        win._kitap_baslat_btn.invoke()
        assert _pump(win, lambda: hasattr(win, "_kitap_job_bitis")
                     and not win._kitap_calisiyor)
        assert len(cagrilar) == 1
        proje2 = json.loads((win._kitap_job_dir / "project.json")
                            .read_text(encoding="utf-8"))
        assert proje2["status"] == "complete"
        win.destroy()
    finally:
        app.destroy()


@GUI
@pytest.mark.slow
def test_kitap_cevir_duraklat_ve_iptal(monkeypatch, tmp_path):
    basladi = threading.Event()
    serbest = threading.Event()
    cagrilar = []

    def fake(provider, api_key, model, messages, system, max_completion=None,
             *args, **kwargs):
        if "connection test" in (system or "").lower():
            return "OK"
        kullanici = messages[0]["content"] if messages else ""
        kaynak = kullanici.split("Translate only the following text:\n\n")[-1]
        cagrilar.append(kaynak)
        basladi.set()
        serbest.wait(timeout=8)
        return _ceviri_metni(kaynak)

    app = _kurulum(monkeypatch, tmp_path, fake)
    try:
        dosya = _dosya_yaz(tmp_path)
        win = app._kitap_cevir_penceresi()
        win.update()
        win._kitap_dosya_var.set(str(dosya))
        win._kitap_baslat_btn.invoke()
        assert _pump(win, basladi.is_set)
        win._kitap_duraklat_btn.invoke()
        assert str(win._kitap_duraklat_btn.cget("text")) == "Devam"
        win._kitap_duraklat_btn.invoke()
        assert str(win._kitap_duraklat_btn.cget("text")) == "Duraklat"
        win._kitap_iptal_btn.invoke()
        serbest.set()
        assert _pump(win, lambda: hasattr(win, "_kitap_job_bitis")
                     and not win._kitap_calisiyor)
        ozet = win._kitap_job_bitis
        assert ozet.get("stopped") or ozet.get("status") != "complete"
        assert win._kitap_job_dir is not None
        win.destroy()
    finally:
        serbest.set()
        app.destroy()
