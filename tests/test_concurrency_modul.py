"""aday-202 modülerleştirme: eşzamanlılık yardımcılarının leaf-modülü.

LRUCache / LockManager / CancelSignal v44'ten pdfchat_concurrency.py'ye
taşındı. Bu test modülün bağımlılıksız (leaf) import edilebildiğini ve
v44'ten birebir ihrak edildiğini kanıtlar — davranış değişikliği yok.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def _v44():
    # pypdfium2 varsayılanıyla/olmadan fark etmez; yalnızca ad kimliği önemli.
    import pdf_chat_app_v44 as app
    return app


def test_leaf_modul_tek_basina_import_edilir():
    """Fresh subprocess'te v44'ü (28k satır) import etmeden modül yüklenebilir."""
    kod = (
        "import sys; sys.path.insert(0, %r); "
        "import pdfchat_concurrency as cc; "
        "assert 'pdf_chat_app_v44' not in sys.modules; "
        "assert all(hasattr(cc, n) for n in ('LRUCache','LockManager','CancelSignal')); "
        "print('OK')" % str(ROOT / "src")
    )
    son = subprocess.run([sys.executable, "-c", kod], capture_output=True, text=True)
    assert son.returncode == 0, son.stderr
    assert "OK" in son.stdout


def test_adlar_v44_ten_birebir_ihrak_edilir():
    import pdfchat_concurrency as cc

    app = _v44()
    assert app.LRUCache is cc.LRUCache
    assert app.LockManager is cc.LockManager
    assert app.CancelSignal is cc.CancelSignal
    assert app.lock_mgr is app.LockManager()  # singleton korundu


def test_lru_cache_davranisi_korundu():
    import pdfchat_concurrency as cc

    cache = cc.LRUCache(maxsize=2)
    cache.put("a", 1)
    cache.put("b", 2)
    assert cache.get("a") == 1
    cache.put("c", 3)  # 'b' en eski → atılır
    assert cache.get("b") is None
    assert cache.get("c") == 3
    assert cache.stats["hits"] == 2
    assert cache.remove_by_prefix("a") == 1


def test_cancel_signal_list_ve_event_api_uyumlulugu():
    import pdfchat_concurrency as cc

    s = cc.CancelSignal()
    assert bool(s) is True
    assert s[0] is False
    s[0] = True
    assert s.is_set() is True
    s.clear()
    assert s[0] is False
    s.set()
    assert s.wait(0) is True


def test_lock_manager_yeni_kilit_kaydi_ve_salim():
    import pdfchat_concurrency as cc

    lm = cc.LockManager()
    with lm.acquire("test-modul-kilit"):
        assert lm.is_held("test-modul-kilit") is True
    assert lm.is_held("test-modul-kilit") is False
