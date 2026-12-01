# aday-120 pinleri — bellek-baskısı izleyicisi + GGUF dosya-guardları.
# Kaynak: kullanıcı-onaylı harici-analiz önerisi (kod-uyumlu diff);
# kullanıcı-kuralı: "GGUF modeli dosya konumunda yoksa ısıtmaya gerek kalmaz".
# Ders-uyumu: blok-pini satır-yürüyüşü + def-önek (aday-119 dersi);
# her bare-pass gerekçe-yorumlu (aday-66/83 hijye-guard'ı işbirliği).
import pathlib
import re

KOK = pathlib.Path(__file__).resolve().parents[1]
APP = (KOK / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
MERGED = (KOK / "src" / "merged_auxiliary_modules.py").read_text(encoding="utf-8")


def blok(metin: str, fon_adi: str) -> str:
    m = re.search(rf"(?m)^[ \t]*{re.escape(fon_adi)}\(", metin)
    assert m, f"{fon_adi} bulunamadı"
    satirlar = metin[m.start():].splitlines(keepends=True)
    parca = [satirlar[0]]
    for satir in satirlar[1:]:
        if satir and not satir[0].isspace():
            break  # sonraki top-level satır → gövde bitti
        parca.append(satir)
    return "".join(parca)


def test_bellek_watch_ayar_ve_olcum_yardimcilar():
    h = blok(APP, "def _memory_watch_settings")
    assert "PDFCHAT_MEMORY_LOW_MB" in h and "PDFCHAT_MEMORY_WATCH_SEC" in h
    assert "max(lo, min(hi, int(raw)))" in h  # clamp
    o = blok(APP, "def _available_memory_mb")
    assert "/sys/fs/cgroup/memory.max" in o and "/sys/fs/cgroup/memory.current" in o
    assert "MemAvailable:" in o  # psutil-yok yedeği
    r = blok(APP, "def _release_native_memory")
    assert "gc.collect()" in r and "malloc_trim(0)" in r


def test_watch_metotlari_pompa_baglanmis():
    assert blok(APP, "def _start_memory_watch")
    assert blok(APP, "def _memory_watch_tick")
    t = blok(APP, "def _memory_watch_tick")
    assert "self._unload_semantic_model()" in t
    assert "_release_native_memory()" in t
    assert "getattr(self, '_shutting_down', False)" in t
    assert "tk.TclError" in t
    # pompa-kurulumuna bağlanmış (benzersiz site)
    assert APP.count("self._start_memory_watch()  # aday-120") == 1


def test_unload_sonunda_native_iade():
    # aday-120b pin-evrimi: MEMORY_DEBUG-gate log.info ile if-released arasına girdi
    u = blok(APP, "def _unload_semantic_model")
    assert "if released:\n            _release_native_memory()" in u
    assert "Boşaltma sonrası VmRSS=" in u


def test_gguf_dosya_guardlari():
    # [kullanıcı-kuralı] dosya-yoksa spawn-atla
    cizgi = APP.index("# Önişlem modelini arka planda ısın")
    spawn = APP[cizgi:cizgi + 400]
    assert "Path(self._preprocess_model_path).is_file()" in spawn
    ic = blok(APP, "def _warmup_preprocessor")
    assert "GGUF önişlem modeli dosyası bulunamadı; ısınma atlandı" in ic
    # merged-warmup'ta da guard (ışın-imzası: zaten-ısınılmış bloğu ardı)
    mw = MERGED[
        MERGED.index("Zaten ısınılmış"):MERGED.index("Zaten ısınılmış") + 600
    ]
    assert "not Path(self._model_path).is_file()" in mw
    assert "Önişlem modeli dosyası yok; warmup atlanıyor" in mw


def test_gc_import_ve_bare_pass_hijye():
    assert "import gc  # aday-120" in APP
    # aday-66/83 guard'ları zaten repo-geneli sayıyor; burada kritik üçüne pin:
    for gerekce in ("meminfo-okunamaz", "cgroup-yok", "libc-yok/trim-yok"):
        assert gerekce in APP, gerekce
