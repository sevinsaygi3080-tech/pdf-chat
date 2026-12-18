"""Weakly shared, verified FastEmbed sessions for independent PDF indexes.

A pool entry is reused only when configuration and a freshly recomputed
embedding identity match. The pool itself holds only weak references; the app
window may retain its last verified session. The model's generator is synchronized
one step at a time; yielded vectors never hold the session lock.
"""
from __future__ import annotations

import hashlib
import logging
import threading
import weakref
from contextlib import contextmanager

_log = logging.getLogger('pdfchat.embedding_pool')
_pool_lock = threading.RLock()
_pool = weakref.WeakValueDictionary()
_batch_size_default: int | None = None


def set_embedding_batch_default(value: int | None) -> None:
    """Uygulama ayarından gelen embed batch boyutu (None = dokunma).

    SemanticIndex.build'in kaynak kodu embedding kimliğine girdiğinden
    batch ayarı build'e dokunmadan bu katmanda uygulanır; ayar yoksa
    çağıranın verdiği batch boyutu (mevcut davranış) korunur. Batch boyutu
    embedding kimliğini ve disk önbelleğini etkilemez.
    """
    global _batch_size_default
    _batch_size_default = max(1, min(512, int(value))) if value else None


class SharedEmbedding:
    def __init__(self, engine):
        self._engine = engine
        self._lock = threading.RLock()
        self._build_lock = threading.Lock()
        self._build_local = threading.local()
        self._identity = None
        self._safe_tokenizer = None
        self._safe_tokenizer_key = None

    def get_safe_tokenizer(self):
        """Reuse one immutable no-truncation clone per loaded tokenizer state."""
        from tokenizers import Tokenizer
        with self._lock:
            tokenizer = getattr(getattr(self._engine, 'model', None), 'tokenizer', None)
            cfg = tokenizer.truncation if tokenizer is not None else None
            limit = int(cfg['max_length']) if cfg else None
            if not limit or limit < 4:
                return None, None
            serialized = tokenizer.to_str()
            key = (limit, hashlib.sha256(serialized.encode('utf-8')).digest())
            if self._safe_tokenizer_key != key:
                clone = Tokenizer.from_str(serialized)
                clone.no_truncation()
                clone.no_padding()
                self._safe_tokenizer = clone
                self._safe_tokenizer_key = key
            return self._safe_tokenizer, limit

    @staticmethod
    def _ensure_current(check):
        if check is not None and not check():
            raise InterruptedError('Semantik indeksin belge kaydı değişti veya kapatıldı.')

    @contextmanager
    def build_slot(self, is_current=None):
        """Serialize builds, but release a stale waiter without waiting its turn."""
        self._ensure_current(is_current)
        while not self._build_lock.acquire(timeout=0.2):
            self._ensure_current(is_current)
        try:
            self._ensure_current(is_current)
            yield
        finally:
            self._build_lock.release()

    @contextmanager
    def build_scope(self, is_current):
        """Cooperative checks are local to this build thread, never other queries."""
        previous = getattr(self._build_local, 'is_current', None)
        self._build_local.is_current = is_current
        try:
            self._ensure_current(is_current)
            yield
            self._ensure_current(is_current)
        finally:
            self._build_local.is_current = previous

    def __getattr__(self, name):
        return getattr(self._engine, name)

    @contextmanager
    def _checked_model_lock(self, check):
        self._ensure_current(check)
        _tur = 0  # aday-74 teşhis: sessiz kilit-beklemesi görünür olsun
        while not self._lock.acquire(timeout=0.2):
            _tur += 1
            if _tur == 150:
                _log.warning('Havuz kilidi bekleniyor: %d tur (>30 sn)', _tur)
            self._ensure_current(check)
        try:
            self._ensure_current(check)
            yield
        finally:
            self._lock.release()

    def embed(self, documents, *args, **kwargs):
        check = getattr(self._build_local, 'is_current', None)
        if _batch_size_default is not None:
            kwargs['batch_size'] = _batch_size_default
        with self._checked_model_lock(check):
            iterator = iter(self._engine.embed(documents, *args, **kwargs))
        _pull = 0  # aday-74 teşhis: havuz aktarım-milestone
        try:
            while True:
                with self._checked_model_lock(check):
                    try:
                        vector = next(iterator)
                    except StopIteration:
                        _log.info('Havuz akışı bitti: %d vektör aktarıldı', _pull)
                        return
                self._ensure_current(check)
                _pull += 1
                if _pull % 256 == 0:
                    _log.info('Havuz: %d vektör aktarıldı', _pull)
                yield vector
        finally:
            close = getattr(iterator, 'close', None)
            if close:
                with self._lock:
                    close()


def _key(factory, kwargs):
    if not callable(factory) or not isinstance(kwargs, dict):
        return None
    try:
        if not all(isinstance(k, str) and (v is None or type(v) in (str, int, bool, float))
                   for k, v in kwargs.items()):
            return None
        key = (factory, tuple(sorted(kwargs.items())))
        hash(key)
        return key
    except (TypeError, ValueError):
        return None


def _identify(model, callback):
    try:
        with model._lock:
            identity = callback(model)
        if (not isinstance(identity, tuple) or len(identity) != 2 or
                not isinstance(identity[0], str) or len(identity[0]) != 64 or
                any(c not in '0123456789abcdef' for c in identity[0]) or
                type(identity[1]) is not int or not 1 <= identity[1] <= 65536):
            raise ValueError('Invalid embedding identity')
        return identity
    except Exception as exc:
        _log.warning('Embedding kimliği doğrulanamadı; oturum paylaşılmayacak: %s', type(exc).__name__, exc_info=True)  # aday-66: traceback-koru
        return None


def acquire_embedding(factory, kwargs, identify):
    """Return a shared handle and verified identity, or an unshared handle/None.

    Constructor/configuration changes and changed identities get new sessions.
    Old handles remain valid for their existing indexes; they are never swapped.
    The pool lock also prevents duplicate sessions from simultaneous starts.
    """
    key = _key(factory, kwargs)
    with _pool_lock:
        # Try pool lookup by factory+kwargs key first
        candidate = _pool.get(key) if key is not None else None
        if candidate is not None:
            identity = _identify(candidate, identify)
            if identity is not None and identity == candidate._identity:
                return candidate, identity

        # Key could be None if kwargs contained disallowed types;
        # fall back to identity-based pooling in that case.
        handle = SharedEmbedding(factory(**kwargs))
        identity = _identify(handle, identify)

        if identity is not None:
            # Pool by identity when factory+kwargs key is unavailable.
            # This ensures identical configurations share a session
            # even when kwargs have complex types.
            id_key = (identity, factory)
            existing = None
            with _pool_lock:
                for k, v in _pool.items():
                    if k == id_key or (isinstance(k, tuple) and k[1] is factory and k[0] == identity):
                        existing = v
                        break
            if existing is not None:
                # Ensure existing handle's identity matches
                if _identify(existing, identify) == identity:
                    existing._identity = identity
                    return existing, identity

            # Store the new handle under an identity-based key
            handle._identity = identity
            # Use a combined key so future lookups can find it
            pool_key = (identity, factory) if key is None else key
            _pool[pool_key] = handle

        return handle, identity
