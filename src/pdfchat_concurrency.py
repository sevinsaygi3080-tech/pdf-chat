"""Eşzamanlılık yardımcıları: LRUCache, LockManager, CancelSignal (v44'ten birebir).

v44 L942-1000 / L1412-1557 / L1569-1608'den taşındı. Bağımlılıklar yalnızca
threading/collections/contextlib/typing + pdfchat_errors.ExceptionManager
(CONFIG/UI/DATA_DIR: YOK — leaf-modül). Adlar v44'ten ihrak edilmeye devam
eder (v44.LRUCache, v44.LockManager, v44.CancelSignal … geçerli).

Motivasyon: 28.600 satırlık v44 monolith'inden bağımsız, sık kullanılan
yardımcıları ayırmak; testler artık yalnızca bu leaf-modülü import edebilir.
Davranış birebir korunur (LockManager hâlâ singleton, lock_mgr v44'te üretilir).
"""
from __future__ import annotations

import threading
from collections import OrderedDict
from contextlib import contextmanager
from typing import Any, Iterator

from pdfchat_errors import ExceptionManager

class LRUCache:
    """Thread-safe LRU cache."""

    def __init__(self, maxsize: int = 20):
        self.cache: OrderedDict = OrderedDict()
        self.maxsize = maxsize
        self.lock = threading.RLock()
        self._hits = 0
        self._misses = 0

    def get(self, key: Any) -> Any | None:
        with self.lock:
            if key not in self.cache:
                self._misses += 1
                return None
            self.cache.move_to_end(key)
            self._hits += 1
            return self.cache[key]

    def put(self, key: Any, value: Any) -> None:
        with self.lock:
            if key in self.cache:
                self.cache.move_to_end(key)
            self.cache[key] = value
            if len(self.cache) > self.maxsize:
                self.cache.popitem(last=False)

    def remove(self, key: Any) -> None:
        with self.lock:
            self.cache.pop(key, None)

    def remove_by_prefix(self, prefix: str) -> int:
        with self.lock:
            keys_to_remove = [
                k for k in list(self.cache.keys()) if isinstance(k, str) and k.startswith(prefix)
            ]
            for k in keys_to_remove:
                del self.cache[k]
            return len(keys_to_remove)

    # B1-04: remove_by_path kaldırıldı — clear_pdf_from_cache zaten doğru çalışıyor

    def clear(self) -> None:
        with self.lock:
            self.cache.clear()
            self._hits = 0
            self._misses = 0

    @property
    def stats(self) -> dict[str, int]:
        with self.lock:
            total = self._hits + self._misses
            return {
                "hits": self._hits,
                "misses": self._misses,
                "hit_rate": int(self._hits / total * 100) if total > 0 else 0,
                "size": len(self.cache),
            }


class LockManager:
    """
    Global lock hierarchy manager.
    Lock order: SEND -> PDF -> HISTORY -> UI
    """

    _instance = None
    _init_lock = threading.Lock()

    _initialized: bool = False

    def __new__(cls) -> LockManager:
        if cls._instance is None:
            with cls._init_lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self) -> None:
        if self._initialized:
            return

        self._locks: dict[str, tuple[int, threading.Lock | threading.RLock]] = {
            "send": (0, threading.Lock()),
            "pdf": (1, threading.RLock()),
            "history": (2, threading.RLock()),
            "ui": (3, threading.Lock()),
        }
        self._held: dict[int, set[str]] = {}
        # B1-07: _held için ayrı koruma kilidi
        self._held_lock = threading.Lock()
        # aday-60 (Y2): kilit-adı → alan-thread; çapraz-thread salımda
        # defter doğru-thread'ten temizlenir (is_held artık yanlış-cevap vermez)
        self._sahip: dict[str, int] = {}
        self._initialized = True

    def _ensure_lock(self, name: str) -> None:
        """İsim bilinmeyense otomatik kaydet (dynamic lock registration)."""
        if name not in self._locks:
            priority = len(self._locks)
            self._locks[name] = (priority, threading.Lock())

    @contextmanager
    def acquire(self, *names: str) -> Iterator[None]:
        """Acquire multiple locks in correct order."""
        if not names:
            yield
            return

        # Bilinmeyen lock isimlerini otomatik kaydet
        for n in names:
            self._ensure_lock(n)

        sorted_locks = sorted(
            [(self._locks[n][0], n, self._locks[n][1]) for n in names], key=lambda x: x[0]
        )

        thread_id = threading.get_ident()
        acquired = []

        try:
            for _priority, name, lock in sorted_locks:
                # Timeout ekle - deadlock önleme
                if not lock.acquire(timeout=5.0):
                    raise RuntimeError(f"Lock timeout: {name} — olası deadlock")
                # Önce acquired'a ekle, sonra _held güncelle (atomik)
                acquired.append((name, lock))
                with self._held_lock:
                    self._held.setdefault(thread_id, set()).add(name)
                    self._sahip[name] = thread_id

            yield

        except Exception:
            # FIX F: Exception durumunda da lock'ları düzgünce serbest bırak
            raise
        finally:
            for name, lock in reversed(acquired):
                try:
                    lock.release()
                except RuntimeError as e:
                    ExceptionManager.handle(e, "Kilit sal\u0131m\u0131")
                # aday-60: defter temizliği KİLİDİN SAHİBİ üzerinden
                with self._held_lock:
                    sahip = self._sahip.pop(name, thread_id)
                    if sahip in self._held:
                        self._held[sahip].discard(name)
                        if not self._held[sahip]:
                            del self._held[sahip]

    def try_acquire(self, name: str, timeout: float = 0) -> bool:
        """Non-blocking veya timeout'lu lock acquire."""
        self._ensure_lock(name)
        _, lock = self._locks[name]

        if timeout <= 0:
            result = lock.acquire(blocking=False)
        else:
            result = lock.acquire(timeout=timeout)

        if result:
            thread_id = threading.get_ident()
            # B1-07: _held_lock ile korumalı güncelleme
            with self._held_lock:
                if thread_id not in self._held:
                    self._held[thread_id] = set()
                self._held[thread_id].add(name)
                self._sahip[name] = thread_id

        return result

    def release(self, name: str) -> None:
        """Explicit lock release."""
        if name not in self._locks:
            return

        _, lock = self._locks[name]
        try:
            lock.release()
            # aday-60 (Y2): salımı çağıran değil kilidin SAHİBİ temizlenir
            # (ana-thread alır → worker bırakır akışında defter tutarlı kalır)
            with self._held_lock:
                sahip = self._sahip.pop(name, threading.get_ident())
                if sahip in self._held:
                    self._held[sahip].discard(name)
                    if not self._held[sahip]:
                        del self._held[sahip]
        except RuntimeError as e:
            ExceptionManager.handle(e, "Kilit sal\u0131m\u0131")

    @contextmanager
    def try_acquire_ctx(self, name: str, timeout: float = 0) -> Iterator[bool]:
        """Context manager for try_acquire with guaranteed release."""
        acquired = self.try_acquire(name, timeout)
        try:
            yield acquired
        finally:
            if acquired:
                self.release(name)

    def is_held(self, name: str) -> bool:
        thread_id = threading.get_ident()
        # B1-07: _held_lock ile korumalı okuma
        with self._held_lock:
            return thread_id in self._held and name in self._held[thread_id]

class CancelSignal:
    """
    threading.Event wrapper — eski list[bool] API'sini korur,
    içeride Event kullanır. Geriye dönük uyumlu.

    Eski kod çalışmaya devam eder:
        signal[0] = True   # cancelled_ref[0] = True ile aynı
        if signal and signal[0]:  # eski kontrol patterni
    Yeni kod da çalışır:
        signal.set()
        signal.is_set()
    """
    def __init__(self):
        self._event = threading.Event()

    # list[bool] uyumluluğu
    def __getitem__(self, idx: int) -> bool:
        return self._event.is_set()

    def __setitem__(self, idx: int, value: bool) -> None:
        if value:
            self._event.set()
        else:
            self._event.clear()

    def __bool__(self) -> bool:
        return True  # `if cancelled_ref:` kontrolü için

    # threading.Event API
    def set(self) -> None:
        self._event.set()

    def clear(self) -> None:
        self._event.clear()

    def is_set(self) -> bool:
        return self._event.is_set()

    def wait(self, timeout: float | None = None) -> bool:
        return self._event.wait(timeout)
