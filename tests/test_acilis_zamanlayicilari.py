"""Açılış zamanlayıcı envanteri: App.__init__ + _startup_load.

Her açılış zamanlayıcısı tek yerde olmalı. Testte zamanlanmayanlar
guard'lı; testte de çalışanlar guard'sız ve gerekçeli. Yeni bir açılış
zamanlayıcısı eklenirse bu test kırmızı olur — önce buraya ekle.
"""
from pathlib import Path

import pdf_chat_app_v44 as v44

SATIRLAR = [s.strip() for s in
            Path(v44.__file__).read_text(encoding="utf-8").splitlines()]


def _liste(satir):
    return [i for i, s in enumerate(SATIRLAR) if s == satir]


def _korumali(satir):
    """Tek çağrı ve satırın kendisi test-dışı helper çağrısı."""
    idx = _liste(satir)
    assert len(idx) == 1, satir
    assert SATIRLAR[idx[0]].startswith("_test_disinda_zamanla(")


def _tek(satir):
    assert len(_liste(satir)) == 1, satir


def _altinda(satir, gorev):
    """Satır, gorev metodunun gövdesinde."""
    idx = _liste(satir)
    assert idx
    i = idx[0]
    def_idx = max(j for j in range(i + 1) if SATIRLAR[j].startswith("def "))
    assert gorev in SATIRLAR[def_idx], (satir, SATIRLAR[def_idx])


def test_acilis_zamanlayici_envanteri():
    # Testte zamanlanmaz: gerçek ev oturumlarını siler.
    _korumali("_test_disinda_zamanla(self, CONFIG.CLEANUP_DELAY_MS,"
              " self._cleanup_old_sessions_async)")
    # Testte zamanlanmaz: sistem indirmesi gerçek eve yazabilir/ağ kullanır.
    _korumali("_test_disinda_zamanla(self, 500, self._async_preload_system_data)")
    # _startup_load içinde: testte zamanlanmaz — GUI kilidi (aday153).
    _korumali("_test_disinda_zamanla(self, 900, self._eski_veri_tasima_sor)")
    _altinda("_test_disinda_zamanla(self, 900, self._eski_veri_tasima_sor)",
             "_startup_load")
    # Testte zamanlanmaz: gerçek-eve oturum sorusunu açar (aday-90j).
    _korumali("_test_disinda_zamanla(self, 0, self._check_last_session)")
    _altinda("_test_disinda_zamanla(self, 0, self._check_last_session)",
             "_startup_load")


def test_acilis_zamanlayicilari_testte_calisir_gerekceli():
    # Açılış yüklemesi: App kendisi zamanlar; testler yamalar (aday90j
    # _app_kur, aday153 unwrap) — guard yok, tek yerde.
    _tek("self.after(CONFIG.STARTUP_DELAY_MS, self._startup_load)")
    # Tk yıkıcı temizliği 1.5 sn'de bir: pencereye dokunmaz, ev riski yok.
    idx = _liste("self.after(1500, self._schedule_tk_destructor_flush)")
    assert len(idx) == 2
    assert SATIRLAR[idx[0] - 1] != "if not _test_ortami():"
    assert SATIRLAR[idx[1] - 1] != "if not _test_ortami():"
    assert not SATIRLAR[idx[0]].startswith("_test_disinda_zamanla(")
    assert not SATIRLAR[idx[1]].startswith("_test_disinda_zamanla(")
    # Başlangıç-guard uyarısı: yalnız okur ve durum satırına yazar.
    _tek("self.after(900, self._startup_guard_uyari)")
    # UI pompasını App başlatır: işçi-kuyruğu canlı (aday-20/21) — guard yok.
    idx = _liste("self.after(50, self._ui_pompa_dongusu)")
    assert len(idx) == 2
    assert SATIRLAR[idx[0] - 1] != "if not _test_ortami():"
    assert SATIRLAR[idx[1] - 1] != "if not _test_ortami():"
    # Bellek izleme: eşik 0 ise hiç kurulmaz; kurulursa testte de zararsız
    # (RAM okur, model boşaltır) — aday120 testleri adayı korur.
    _tek("self._start_memory_watch()  # aday-120")


class _SahtePencere:
    def __init__(self):
        self.cagrilar = []

    def after(self, sure, gorev):
        self.cagrilar.append((sure, gorev))


def test_test_disinda_zamanla_testte_zamanlamaz(monkeypatch):
    pencere = _SahtePencere()
    monkeypatch.setattr(v44, "_test_ortami", lambda: True)
    assert v44._test_disinda_zamanla(pencere, 0, "gorev") is False
    assert pencere.cagrilar == []


def test_test_disinda_zamanla_test_disinda_zamanlar(monkeypatch):
    pencere = _SahtePencere()
    monkeypatch.setattr(v44, "_test_ortami", lambda: False)
    assert v44._test_disinda_zamanla(pencere, 900, "gorev") is True
    assert pencere.cagrilar == [(900, "gorev")]
