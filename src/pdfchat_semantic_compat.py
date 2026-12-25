"""Conservative compatibility fingerprint for persisted FastEmbed vectors.

This is an accidental-mismatch guard, not an authenticated cache or an atomic
model snapshot. Unknown files, backends, tokenizers or probes disable disk
caching without disabling the in-memory semantic index.
"""
from __future__ import annotations

import hashlib
import importlib.metadata
from pathlib import Path
import os
import numpy as np
from pdfchat_models import MODEL_NAME
import pdfchat_chunking

# Bump when SemanticIndex.build's embedding/slicing/aggregation recipe changes.
# +e5-prefix-v1: e5-large için query:/passage: ön eklendi (eski diske yazılmış
# e5 vektörleri ön eksiz olduğundan geçersiz sayılır).
SEMANTIC_BUILD_RECIPE = 'token-bounded-weighted-by-codepoints-v2+e5-prefix-v1'
_PROBES = ('Kısa bir Türkçe cümle: deniz ve orman.',
           'Second test, 12.3 and Unicode: şğü e\u0301.',
           'embedding compatibility check with several tokens')


def _feed(digest, value: bytes) -> None:
    digest.update(len(value).to_bytes(8, 'big'))
    digest.update(value)


def _stable_file_hash(path: Path) -> bytes:
    before = path.stat()
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        opened = os.fstat(stream.fileno())
        if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns):
            raise ValueError('Model dosyası okunmadan değişti')
        while block := stream.read(1024 * 1024):
            digest.update(block)
        after_open = os.fstat(stream.fileno())
    after = path.stat()
    key = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
    if key(before) != key(after_open) or key(before) != key(after):
        raise ValueError('Model dosyası okunurken değişti')
    return digest.digest()


def _embedding_identity(model, *, recipe_source: str = "") -> tuple[str, int]:
    """Identify loaded default model and engine. Raises if verification is unsure."""
    if getattr(model, 'model_name', None) != MODEL_NAME:
        raise ValueError('Bilinmeyen embedding modeli')
    inner = model.model
    root = Path(inner._model_dir)
    weight = Path(inner.model_description.model_file)
    if weight.is_absolute() or '..' in weight.parts:
        raise ValueError('Geçersiz model dosyası yolu')
    tokenizer = inner.tokenizer
    serialized = tokenizer.to_str()
    truncation = tokenizer.truncation
    if not truncation or int(truncation['max_length']) < 4:
        raise ValueError('Embedding tokenizer sınırı bilinmiyor')
    digest = hashlib.sha256(b'pdfchat-semantic-embedding-identity-v1\0')
    _feed(digest, MODEL_NAME.encode()); _feed(digest, SEMANTIC_BUILD_RECIPE.encode())
    _feed(digest, recipe_source.encode("utf-8"))
    _feed(digest, (type(inner).__module__ + '.' + type(inner).__qualname__).encode())
    for package in ('fastembed', 'onnxruntime', 'tokenizers', 'numpy'):
        _feed(digest, package.encode()); _feed(digest, importlib.metadata.version(package).encode())
    _feed(digest, _stable_file_hash(Path(pdfchat_chunking.__file__)))
    _feed(digest, serialized.encode('utf-8'))
    for filename in (str(weight), 'tokenizer.json', 'tokenizer_config.json', 'special_tokens_map.json', 'config.json'):
        _feed(digest, filename.encode('utf-8'))
        _feed(digest, _stable_file_hash(root / filename))
    vectors = list(model.embed(list(_PROBES), batch_size=len(_PROBES)))
    if len(vectors) != len(_PROBES):
        raise ValueError('Embedding deneme sayısı hatalı')
    dimension = None
    for text, vector in zip(_PROBES, vectors, strict=True):
        arr = np.asarray(vector, dtype='<f4')
        if arr.ndim != 1 or not arr.size or arr.size > 65536 or not np.isfinite(arr).all():
            raise ValueError('Embedding denemesi geçersiz')
        if dimension is not None and arr.size != dimension:
            raise ValueError('Embedding boyutu tutarsız')
        dimension = int(arr.size)
        _feed(digest, text.encode('utf-8')); _feed(digest, arr.tobytes())
    return digest.hexdigest(), dimension


def embedding_identity(model, *, recipe_source: str = "") -> tuple[str, int]:
    # A shared session must not run inference while its tokenizer/engine and
    # probe outputs are being fingerprinted. RLock permits the probe's embed.
    from pdfchat_embedding_pool import SharedEmbedding
    # aday-44: süreç-ayrık motor için kimlik ÇOCUKTAKİ gerçek modelle
    # hesaplanır — kabuk-nesnenin type(inner) özeti yerel yoldan sapardı.
    from pdfchat_embed_islem import SurecEmbedding
    if isinstance(model, SharedEmbedding):
        motor = getattr(model, "_engine", None)
        if isinstance(motor, SurecEmbedding):
            return motor.kimlik(recipe_source=recipe_source)
        with model._lock:
            return _embedding_identity(model, recipe_source=recipe_source)
    if isinstance(model, SurecEmbedding):
        return model.kimlik(recipe_source=recipe_source)
    return _embedding_identity(model, recipe_source=recipe_source)


def embedding_signature(model) -> str:
    return embedding_identity(model)[0]
