"""aday-154: en sade anahtar doktoru penceresi.

Kapsam: kaynak+uzunluk özeti (değer çıkmaz); boş anahtar ağa çıkmaz;
pencere beş sağlayıcıyı listeler ve değerleri basmaz; Denetle her
sağlayıcı için bir kez çağrılır ve sonuçları yazar.
"""

import pathlib
import time

import pytest

import pdf_chat_app_v44 as v44
from test_kutuphane import GUI, _kur


@pytest.fixture()
def unwrap(monkeypatch, tmp_path):
    app = _kur(monkeypatch, tmp_path)
    yield app
    app.destroy()


def _bekle(win, kosul, sure=8.0):
    son = time.time() + sure
    while time.time() < son:
        win.update()
        if kosul():
            return True
        time.sleep(0.05)
    win.update()
    return bool(kosul())


def test_154_ozet_kaynak_ve_uzunluk_deger_yok(monkeypatch):
    monkeypatch.setattr(v44, "_load_api_key_secure",
                        lambda p, d: {"groq": "gsk-1234", "nvidia": "nvapi-x"}[p])
    ayar = {"groq_key_source": "keyring", "nvidia_key": "nvapi-x"}
    assert v44._anahtar_ozeti("groq", ayar) == ("keyring", 8)
    # nvidia: source yok + alan vaar → ayar dosyası (değer döndürülmez)
    assert v44._anahtar_ozeti("nvidia", ayar) == ("ayar dosyası", 7)
    # boş anahtar → yok, 0
    monkeypatch.setattr(v44, "_load_api_key_secure", lambda p, d: "")
    assert v44._anahtar_ozeti("cohere", {}) == ("yok", 0)


def test_154_ozet_session_ve_env(monkeypatch):
    monkeypatch.setattr(v44, "_OTURUM_ANAHTARLARI", {"groq": "oturum-anahtar"})
    monkeypatch.setattr(v44, "_load_api_key_secure", lambda p, d: "oturum-anahtar")
    assert v44._anahtar_ozeti("groq", {"groq_key_source": "session"})[0] == "oturum"
    monkeypatch.setattr(v44, "_load_api_key_secure", lambda p, d: "env-anahtar")
    assert v44._anahtar_ozeti("groq", {}) == ("ortam değişkeni", 11)


def test_154_bos_anahtar_aga_cikmaz(monkeypatch):
    cagrildi = []
    monkeypatch.setattr(v44, "_check_ollama_cloud_key",
                        lambda k: cagrildi.append(("ollama", k)) or ("ok", "✓"))
    monkeypatch.setattr(v44, "_check_models_cloud_key",
                        lambda p, k: cagrildi.append((p, k)) or ("ok", "✓"))
    assert v44._anahtar_kontrolu("groq", "") == ("yok", "Anahtar yok")
    assert v44._anahtar_kontrolu("ollama", "") == ("yok", "Anahtar yok")
    assert cagrildi == []


def test_154_kontrol_dallari(monkeypatch):
    monkeypatch.setattr(v44, "_check_ollama_cloud_key", lambda k: ("ok", "✓ Ollama"))
    monkeypatch.setattr(v44, "_check_models_cloud_key",
                        lambda p, k: ("err", f"✗ {p}"))
    assert v44._anahtar_kontrolu("ollama", "x")[0] == "ok"
    assert v44._anahtar_kontrolu("nvidia", "x") == ("err", "✗ nvidia")


@GUI
def test_154_doktor_dugmesi_var(unwrap):
    assert hasattr(unwrap, "key_doctor_btn")
    assert str(unwrap.key_doctor_btn.cget("text")) == "Anahtar durumu"
    src = pathlib.Path(v44.__file__).read_text(encoding="utf-8")
    assert "_anahtar_doktoru_penceresi" in src
    assert "_anahtar_ozeti" in src
    assert "_anahtar_kontrolu" in src


@GUI
def test_154_pencere_listeler_deger_basmasiz(unwrap, monkeypatch):
    gizli = {"groq": "giz-1234", "ollama": "", "cohere": "coh-5678",
             "openrouter": "", "nvidia": "nvapi-9"}
    monkeypatch.setattr(v44, "_load_api_key_secure",
                        lambda p, d: gizli.get(p, ""))
    win = unwrap._anahtar_doktoru_penceresi()
    try:
        win.update()
        for provider in v44.PROVIDERS:
            assert provider in win._doktor_satirlar
            assert "Denetlenmedi" in str(
                win._doktor_satirlar[provider].cget("text"))
        # Ekrandaki tüm metinler: değer yok, yalnız kaynak+uzunluk
        metinler = []
        stack = [win]
        while stack:
            w = stack.pop()
            stack.extend(w.winfo_children())
            try:
                metinler.append(str(w.cget("text")))
            except Exception:
                pass
        birlesik = "\n".join(metinler)
        for deger in gizli.values():
            if deger:
                assert deger not in birlesik
        assert "ortam değişkeni" in birlesik
        assert "8 karakter" in birlesik
    finally:
        win.destroy()


@GUI
def test_154_denetle_her_saglayici_bir_kez(unwrap, monkeypatch):
    monkeypatch.setattr(v44, "_load_api_key_secure",
                        lambda p, d: f"anahtar-{p}")
    cagrilan = []

    def sahte(provider, key):
        cagrilan.append(provider)
        if provider == "groq":
            return "ok", "✓ Groq anahtarı doğrulandı"
        if provider == "nvidia":
            return "err", "✗ NVIDIA anahtarı geçersiz (401)"
        return "warn", "⚠ doğrulanamadı"

    monkeypatch.setattr(v44, "_anahtar_kontrolu", sahte)
    win = unwrap._anahtar_doktoru_penceresi()
    try:
        win._doktor_denetle()
        assert _bekle(win, lambda: win._doktor_bitti == len(v44.PROVIDERS))
        assert sorted(cagrilan) == sorted(v44.PROVIDERS)
        assert "doğrulandı" in str(
            win._doktor_satirlar["groq"].cget("text"))
        assert "geçersiz" in str(
            win._doktor_satirlar["nvidia"].cget("text"))
        assert str(win._doktor_durum.cget("text")) == "Denetim tamamlandı."
        # İkinci Denetle yine çalışır (kilit kalıcı değil)
        cagrilan.clear()
        win._doktor_denetle()
        assert _bekle(win, lambda: win._doktor_bitti == len(v44.PROVIDERS))
        assert sorted(cagrilan) == sorted(v44.PROVIDERS)
    finally:
        win.destroy()
