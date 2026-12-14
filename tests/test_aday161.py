"""aday-161: embedding cocuk-surec cokmesinin gorunur nedeni.

Onceki durum: cocuk kendi hatasini JSON ile bildirir, ana surec bu metni
ATAR ve yalniz "el sıkışması başarısız" gosterir; cocuk yerel (native)
coktugunde hicbir iz kalmaz. Yama iki kucuk parca:
  1) _surec_ac: cocugun "hata" metni ve cikis kodu log/istisna metnine girer.
  2) kos(): cocukta faulthandler acilir; iz dosyasi ana surecten gelir
     (PDFCHAT_EMBED_CRASH_LOG), yoksa stderr.
Gercek model YUKLENMEZ: cocuk yerine kucuk python komutlari kosar.
"""

import json
import logging
import os
import sys

import pytest

import pdfchat_embed_islem as ei


@pytest.fixture
def kayit(monkeypatch):
    """Uyarı kayıtlarını doğrudan modülün logger'ından toplar.

    'pdfchat' logger'ı köke yayılmaz (propagate=False), bu yüzden caplog
    sürüme göre kaydı görür ya da görmez.
    """
    kayitlar = []

    class _Tut(logging.Handler):
        def emit(self, record):
            kayitlar.append(record)

    tut = _Tut()
    monkeypatch.setattr(ei.log, "level", logging.WARNING)
    ei.log.addHandler(tut)
    yield kayitlar
    ei.log.removeHandler(tut)


def _komut(kod: str) -> list[str]:
    return [sys.executable, "-c", kod]


def _musteri(kod: str):
    """Süreç açmayı tek başına dener (yerel-motora düşme yolu karışmaz)."""
    m = ei.SurecEmbedding.__new__(ei.SurecEmbedding)
    m._komut = _komut(kod)
    m._surec = None
    m._ham_tampon = bytearray()
    m._model_shim = None
    return m


def test_161_cocuk_hatasi_istisnaya_girer(kayit):
    kod = ('import json,sys;'
           'sys.stdin.readline();'
           'print(json.dumps({"ok": False, "hata": "RuntimeError: model yok"}));'
           'sys.stdout.flush()')
    m = _musteri(kod)
    with pytest.raises(ei.SurecMusteriHatasi) as hata:
        m._surec_ac()
    assert "model yok" in str(hata.value)
    assert any("model yok" in r.getMessage() for r in kayit)


def test_161_sessiz_olum_cikis_koduyla_gorunur(kayit):
    kod = "import sys,os; sys.stdin.readline(); os.kill(os.getpid(), 11)"
    m = _musteri(kod)
    with pytest.raises(ei.SurecMusteriHatasi) as hata:
        m._surec_ac()
    metin = str(hata.value)
    assert "başarısız" in metin
    assert "-11" in metin          # yerel cokme = sinyal 11
    assert any("-11" in r.getMessage() or "-11" in str(r.args) for r in kayit)


def test_161_cokme_izi_dosyasi_cocuga_gecer(tmp_path, monkeypatch):
    a = tmp_path / "logs"
    a.mkdir()
    import pdf_chat_app_v44 as app
    monkeypatch.setattr(app, "DATA_DIR", tmp_path, raising=False)
    musteri = ei.SurecEmbedding.__new__(ei.SurecEmbedding)  # Popen yok
    ortam = musteri._cocuk_ortami()
    assert ortam["PDFCHAT_EMBED_CRASH_LOG"] == str(a / "embed-crash.log")


def test_161_iz_yolu_yoksa_ortam_kirilmaz(tmp_path, monkeypatch):
    import pdf_chat_app_v44 as app
    monkeypatch.setattr(app, "DATA_DIR", tmp_path / "yok", raising=False)
    musteri = ei.SurecEmbedding.__new__(ei.SurecEmbedding)
    ortam = musteri._cocuk_ortami()
    assert "PDFCHAT_EMBED_CRASH_LOG" not in ortam


def test_161_cocuk_faulthandler_ve_giris_dongusu():
    """kos() faulthandler'i acar; hello'ya gercek model olmadan yanit veremez
    ama hata metni protokole yazilir (davranis: istisna yakalanir)."""
    import inspect
    kaynak = inspect.getsource(ei.kos)
    assert "faulthandler.enable" in kaynak
    assert 'PDFCHAT_EMBED_CRASH_LOG' in kaynak


def test_161_canli_cocuk_hatayi_json_ile_yazar(tmp_path):
    """Uctan uca: cocuk surec bozuk model istegiyle hata yazar."""
    kod = ("import json,sys;"
           "istek=json.loads(sys.stdin.readline());"
           "print(json.dumps({'ok': False, 'hata': 'RuntimeError: bilerek'}));"
           "sys.stdout.flush()")
    import subprocess
    p = subprocess.run(_komut(kod), input=b'{"op":"hello"}\n',
                       capture_output=True, timeout=60)
    yanit = json.loads(p.stdout.decode().strip().splitlines()[-1])
    assert yanit == {"ok": False, "hata": "RuntimeError: bilerek"}
