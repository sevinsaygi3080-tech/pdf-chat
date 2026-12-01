"""aday-73: boş-son grubu kabulü — tüm başarısız semantik build'lerin kökü.

Kök (12.-koşum kanıtı 2026-11-13): dilim boyu _YANIT_GRUBU (128) katına
denk gelince çocuk {adet:0, boyut:0, b64:"", son:True} gönderir; aday-60'ın
sıkı doğrulaması bunu "biçimi geçersiz" diyerek reddediyordu → 256'lık
İLK dilimin sonunda build daima ölüyordu ("Semantik build: 256/4373" kaydı
sonrası anında hata). Fix: boş-son geçerli; bozuk-yanıt reddi KORUNUR.
"""
import base64
import threading
from collections import deque
from types import SimpleNamespace

import numpy as np
import pytest

import pdfchat_embed_islem as ei

BOYUT = 384


def _grup(vecs, son):
    if vecs:
        matris = np.stack(vecs).astype("<f4", copy=False)
        return {"ok": True, "op": "embed", "adet": int(matris.shape[0]),
                "boyut": int(matris.shape[1]),
                "b64": base64.b64encode(matris.tobytes()).decode("ascii"),
                "son": son}
    return {"ok": True, "op": "embed", "adet": 0, "boyut": 0, "b64": "",
            "son": son}


def _sahte_musteri(yanitlar):
    m = ei.SurecEmbedding.__new__(ei.SurecEmbedding)
    m._yerel = None
    m._surec = None
    m._model_shim = None
    m._req_lock = threading.RLock()
    m._hizmette = 0
    m._yaz = lambda nesne: None
    kuyruk = deque(yanitlar)
    m._oku = lambda timeout=None: kuyruk.popleft() if kuyruk else None
    return m


def test_256_dilimde_bos_son_kabul_edilir():
    """Dilim=256: grup(128) + grup(128) + boş-son → 256 vektör, hatasız."""
    m = _sahte_musteri([
        _grup([np.full(BOYUT, i, dtype="<f4") for i in range(128)], False),
        _grup([np.full(BOYUT, 128 + i, dtype="<f4") for i in range(128)], False),
        _grup([], True),  # aday-73: boş-son grubu (eski kodu öldüren mesaj)
    ])
    metinler = [f"metin {i}" for i in range(256)]
    sonuc = list(m.embed(metinler, 16))
    assert len(sonuc) == 256
    assert float(sonuc[0][0]) == 0.0 and float(sonuc[255][0]) == 255.0


def test_128_kati_olmayan_dilim_aynen_calisir():
    m = _sahte_musteri([
        _grup([np.full(BOYUT, i, dtype="<f4") for i in range(128)], False),
        _grup([np.full(BOYUT, 128 + i, dtype="<f4") for i in range(44)], True),
    ])
    sonuc = list(m.embed([f"m{i}" for i in range(172)], 16))
    assert len(sonuc) == 172


def test_bos_olmayan_son_yine_reddedilmez_bos_not_son_reddedilir():
    # boş AMA son=False → geçersiz (koruma kalır); _embed_tek düzeyinde
    # (yeniden-başlatma makinesi bu testin kapsamı değil)
    m = _sahte_musteri([_grup([], False)])
    with pytest.raises(ei.SurecMusteriHatasi, match="biçimi geçersiz"):
        list(m._embed_tek(["tek"], 16))


def test_bos_son_icerikli_gelirse_reddedilir():
    m = _sahte_musteri([{"ok": True, "op": "embed", "adet": 0, "boyut": 0,
                         "b64": base64.b64encode(b"\x00" * 8).decode("ascii"),
                         "son": True}])
    with pytest.raises(ei.SurecMusteriHatasi, match="biçimi geçersiz"):
        list(m._embed_tek(["tek"], 16))


def test_bos_son_adet_sifir_boyut_pozitif_reddedilir():
    m = _sahte_musteri([{"ok": True, "op": "embed", "adet": 0, "boyut": 384,
                         "b64": "", "son": True}])
    with pytest.raises(ei.SurecMusteriHatasi, match="biçimi geçersiz"):
        list(m._embed_tek(["tek"], 16))


def test_aday73_kaynak_pinleri():
    from pathlib import Path as _P
    src = _P(ei.__file__).read_text(encoding="utf-8")
    assert "aday-73: boş-son grubu GEÇERLİDİR" in src
    assert "return  # boş-son: dilim tamam" in src
    # aday-66 bozuk-yanıt reddi hâlâ mevcut
    assert src.count('raise SurecMusteriHatasi("embedding yanıtı biçimi geçersiz")') == 2
