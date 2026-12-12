"""aday-155: sağlayıcı-başına en sade canlı sohbet denemesi.

Kapsam: boş anahtar ağa çıkmaz; başarı kısa durum etiketi verir ve
yanıt metnini döndürmez; hata o sağlayıcıda kalır (zincir yok);
doktor penceresinde satır-başına düğme yalnız o sağlayıcıyı dener.
Gördengeçirme: başlık simgesi metinde DEĞİL yalnız pencerededir;
anahtar/model tıklama anında taze okunur (bayat yakalama yok).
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


def test_155_bos_anahtar_aga_cikmaz(monkeypatch):
    cagrildi = []
    monkeypatch.setattr(v44, "call_api", lambda *a, **k: cagrildi.append(a) or "x")
    assert v44._canli_sohbet_testi("groq", "") == ("yok", "Anahtar yok")
    assert v44._canli_sohbet_testi("nvidia", "   ")[0] == "yok"
    assert cagrildi == []


def test_155_bilinmeyen_saglayici(monkeypatch):
    monkeypatch.setattr(v44, "call_api", lambda *a, **k: "x")
    assert v44._canli_sohbet_testi("yok-boyle", "k")[0] == "warn"


def test_155_basari_ilk_model_ve_kisa_istek(monkeypatch):
    gorulen = {}

    def sahte_call_api(provider, api_key, model, messages, system, max_completion=None):
        gorulen.update(provider=provider, api_key=api_key, model=model,
                       messages=messages, system=system,
                       max_completion=max_completion)
        return "Merhaba!"

    monkeypatch.setattr(v44, "call_api", sahte_call_api)
    kind, msg = v44._canli_sohbet_testi("groq", "giz-1234")
    assert kind == "ok"
    # ilk listeli model, kısa istek, yanıt metni göstermez
    assert gorulen["model"] == v44.PROVIDERS["groq"]["models"][0]
    assert gorulen["provider"] == "groq"
    assert gorulen["max_completion"] is not None
    assert gorulen["max_completion"] <= 32
    assert "Merhaba!" not in msg
    assert "giz-1234" not in msg
    assert gorulen["model"] in msg
    # simge yok: pencere pompası simgeyi ekler, metin çift simgeli olmasın
    assert not msg.startswith(("✓", "✗", "⚠"))


def test_155_kayitli_model_kullanilir(monkeypatch):
    modeller = []
    monkeypatch.setattr(v44, "call_api",
                        lambda p, k, m, msgs, s, max_completion=None: modeller.append(m) or "ok")
    kind, _msg = v44._canli_sohbet_testi("nvidia", "nvapi-x", "kayitli/model-1")
    assert kind == "ok"
    assert modeller == ["kayitli/model-1"]


def test_155_bos_yanit_hatadir(monkeypatch):
    monkeypatch.setattr(v44, "call_api", lambda *a, **k: "   ")
    kind, msg = v44._canli_sohbet_testi("cohere", "coh-1")
    assert kind == "err"
    assert "boş yanıt" in msg


def test_155_genel_hata_da_kisa_metin_verir(monkeypatch):
    def sahte(provider, api_key, model, messages, system, max_completion=None):
        raise RuntimeError("Sağlayıcı HTTP 503")

    monkeypatch.setattr(v44, "call_api", sahte)
    kind, msg = v44._canli_sohbet_testi("ollama", "oll-1")
    assert kind == "err"
    assert "503" in msg
    assert not msg.startswith(("✓", "✗", "⚠"))


def test_155_hata_o_saglayicida_kalir(monkeypatch):
    zincir_cagrildi = []
    monkeypatch.setattr(v44, "_call_api_chained",
                        lambda *a, **k: zincir_cagrildi.append(a) or "x")

    def sahte(provider, api_key, model, messages, system, max_completion=None):
        raise v44.APIError("Auth failed: HTTP 401", code="AUTH_FAILED",
                           user_message="⚠ NVIDIA anahtarı doğrulanamadı (HTTP 401).")

    monkeypatch.setattr(v44, "call_api", sahte)
    kind, msg = v44._canli_sohbet_testi("nvidia", "nvapi-kotu")
    assert kind == "err"
    assert "401" in msg
    assert zincir_cagrildi == []


@GUI
def test_155_pencere_satir_dugmeleri(unwrap, monkeypatch):
    gizli = {p: f"giz-{p}" for p in v44.PROVIDERS}
    monkeypatch.setattr(v44, "_load_api_key_secure", lambda p, d: gizli.get(p, ""))
    win = unwrap._anahtar_doktoru_penceresi()
    try:
        win.update()
        # satır başına bir 'Canlı test' düğmesi var (ardından duruma bakılır)
        metinler = []
        stack = [win]
        while stack:
            w = stack.pop()
            stack.extend(w.winfo_children())
            try:
                metinler.append(str(w.cget("text")))
            except Exception:
                pass
        assert metinler.count("Canlı test") >= len(v44.PROVIDERS)
        # değerler ekranda yok
        birlesik = "\n".join(metinler)
        for deger in gizli.values():
            assert deger not in birlesik
    finally:
        win.destroy()


@GUI
def test_155_satir_dugmesi_yalniz_o_saglayiciyi_dener(unwrap, monkeypatch):
    monkeypatch.setattr(v44, "_load_api_key_secure", lambda p, d: f"anahtar-{p}")
    cagrilan = []

    def sahte(provider, anahtar, model=""):
        cagrilan.append((provider, anahtar, model))
        if provider == "groq":
            return "ok", "✓ Groq canlı test tamam (openai/gpt-oss-20b)"
        return "err", f"✗ {provider} canlı test başarısız"

    monkeypatch.setattr(v44, "_canli_sohbet_testi", sahte)
    win = unwrap._anahtar_doktoru_penceresi()
    try:
        # pencere açıldıktan SONRA anahtar/kayıtlı model değişir; taze okunmalı
        monkeypatch.setattr(v44, "_load_api_key_secure",
                            lambda p, d: "taze-groq" if p == "groq" else "x")
        unwrap._settings["groq_model"] = "taze/model-1"
        win._doktor_canli_test("groq")
        assert _bekle(win, lambda: not win._doktor_calisiyor)
        assert cagrilan == [("groq", "taze-groq", "taze/model-1")]
        assert "canlı test tamam" in str(win._doktor_satirlar["groq"].cget("text"))
        # diğer satırlar dokunulmadı
        for provider in v44.PROVIDERS:
            if provider != "groq":
                assert "Denetlenmedi" in str(
                    win._doktor_satirlar[provider].cget("text"))
    finally:
        win.destroy()


def test_155_yapilan_is_yok_ve_kaynak_anchlari_var():
    src = pathlib.Path(v44.__file__).read_text(encoding="utf-8")
    assert "_canli_sohbet_testi" in src
    assert "Canlı test" in src
    # canlı test zincir kullanmaz
    bolum = src[src.index("def _canli_sohbet_testi"):src.index("def _check_models_cloud_key")]
    assert "_call_api_chained" not in bolum
    assert "call_api(" in bolum
    # düğme-sözlüğü kurulumu kaldırıldı; tek kilit bayrağıdır
    assert "_doktor_canli_dugmeleri" not in src
