"""aday-156: anahtar-kontrolu sonuclarinin en sade onbellegi.

Kapsam: ayni (saglayici, anahtar) ikinci kez sorulursa ag yok;
farkli anahtar/saglayici yeni ag istegi yapar; warn (ag/gecici)
saklanmaz; suresi dolmus kayit yenilenir; bos anahtar aga cikmaz;
anahtar degeri onbellekte tutulmaz (yalniz SHA-256 ozeti).
Onbellek ortak kontrol islevlerindedir: _check_ollama_cloud_key ve
_check_models_cloud_key. Boylece doktor ve kenar cubugu ayni kaydi
paylasir; eski testlerin sahte kontrol noktalari ayni kalir.
"""

import time

import pytest

import pdf_chat_app_v44 as v44
from test_kutuphane import GUI, _kur


@pytest.fixture(autouse=True)
def temiz_onbellek():
    v44._ANAHTAR_KONTROL_ONBELLEGI.clear()
    yield
    v44._ANAHTAR_KONTROL_ONBELLEGI.clear()


@pytest.fixture()
def unwrap(monkeypatch, tmp_path):
    app = _kur(monkeypatch, tmp_path)
    yield app
    app.destroy()


def test_156_ikinci_soru_aga_cikmaz(monkeypatch):
    cagri = []

    def sahte_ag(provider, key):
        cagri.append(provider)
        return "ok", "✓ Groq anahtarı doğrulandı"

    monkeypatch.setattr(v44, "_check_models_cloud_key_ag", sahte_ag)
    assert v44._check_models_cloud_key("groq", "gsk-1")[0] == "ok"
    assert v44._check_models_cloud_key("groq", "gsk-1")[0] == "ok"
    assert cagri == ["groq"]
    # doktor yolu da ayni kaydi gorur (ikinci yol agsiz)
    assert v44._anahtar_kontrolu("groq", "gsk-1")[0] == "ok"
    assert cagri == ["groq"]


def test_156_farkli_anahtar_ve_saglayici_yeni_ag(monkeypatch):
    cagri = []
    monkeypatch.setattr(v44, "_check_models_cloud_key_ag",
                        lambda p, k: cagri.append((p, k)) or ("ok", "✓"))
    monkeypatch.setattr(v44, "_check_ollama_cloud_key_ag",
                        lambda k: cagri.append(("ollama", k)) or ("ok", "✓"))
    v44._anahtar_kontrolu("groq", "a1")
    v44._anahtar_kontrolu("groq", "a2")          # farkli anahtar -> ag
    v44._anahtar_kontrolu("cohere", "a1")        # farkli saglayici -> ag
    v44._anahtar_kontrolu("ollama", "a1")        # ollama yolu -> ag
    v44._anahtar_kontrolu("groq", "a1")          # onbellek -> ag yok
    assert cagri == [("groq", "a1"), ("groq", "a2"),
                     ("cohere", "a1"), ("ollama", "a1")]


def test_156_err_saklanir_warn_saklanmaz(monkeypatch):
    cagri = []
    monkeypatch.setattr(v44, "_check_models_cloud_key_ag",
                        lambda p, k: cagri.append(p) or ("err", "✗ geçersiz (401)"))
    v44._check_models_cloud_key("nvidia", "nvapi-kotu")
    v44._check_models_cloud_key("nvidia", "nvapi-kotu")
    assert cagri == ["nvidia"]  # err sakli: ikinci soru agsiz

    cagri.clear()
    monkeypatch.setattr(v44, "_check_models_cloud_key_ag",
                        lambda p, k: cagri.append(p) or ("warn", "⚠ ağ yok"))
    v44._check_models_cloud_key("openrouter", "sk-or-1")
    v44._check_models_cloud_key("openrouter", "sk-or-1")
    assert cagri == ["openrouter", "openrouter"]  # warn saklanmaz: yine ag


def test_156_suresi_dolan_kayit_yenilenir(monkeypatch):
    cagri = []
    monkeypatch.setattr(v44, "_check_models_cloud_key_ag",
                        lambda p, k: cagri.append(p) or ("ok", "✓"))
    v44._check_models_cloud_key("groq", "gsk-1")
    anahtar = v44._anahtar_kontrol_anahtari("groq", "gsk-1")
    zaman, sonuc = v44._ANAHTAR_KONTROL_ONBELLEGI[anahtar]
    v44._ANAHTAR_KONTROL_ONBELLEGI[anahtar] = (zaman - 601.0, sonuc)
    v44._check_models_cloud_key("groq", "gsk-1")
    assert cagri == ["groq", "groq"]


def test_156_bos_ve_bosluklu_anahtar_aga_cikmaz(monkeypatch):
    cagri = []
    monkeypatch.setattr(v44, "_check_models_cloud_key_ag",
                        lambda p, k: cagri.append(p) or ("ok", "✓"))
    monkeypatch.setattr(v44, "_check_ollama_cloud_key_ag",
                        lambda k: cagri.append(("ollama", k)) or ("ok", "✓"))
    assert v44._anahtar_kontrolu("groq", "") == ("yok", "Anahtar yok")
    assert v44._anahtar_kontrolu("groq", "   ")[0] == "yok"
    assert v44._anahtar_kontrolu("ollama", "")[0] == "yok"
    assert cagri == []
    assert v44._ANAHTAR_KONTROL_ONBELLEGI == {}


def test_156_anahtar_degeri_saklanmaz(monkeypatch):
    monkeypatch.setattr(v44, "_check_models_cloud_key_ag", lambda p, k: ("ok", "✓"))
    gizli = "giz-deger-1234"
    v44._check_models_cloud_key("groq", gizli)
    assert gizli not in repr(v44._ANAHTAR_KONTROL_ONBELLEGI)
    (saglayici, ozet), _kayit = next(iter(v44._ANAHTAR_KONTROL_ONBELLEGI.items()))
    assert saglayici == "groq"
    assert len(ozet) == 64 and all(c in "0123456789abcdef" for c in ozet)


def test_156_onbellek_20_kayitta_sinirli(monkeypatch):
    monkeypatch.setattr(v44, "_check_models_cloud_key_ag", lambda p, k: ("ok", "✓"))
    for i in range(25):
        v44._check_models_cloud_key("groq", f"gsk-{i}")
    assert len(v44._ANAHTAR_KONTROL_ONBELLEGI) == 20


@GUI
def test_156_kenar_cubugu_ayni_onbellegi_kullanir(unwrap, monkeypatch):
    cagri = []
    monkeypatch.setattr(v44, "_check_models_cloud_key_ag",
                        lambda p, k: cagri.append((p, k)) or ("ok", "✓ Groq anahtarı doğrulandı"))
    durumlar = []
    monkeypatch.setattr(unwrap, "_set_key_status",
                        lambda kind, msg: durumlar.append((kind, msg)))

    def bekle(kosul, sure=6.0):
        son = time.time() + sure
        while time.time() < son:
            unwrap.update()
            if kosul():
                return True
            time.sleep(0.05)
        unwrap.update()
        return bool(kosul())

    unwrap._start_provider_key_check("groq", "gsk-kenar")
    assert bekle(lambda: any(k == "ok" for k, _m in durumlar))
    unwrap._start_provider_key_check("groq", "gsk-kenar")
    assert bekle(lambda: sum(1 for k, _m in durumlar if k == "ok") >= 2)
    # ikinci kontrol de onbellekten geldi: ag yalniz bir kez
    assert cagri == [("groq", "gsk-kenar")]
