"""Ev koruması: testler gerçek ev klasörüne yazamaz (fail-fast).

Geçerli yol ve ev-içi yol testleri bilinçli olarak yok: HOME geçici
klasöre ayarlı olduğu için ev-içi yol zaten geçici-dışı dalında
kalır, geçerli yol testi de korumayı çağırmaktan ibarettir.

343e95d dersi: HOME geçici klasöre çıkınca kullanıcı sitesi
(~/.local) çocuk süreçlerde görünmez olur. pytest/PyMuPDF yalnız
orada ise xdist işçileri ve çocuk süreçler import edemez.
Araçlar .venv'de olmalı; aşağıdaki test bunu doğrudan pinler.
"""
import ast
import os
import re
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


def test_ev_korumasi_modul_yamasi_gecici_icinde_gecer(monkeypatch, tmp_path):
    """tmp_path yaması kırmızı yapmaz (normal test biçimi)."""
    import pdf_chat_app_v44 as app
    monkeypatch.setattr(app, "DATA_DIR", str(tmp_path / "data"))
    conftest._gercek_evi_koru()  # istisna yoksa geçer


def test_ev_korumasi_basetemp_koku_ile_gecer(monkeypatch):
    """CI basetemp kökü: ci_yerel.sh PDFCHAT_CI_BASETEMP export eder.

    Koruma yalnız sistem geçici klasörü + bu kökü sayar; desen kolu
    yok. Kök yoksa proje içi basetemp yolu da izinli değildir.
    """
    import pdf_chat_app_v44 as app
    proje = Path(__file__).resolve().parents[1]
    kok = proje / "ci-sonuclari" / "basetemp-XXXXXX"
    veri = str(kok / "duman" / "test0" / "data")
    # Kök tanımlı değilken aynı yol izinli değildir (desen kolu yok).
    monkeypatch.delenv("PDFCHAT_CI_BASETEMP", raising=False)
    assert not conftest._yol_gecici_icinde_mi(veri)
    monkeypatch.setattr(app, "DATA_DIR", veri)
    with pytest.raises(Failed):
        conftest._gercek_evi_koru()
    monkeypatch.undo()
    # ci_yerel.sh kökü export edince yol izinli olur.
    monkeypatch.setenv("PDFCHAT_CI_BASETEMP", str(kok))
    monkeypatch.setattr(app, "DATA_DIR", veri)
    conftest._gercek_evi_koru()
    monkeypatch.undo()
    # Gerçek ev hâlâ izinli değil (HOME geçici klasör olduğundan
    # yolu sabit dizgeden kuruyoruz).
    assert not conftest._yol_gecici_icinde_mi(
        "/home/elma/.local/share/pdf-chat/data/user")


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


def _sabit_tmp_env_atamalari(kaynak: str) -> list[str]:
    agac = ast.parse(kaynak)
    kirli: set[str] = set()

    def _isimler(hedef):
        return {e.id for e in ast.walk(hedef) if isinstance(e, ast.Name)}

    def _tmp_icerir(ifade):
        return any(
            (isinstance(n, ast.Constant) and isinstance(n.value, str)
             and n.value.startswith("/tmp/"))
            or (isinstance(n, ast.Name) and n.id in kirli)
            for n in ast.walk(ifade)
        )

    for _ in range(20):
        once = len(kirli)
        for node in ast.walk(agac):
            if isinstance(node, ast.Assign) and _tmp_icerir(node.value):
                for hedef in node.targets:
                    kirli |= _isimler(hedef)
            elif (isinstance(node, ast.AnnAssign) and node.value is not None
                  and _tmp_icerir(node.value)):
                kirli |= _isimler(node.target)
        if len(kirli) == once:
            break

    env_adlari = {"PDFCHAT_DATA_DIR", "PDFCHAT_SYSTEM_DIR"}
    bulunan = []
    for node in ast.walk(agac):
        if (isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "setenv" and len(node.args) >= 2):
            ad, deger = node.args[0], node.args[1]
            if (isinstance(ad, ast.Constant) and ad.value in env_adlari
                    and _tmp_icerir(deger)):
                bulunan.append(str(ad.value))
        elif isinstance(node, ast.Assign):
            for hedef in node.targets:
                if isinstance(hedef, ast.Subscript):
                    dilim = hedef.slice
                    if (isinstance(dilim, ast.Constant)
                            and dilim.value in env_adlari
                            and _tmp_icerir(node.value)):
                        bulunan.append(str(dilim.value))
        elif isinstance(node, ast.Dict):
            for anahtar, deger in zip(node.keys, node.values):
                if (isinstance(anahtar, ast.Constant)
                        and anahtar.value in env_adlari
                        and _tmp_icerir(deger)):
                    bulunan.append(str(anahtar.value))
    return bulunan


def test_testler_veri_yolu_envini_sabit_tmp_ile_ayarlamaz():
    """Veri yolu değişkenleri ortamın geçici kökünden bağımsız olmalı."""
    kok = Path(__file__).resolve().parent
    etkilenen = [
        p.name for p in kok.glob("test_*.py")
        if _sabit_tmp_env_atamalari(p.read_text(encoding="utf-8"))
    ]
    assert etkilenen == []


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
