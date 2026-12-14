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


def test_ev_korumasi_modul_veri_yamasi_durdurur(monkeypatch):
    """app.DATA_DIR yaması ev korumasını aşamaz (madde-14 pin).

    Autose fixture her testten önce _gercek_evi_koru() çağırır. Bu
    fixture _gercek_evi_koru'nun çağırdığı zaman modul-değerini
    görür; yama test-gödesi içinde uygulanırsa fixture onu görmez.
    Pin için fixture'ı doğrudan çağırıyoruz: modul-değeri önce
    yamanır, sonra denetim. Kırmızı beklenir.
    """
    import pdf_chat_app_v44 as app
    monkeypatch.setattr(app, "DATA_DIR", "/home/elma/.config/pdf-chat/data/user")
    with pytest.raises(Failed):
        conftest._gercek_evi_koru()


def test_ev_korumasi_modul_yamasi_gecici_icinde_gecer(monkeypatch):
    """tmp_path yaması kırmızı yapmaz (normal test biçimi)."""
    import pdf_chat_app_v44 as app
    monkeypatch.setattr(app, "DATA_DIR", "/tmp/pdfchat-tests-x/data")
    conftest._gercek_evi_koru()  # istisna yoksa geçer


def test_cocuk_surec_temp_home_altinda_araclari_bulur():
    """Çocuk süreç temp HOME altında fitz+pytest import edebilmeli.

    Pin'in özü yalnız çocuk import'udur: araçlar yalnız kullanıcı
    sitesindeyse (343e95d) çocuk ölür. HOME ve PYTHONPATH satırları
    pin değildir; çocuk ortamını kanıt olarak basar (kırmızı mesajda
    görülür) ama assert edilmez. PYTHONPATH'in .local içermesi
    meşru bir manuel koşu biçimidir; onu kırmızı yapmak yanlış olur.
    """
    kod = (
        "import os, pathlib;"
        "import fitz, _pytest;"
        "print('HOME|' + str(pathlib.Path(os.environ['HOME']).resolve()));"
        "print('PYTHONPATH|' + os.environ.get('PYTHONPATH', ''));"
        "print('FITZ|' + fitz.__file__);"
        "print('PYTEST|' + _pytest.__file__)"
    )
    r = subprocess.run([sys.executable, "-c", kod], capture_output=True,
                       text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-1500:]
    satirlar = dict(l.split("|", 1) for l in r.stdout.splitlines() if "|" in l)
    for ad in ("HOME", "PYTHONPATH", "FITZ", "PYTEST"):
        assert ad in satirlar, r.stdout
    # site-packages kalıbı sabit bir dizge değildir: bazı dağıtımlarda
    # site-packages yerine dist-packages olur. Yalnız dosya varlığı pinlenir.
    for ad in ("FITZ", "PYTEST"):
        assert Path(satirlar[ad]).is_file(), satirlar[ad]
