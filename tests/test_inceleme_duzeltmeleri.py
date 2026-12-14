"""Aday 20: dış inceleme düzeltmeleri — işçi→UI köprüsü + hızlı kazanımlar.

Kapsam: (#1) 5 işçideki doğrudan Tk after() çağrılarının kuyruk+pompa
köprüsüne bağlanması ve regresyon guard'ı; (#3) ayna tanı mesajında gerçek
bayt; (#5) yedek geri yüklemede akıtma + boyut sınırları + docstring uyumu;
(#6) ExceptionManager except-bağlamı-dışı iz koruması; (#7) çeviri paketi
yol denetiminde kardeş-önek kaçışının engellenmesi; (#8) ölü ikinci
except tk.TclError dallarının kaldırıldığının doğrulanması; (#9) tesseract
--list-langs başarısızlığının sessiz 'ok' olarak raporlanmaması.
"""

from __future__ import annotations

import ast
import io
import json
import subprocess
import sys
import threading
import types
import zipfile
from pathlib import Path

import pytest

import pdf_chat_app_v44 as a
import pdfchat_yedek as yedek
import pdfchat_translate as ceviri
import pdfchat_saglik as saglik
import pdfchat_ayna as ayna

# ═══════════ #1: işçi → UI köprüsü ═══════════

ISCI_ADLARI = ("_process_single_pdf", "_process_single_document",
               "_deliver_offline_answer", "_worker_streaming", "_worker")


def test_isci_govdelerinde_dogrudan_after_kalmadi():
    """Regresyon guard'ı (dış incelemenin önerisi): 5 işçi gövdesinde doğrudan
    Tk erişimi yasak — tümü _iscten_after köprüsünden geçmeli."""
    kaynak = Path(a.__file__).read_text(encoding="utf-8")
    agac = ast.parse(kaynak)
    satirlar = kaynak.split("\n")
    for n in ast.walk(agac):
        if isinstance(n, ast.FunctionDef) and n.name in ISCI_ADLARI:
            seg = "\n".join(satirlar[n.lineno - 1:n.end_lineno])
            assert "self.after(" not in seg, f"{n.name} doğrudan after kullanıyor"
            assert "safe_after(" not in seg, f"{n.name} doğrudan safe_after kullanıyor"
            assert "iscten_after(self," in seg, f"{n.name} köprüye bağlı değil"


def test_pompa_kuyrugu_bosaltir_ve_hatada_olmez():
    # Önce kuyruğu boşalt: paralel koşumda önceki testlerden kalıntı
    # olay olmamalı; pompa yalnız bu testin 3 olayını işlemeli.
    a.ui_pompa_adimi()
    sonuc = []
    a.UI_OLAY_KUYRUGU.put(lambda: sonuc.append("bir"))
    def _bozuk():
        raise ValueError("olay hatası pompayı öldürmemeli")
    a.UI_OLAY_KUYRUGU.put(_bozuk)
    a.UI_OLAY_KUYRUGU.put(lambda: sonuc.append("iki"))
    adet = a.ui_pompa_adimi()
    assert adet == 3 and sonuc == ["bir", "iki"]
    assert a.ui_pompa_adimi() == 0  # kuyruk boş


def test_iscten_after_is_parcasinda_tk_ye_dokunmaz():
    cagrilan = []
    sahte_app = types.SimpleNamespace(
        after=lambda *ar: cagrilan.append((ar, threading.current_thread())))
    sonuc = []
    t = threading.Thread(target=lambda: a.iscten_after(sahte_app, 0, sonuc.append, "x"))
    t.start()
    t.join()
    assert not cagrilan and not sonuc  # işçi parçacığı Tk'ye dokunmadı
    assert a.ui_pompa_adimi() == 1
    assert sonuc == ["x"]


def test_iscten_after_ana_parcacta_dogru_gecirim():
    """Aday 21: ana parçacıkta sarmalayıcı yok — (ms, fn, *args) doğal geçer."""
    cagrilan = []
    sahte_app = types.SimpleNamespace(after=lambda *ar: cagrilan.append(ar))
    a.iscten_after(sahte_app, 250, print, "merhaba")
    assert cagrilan == [(250, print, "merhaba")]


# ═══════════ #3: ayna tanı mesajı gerçek bayt ═══════════

def test_ayna_kaynak_bayt_buyuklugu_kullanir():
    kaynak = Path(ayna.__file__).read_text(encoding="utf-8")
    assert "len(parca.name and parca.name)" not in kaynak
    assert "parca.stat().st_size" in kaynak


# ═══════════ #5: yedek geri yükleme sınırları ═══════════

def _yedek_zip_yaz(yol: Path, manifestli: bool = True, icerik: bytes = b"merhaba"):
    # aday-57: aday-53 G9 manifest-İÇERİĞİ doğrular → yardımcı geçerli
    # manifest yazar (uygulama/sürüm/geçerli-üye-sayısı=1).
    with zipfile.ZipFile(yol, "w") as zf:
        if manifestli:
            zf.writestr("pdf-chat-yedek-manifest.json", json.dumps({
                "uygulama": "pdf-chat", "surum": yedek._YEDEK_SURUMU,
                "dosya_sayisi": 1}))
        zf.writestr("user/notlar.txt", icerik)


def test_yedek_normal_geri_yukleme_calisir(tmp_path):
    z = tmp_path / "y.zip"
    _yedek_zip_yaz(z)
    hedef = tmp_path / "data"
    ok, ileti, sayi = yedek.yedekten_geri_yukle(z, hedef)
    assert ok and sayi == 1
    # _gvenli_hedef 'user/' önekini soyar: data_dir doğrudan kullanıcı klasörüdür.
    assert (hedef / "notlar.txt").read_bytes() == b"merhaba"


def test_yedek_manifestsiz_reddedilir(tmp_path):
    z = tmp_path / "y.zip"
    _yedek_zip_yaz(z, manifestli=False)
    ok, ileti, _ = yedek.yedekten_geri_yukle(z, tmp_path / "d")
    assert not ok and "manifest" in ileti


def test_yedek_buyuk_uye_sinirla_reddedilir(tmp_path, monkeypatch):
    z = tmp_path / "y.zip"
    _yedek_zip_yaz(z, icerik=b"x" * 100)
    monkeypatch.setattr(yedek, "_GERI_YUKLEME_UYE_UST_BAYT", 10)
    ok, ileti, _ = yedek.yedekten_geri_yukle(z, tmp_path / "d")
    assert not ok and "büyük" in ileti


def test_yedek_docstring_uyumu():
    """Modül docstring'i artık kodla uyuşmalı: manifest DOĞRULAR."""
    kaynak = Path(yedek.__file__).read_text(encoding="utf-8")
    assert "manifest istemez" not in kaynak
    assert "manifest DOĞRULAR" in kaynak


# ═══════════ #7: kardeş-önek kaçışı engellenir ═══════════

def test_paketi_ac_kardes_onek_kacisini_reddeder(tmp_path):
    parca = tmp_path / "p.argosmodel"
    with zipfile.ZipFile(parca, "w") as zf:
        zf.writestr("pak/sentencepiece.model", b"spm")
        zf.writestr("pak/model/model.bin", b"bin")
        zf.writestr("pak/../kardes-evil/x", b"kotu")
    staging = tmp_path / "kuruluyor-x"
    staging.mkdir()
    with pytest.raises(ceviri.CeviriPaketiHata):
        ceviri._paketi_ac(parca, staging, tmp_path / "hedef")


# ═══════════ #9: sağlık denetimi returncode ═══════════

class _Sonuc:
    def __init__(self, kod, cikti=b""):
        self.returncode = kod
        self.stdout = cikti


@pytest.fixture
def sahte_ortam(monkeypatch):
    monkeypatch.setattr(saglik.shutil, "which", lambda ad: "/sahte/tesseract")
    stub = types.ModuleType("pytesseract")
    monkeypatch.setitem(sys.modules, "pytesseract", stub)


def test_ocr_list_langs_hatali_uyari_verir(sahte_ortam, monkeypatch):
    monkeypatch.setattr(saglik.subprocess, "run",
                        lambda *a, **k: _Sonuc(1))
    satir = saglik._denetle_ocr({})
    assert satir.durum == "uyari" and "hata verdi" in satir.ayrinti


def test_ocr_dilleri_tam_ok(sahte_ortam, monkeypatch):
    monkeypatch.setattr(saglik.subprocess, "run",
                        lambda *a, **k: _Sonuc(0, "eng\ntur\nosd"))
    assert saglik._denetle_ocr({}).durum == "ok"


def test_ocr_tur_yok_uyari(sahte_ortam, monkeypatch):
    monkeypatch.setattr(saglik.subprocess, "run",
                        lambda *a, **k: _Sonuc(0, "eng\nosd"))
    satir = saglik._denetle_ocr({})
    assert satir.durum == "uyari" and "Türkçe dil paketi" in satir.ayrinti


# ═══════════ #6: ExceptionManager except-dışı çağrı ═══════════

def test_exception_manager_except_disinda_cagrabilir():
    exc = ValueError("bağlamsız")
    donen = a.ExceptionManager.handle(exc, "Bağlamsız çağrı", notify_user=False,
                                      fallback="yedek")
    assert donen == "yedek"  # iz yokken de çökmez, fallback döner
    try:
        raise RuntimeError("bağlamlı")
    except RuntimeError as e:
        assert a.ExceptionManager.handle(e, "Bağlamlı", notify_user=False,
                                         fallback="yedek") == "yedek"


# ═══════════ #8: ölü ikinci except dalları kaldırıldı ═══════════

def test_olu_ikinci_tclerror_dali_yok():
    kaynak = Path(a.__file__).read_text(encoding="utf-8")
    cift = ('except tk.TclError as e:\n'
            '                        ExceptionManager.handle(e, "Widget işlemi", notify_user=False)\n'
            '                    except tk.TclError as e:')
    assert cift not in kaynak


# ═══════════ aday 24: pompa yaşam-döngüsü ═══════════

def test_pompa_app_init_te_baslar_main_ikinci_baslatmaz():
    """Aday 24: GUI testleri App'i doğrudan kurar; pompa zinciri App.__init__
    tarafından BİR KEZ başlatılmalı — main()'de ikinci başlatma çift-drenaj
    (çift mesaj) üretirdi."""
    kaynak = Path(a.__file__).read_text(encoding="utf-8")
    agac = ast.parse(kaynak)
    satirlar = kaynak.split("\n")
    init_seg = main_seg = None
    for n in ast.walk(agac):
        if isinstance(n, ast.ClassDef) and n.name == "App":
            for f in n.body:
                if isinstance(f, ast.FunctionDef) and f.name == "__init__":
                    init_seg = "\n".join(satirlar[f.lineno - 1:f.end_lineno])
        if isinstance(n, ast.FunctionDef) and n.name == "main" and main_seg is None:
            main_seg = "\n".join(satirlar[n.lineno - 1:n.end_lineno])
    assert init_seg and "self.after(50, self._ui_pompa_dongusu)" in init_seg
    assert main_seg is not None and "_ui_pompa_dongusu" not in main_seg


def test_pompa_zinciri_kuyrugu_isletir_mini_olay_dongusuyle():
    """mainloop benzeri mini döngü: işçi parçacığı kuyruğa yazar, App'e bağlı
    gerçek _ui_pompa_dongusu olayları ana 'döngüde' işler."""
    import threading as _th
    class _MiniKok:
        def __init__(self):
            self.zamanli = []
        def after(self, ms, fn=None, *args):
            self.zamanli.append((ms, fn, args))
    kok = _MiniKok()
    app_nesne = object.__new__(a.App)   # __init__ çağrılmadan gerçek metod
    app_nesne.after = kok.after         # (GUI testlerindeki Window dubleleri gibi)
    # App.__init__'in yaptığı gibi zinciri başlat (aday 24 sözleşmesi):
    app_nesne.after(50, app_nesne._ui_pompa_dongusu)
    sonuc = []
    t = _th.Thread(target=lambda: a.iscten_after(app_nesne, 0, sonuc.append, "yanit"))
    t.start()
    t.join()
    assert not sonuc  # işçi Tk'ye dokunmadı; olay kuyrukta
    _tur = 0
    while kok.zamanli and _tur < 50:    # mini mainloop
        ms, fn, args = kok.zamanli.pop(0)
        fn(*args)
        _tur += 1
        if sonuc:
            break
    assert sonuc == ["yanit"]
