"""aday-159: keyring kilitli/yok uyarisi.

En sade bicim: _keyring_durumu() bos bir deneme anahtari yazip okur
ve siler; basarisizsa (kilitli/yok/paket-yok) tek satirlik uyari
metni doner. Uyarı kenar anahtar-etiketinde ve anahtar doktoru
penceresinde gorunur. Anahtar degerleri ve SONDAG verisi hicbir
zamanda metne girmez. Depo saglikliysa hicbir sey degismez.
"""

import sys
import types

import pytest

import pdf_chat_app_v44 as v44
from test_kutuphane import GUI, _kur


@pytest.fixture()
def unwrap(monkeypatch, tmp_path):
    app = _kur(monkeypatch, tmp_path)
    yield app
    app.destroy()


def _sahte_keyring(monkeypatch, write_fails=False, read_fails=False,
                   wrong_value=False):
    state = {"values": {}, "calls": []}

    def get(service, user):
        state["calls"].append(("get", service, user))
        if read_fails:
            raise RuntimeError("kilitli gizli-deger-111")
        if wrong_value:
            return "baska"
        return state["values"].get((service, user))

    def put(service, user, value):
        state["calls"].append(("put", service, user, value))
        if write_fails:
            raise RuntimeError("kilitli gizli-deger-222")
        state["values"][(service, user)] = value

    def delete(service, user):
        state["calls"].append(("del", service, user))
        state["values"].pop((service, user), None)

    monkeypatch.setitem(sys.modules, "keyring", types.SimpleNamespace(
        get_password=get, set_password=put, delete_password=delete))
    return state


def _tum_metinler(widget):
    try:
        out = [str(widget.cget("text"))]
    except Exception:  # pencere/frame metinsiz
        out = []
    for child in widget.winfo_children():
        out.extend(_tum_metinler(child))
    return out


def test_159_saglikli_keyring_ok_ve_sonde_temizlenir(monkeypatch):
    state = _sahte_keyring(monkeypatch)
    ok, msg = v44._keyring_durumu()
    assert (ok, msg) == (True, "")
    # sondaj anahtari yazildi+okundu+silindi; geride kalmadi
    assert ("pdfchat", "_aday159_sonde") not in state["values"]
    assert [c[0] for c in state["calls"]] == ["put", "get", "del"]


def test_159_yazma_hata_kilitli_metni(monkeypatch):
    _sahte_keyring(monkeypatch, write_fails=True)
    ok, msg = v44._keyring_durumu()
    assert ok is False
    assert "Keyring" in msg
    assert "gizli-deger" not in msg  # hata metni girmez


def test_159_okuma_hata_ve_yanlis_deger_kilitli(monkeypatch):
    _sahte_keyring(monkeypatch, read_fails=True)
    ok, _msg = v44._keyring_durumu()
    assert ok is False
    _sahte_keyring(monkeypatch, wrong_value=True)
    ok2, msg2 = v44._keyring_durumu()
    assert ok2 is False
    assert "gizli-deger" not in msg2


def test_159_paket_yoksa_uyari(monkeypatch):
    monkeypatch.setitem(sys.modules, "keyring", None)
    ok, msg = v44._keyring_durumu()
    assert ok is False
    assert "Keyring" in msg


@GUI
def test_159_kenar_uyarisi_ve_doktor_penceresi(unwrap, monkeypatch):
    _sahte_keyring(monkeypatch, write_fails=True)
    unwrap._update_provider_privacy_status()
    metin = str(unwrap.key_status_lbl.cget("text"))
    assert "Keyring" in metin
    # saglayici sirasi varsayilan gizli; gosterilince metin gelir (aday-157)
    assert unwrap.provider_chain_lbl.grid_info() == {}
    unwrap._toggle_provider_chain()
    unwrap._update_provider_privacy_status()
    assert "Sıra:" in str(unwrap.provider_chain_lbl.cget("text"))
    # doktor penceresi de ayni uyariyi gosterir (deger yok)
    win = unwrap._anahtar_doktoru_penceresi()
    metinler = _tum_metinler(win)
    assert any("Keyring" in t for t in metinler)
    assert not any("gizli-deger" in t for t in metinler)


@GUI
def test_159_saglikliysa_uyari_yok(unwrap, monkeypatch):
    _sahte_keyring(monkeypatch)
    win = unwrap._anahtar_doktoru_penceresi()
    metinler = _tum_metinler(win)
    assert not any("Keyring" in t for t in metinler)
