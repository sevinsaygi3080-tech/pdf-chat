"""aday-157: etkin saglayici zincirinin en sade gosterimi.

Kapsam: sira _provider_chain_sirasi ile ayni kuraldir; anahtarsiz
yedek isaretlenir; ilk halka her zaman gorunur; anahtar degeri
metne girmez; kenar etiket saglayici degisiminde tazelenir.
Yalniz gosterimdir: zincir kurma davranisi degismez.
"""

import pytest

import pdf_chat_app_v44 as v44
from test_kutuphane import GUI, _kur


@pytest.fixture()
def unwrap(monkeypatch, tmp_path):
    app = _kur(monkeypatch, tmp_path)
    yield app
    app.destroy()


def _ayar(provider_chain="", anahtarlar=None):
    ayar = {"provider_chain": provider_chain}
    for ad, deger in (anahtarlar or {}).items():
        ayar[f"{ad}_key"] = deger
    return ayar


def test_157_varsayilan_sira_ve_anahtarsiz_isareti(monkeypatch):
    monkeypatch.delenv("PDFCHAT_PROVIDER_CHAIN", raising=False)
    monkeypatch.setattr(v44, "load_settings",
                        lambda: _ayar("", {"groq": "g1", "ollama": "o1"}))
    # ilk=groq: sira groq > ollama > openrouter > nvidia; son ikisi anahtarsiz
    metin = v44._zincir_gosterim_metni("groq", _ayar("", {"groq": "g1", "ollama": "o1"}))
    assert metin == "Sıra: Groq > Ollama Cloud > OpenRouter (anahtarsız) > NVIDIA (anahtarsız) > Particle (anahtarsız)"


def test_157_ayar_sirasi_ve_ilk_halka_her_zaman(monkeypatch):
    monkeypatch.delenv("PDFCHAT_PROVIDER_CHAIN", raising=False)
    ayar = _ayar("ollama,openrouter", {"ollama": "o1"})
    monkeypatch.setattr(v44, "load_settings", lambda: ayar)
    # ilk=cohere anahtarsiz bile olsa ilk gorunur (cagiran gonderir)
    metin = v44._zincir_gosterim_metni("cohere", ayar)
    assert metin.startswith("Sıra: Cohere > ")
    assert "Ollama Cloud >" in metin
    assert "OpenRouter (anahtarsız)" in metin


def test_157_env_ayari_gecer(monkeypatch):
    monkeypatch.setenv("PDFCHAT_PROVIDER_CHAIN", "nvidia,groq")
    ayar = _ayar("", {"nvidia": "n1", "groq": "g1", "ollama": "o1", "openrouter": "r1"})
    monkeypatch.setattr(v44, "load_settings", lambda: ayar)
    metin = v44._zincir_gosterim_metni("cohere", ayar)
    assert metin == "Sıra: Cohere > NVIDIA > Groq > Ollama Cloud > OpenRouter > Particle (anahtarsız)"


def test_157_anahtar_degeri_metne_girmez(monkeypatch):
    monkeypatch.delenv("PDFCHAT_PROVIDER_CHAIN", raising=False)
    gizli = "giz-deger-9999"
    ayar = _ayar("", {"groq": gizli, "ollama": gizli})
    monkeypatch.setattr(v44, "load_settings", lambda: ayar)
    metin = v44._zincir_gosterim_metni("groq", ayar)
    assert gizli not in metin


def test_157_bilinmeyen_saglayici_duser(monkeypatch):
    monkeypatch.delenv("PDFCHAT_PROVIDER_CHAIN", raising=False)
    ayar = _ayar("yokboyle,groq", {"groq": "g1"})
    monkeypatch.setattr(v44, "load_settings", lambda: ayar)
    metin = v44._zincir_gosterim_metni("groq", ayar)
    assert "yokboyle" not in metin.lower()
    assert metin.startswith("Sıra: Groq > ")


@GUI
def test_157_kenar_etiketi_var_ve_tazelenir(unwrap, monkeypatch):
    monkeypatch.delenv("PDFCHAT_PROVIDER_CHAIN", raising=False)
    monkeypatch.setattr(v44, "load_settings",
                        lambda: _ayar("", {"groq": "g1", "ollama": "o1"}))
    monkeypatch.setattr(v44, "_load_api_key_secure",
                        lambda p, d: {"groq": "g1", "ollama": "o1"}.get(p, ""))
    assert hasattr(unwrap, "provider_chain_lbl")
    assert hasattr(unwrap, "provider_chain_toggle_btn")
    # varsayılan gizli: kalıcı satır yok, metin de yazılmaz
    assert unwrap.provider_chain_visible is False
    assert unwrap.provider_chain_lbl.grid_info() == {}
    unwrap._switch("groq")
    assert str(unwrap.provider_chain_lbl.cget("text")) == ""
    # göster demeden satır açılmaz
    unwrap._toggle_provider_chain()
    assert unwrap.provider_chain_lbl.grid_info() != {}
    unwrap._update_provider_privacy_status()
    metin = str(unwrap.provider_chain_lbl.cget("text"))
    assert metin.startswith("Sıra: Groq > ")
    assert "OpenRouter (anahtarsız)" in metin
    # saglayici degisimi ilk halkayi da degistirir (görünürken tazelenir)
    unwrap._switch("nvidia")
    metin2 = str(unwrap.provider_chain_lbl.cget("text"))
    assert metin2.startswith("Sıra: NVIDIA > ")
    # gizle deyince satır yine kapanır
    unwrap._toggle_provider_chain()
    assert unwrap.provider_chain_lbl.grid_info() == {}
