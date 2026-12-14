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
    monkeypatch.setenv("PDFCHAT_DATA_DIR", str(Path(os.environ.get("HOME", "/tmp")) / "user"))


def test_ev_korumasi_gecici_disi_yolu_durdurur(monkeypatch):
    monkeypatch.setenv("PDFCHAT_SYSTEM_DIR", "/srv/pdf-chat-system")
    with pytest.raises(Failed):
        conftest._gercek_evi_koru()
    monkeypatch.setenv("PDFCHAT_SYSTEM_DIR", str(Path(os.environ.get("HOME", "/tmp")) / "system"))


def test_ev_korumasi_modul_veri_yamasi_durdurur(monkeypatch):
    """app.DATA_DIR yaması ev korumasını aşamaz (madde-14 pin).

    Koruma fixture'ı testten önce ve sonra denetler; son-deneyim
    monkeypatch geri-almasından önce koşar, yamayı aynı testte
    yakalar. Burada doğrudan fixture çağrısıyla pinlenir.
    """
    import pdf_chat_app_v44 as app
    monkeypatch.setattr(app, "DATA_DIR", "/home/elma/.config/pdf-chat/data/user")
    with pytest.raises(Failed):
        conftest._gercek_evi_koru()
    monkeypatch.undo()


def test_ev_korumasi_modul_yamasi_gecici_icinde_gecer(monkeypatch):
    """tmp_path yaması kırmızı yapmaz (normal test biçimi)."""
    import pdf_chat_app_v44 as app
    monkeypatch.setattr(app, "DATA_DIR", "/tmp/pdfchat-tests-x/data")
    conftest._gercek_evi_koru()  # istisna yoksa geçer


def test_ev_korumasi_proje_basetemp_yamasi_gecer(monkeypatch):
    """CI basetemp'i proje içinde: ci-sonuclari/basetemp-* altı izinli.

    56b63f1 basetemp'i proje içine aldı; 31bc3c5 kapanış denetimi
    yalnız /tmp altını izinli sayıyordu ve duman adımında 5 test
    teardown hatası verdi (2026-12-14 tam CI kanıtı).
    """
    import pdf_chat_app_v44 as app
    kok = Path(__file__).resolve().parents[1] / "ci-sonuclari" / "basetemp-XXXXXX"
    monkeypatch.setattr(app, "DATA_DIR", str(kok / "duman" / "test0" / "data"))
    conftest._gercek_evi_koru()  # istisna yoksa geçer
    monkeypatch.undo()
    # Aynı desenin basetemp- olmayan kardeşi izinli değil.
    assert not conftest._yol_gecici_icinde_mi(
        str(Path(__file__).resolve().parents[1] / "ci-sonuclari" / "baska" / "data"))
    # Gerçek ev hâlâ izinli değil (HOME geçici klasör olduğundan
    # yolu sabit dizgeden kuruyoruz).
    assert not conftest._yol_gecici_icinde_mi(
        "/home/elma/.local/share/pdf-chat/data/user")
    # PDFCHAT_CI_BASETEMP kökü ayrıca izinli sayılır.
    ozel = Path(__file__).resolve().parents[1] / "ci-sonuclari" / "ozel-kok"
    assert not conftest._yol_gecici_icinde_mi(str(ozel / "user"))
    monkeypatch.setenv("PDFCHAT_CI_BASETEMP", str(ozel))
    assert conftest._yol_gecici_icinde_mi(str(ozel / "user"))


def test_ev_korumasi_aux_modul_yamasi_durdurur(monkeypatch):
    """aux.DATA_DIR yaması da aynı testte yakalanır: aux ayrı
    modul-değerini tutar ve yazma noktası onu okur."""
    import merged_auxiliary_modules as aux
    monkeypatch.setattr(aux, "DATA_DIR", "/home/elma/.local/share/pdf-chat/data/user")
    with pytest.raises(Failed):
        conftest._gercek_evi_koru()
    monkeypatch.undo()


def test_ev_korumasi_fixture_son_deneyimi_var():
    """_test_veri_yolu_korumasi fixture kapanışında da denetler.

    Kaynak: fixture gövdesinde yield sonrası _gercek_evi_koru()
    çağrısı olmalı; yoksa test-gödesi yamasını bir sonraki test
    yakalar (geç kalan kırmızı).
    """
    import inspect
    kaynak = inspect.getsource(conftest._test_veri_yolu_korumasi.__wrapped__)
    # 'yield' yorumlarda da geçer; ilk kod-yield'i bul: satır başı girintili tek başına
    import re
    parca = re.split(r'(?m)^\s*yield\s*$', kaynak)
    assert len(parca) == 2, kaynak
    assert "_gercek_evi_koru" in parca[0]  # ön-deneyim
    assert "_gercek_evi_koru" in parca[1]  # son-deneyim
    imza = inspect.signature(conftest._test_veri_yolu_korumasi.__wrapped__)
    assert "monkeypatch" in imza.parameters  # kapanış sırası garantisi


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
