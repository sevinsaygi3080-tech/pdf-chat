"""Ev koruması: testler gerçek ev klasörüne yazamaz (fail-fast).

Geçerli yol ve ev-içi yol testleri bilinçli olarak yok: HOME geçici
klasöre ayarlı olduğu için ev-içi yol zaten geçici-dışı dalında
kalır, geçerli yol testi de korumayı çağırmaktan ibarettir.

343e95d dersi: HOME geçici klasöre çıkınca kullanıcı sitesi
(~/.local) çocuk süreçlerde görünmez olur. pytest/PyMuPDF yalnız
orada ise xdist işçileri ve çocuk süreçler import edemez.
Araçlar .venv'de olmalı; aşağıdaki test bunu doğrudan pinler.
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest

# pytest 8/9 ortak fail istisnası: _pytest.outcomes.Failed
from _pytest.outcomes import Failed

import conftest


def test_ev_korumasi_eksik_veriyi_durdurur(monkeypatch):
    monkeypatch.delenv("PDFCHAT_DATA_DIR", raising=False)
    with pytest.raises(Failed):
        conftest._gercek_evi_koru()


def test_ev_korumasi_gecici_disi_yolu_durdurur(monkeypatch):
    monkeypatch.setenv("PDFCHAT_SYSTEM_DIR", "/srv/pdf-chat-system")
    with pytest.raises(Failed):
        conftest._gercek_evi_koru()


def test_cocuk_surec_temp_home_altinda_araclari_bulur():
    """Çocuk süreç temp HOME altında fitz+pytest import edebilmeli.

    Ortam çocuk süreçte doğrulanır: HOME geçici klasörde olmalı;
    PYTHONPATH kullanıcı sitesini (varsa) taşımamalı — taşıması
    sorunu gizlerdi (e7b4388'in pin'i 5ec38dd'de kaldırıldı).
    Araçlar .venv'de değilse çocuk import'ta ölür; test kırmızı verir.
    """
    kod = (
        "import os, pathlib, sys;"
        "import fitz, _pytest;"
        "ev = pathlib.Path(os.environ['HOME']).resolve();"
        "print('HOME|' + str(ev));"
        "print('FITZ|' + fitz.__file__);"
        "print('PYTEST|' + _pytest.__file__)"
    )
    r = subprocess.run([sys.executable, "-c", kod], capture_output=True,
                       text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-1500:]
    satirlar = dict(l.split("|", 1) for l in r.stdout.splitlines() if "|" in l)
    ev = Path(satirlar["HOME"])
    assert str(ev).startswith(str(Path(os.environ["HOME"]).resolve()))
    for yol, ad in ((satirlar["FITZ"], "fitz"), (satirlar["PYTEST"], "pytest")):
        assert "site-packages" in yol, f"{ad}: {yol}"
    # PYTHONPATH pin'i geri gelirse bu test kırmızı vermeli:
    assert ".local" not in os.environ.get("PYTHONPATH", ""), os.environ.get("PYTHONPATH", "")