"""Conservative BM25 token-pipeline fingerprint; not an authenticated snapshot.

Unknown/custom backends remain usable in memory but are not persisted. The
fingerprint covers the bundled Turkish stemmer, its source/dictionaries,
chunk recipe and selected behavioral probes. It cannot prove equivalence for
every word or detect every mutation of an already-loaded analyzer.
"""
from __future__ import annotations

import hashlib
import importlib.metadata
import inspect
import json
import os
import sys
import unicodedata
from pathlib import Path


def _feed(h, value):
    value = value.encode('utf-8') if isinstance(value, str) else value
    h.update(len(value).to_bytes(8, 'big'))
    h.update(value)


# aday-176: OCR karışım katlaması — BM25 kök ÇIKTISINA uygulanır (aday-175
# ı→i'nin genişlemesi). Her karışım sınıfı tek kanonik karaktere iner:
# Türkçe-özgü harfler ASCII tabana (ş→s, ğ→g, ç→c, ö→o, ü→u); rakamlar
# OCR-şaşması harfe (0→o, 1→l, 5→s, 6→b, 8→b). Sorgu ve derlem aynı
# katlamalı kök uzayında buluşur ('fındık'/'findık' → 'findik',
# 'yağ'/'yag' → 'yag', '2021'/'2O2l' → 'bobl' (aday-196: 2→b)).
# aday-196: eksik karışım-sınıfları eklendi (9→g, 2→b, 7→t, 3→b, z→b) —
# benchmark_ocr_rakam A/B kararı: TABAN %58 → GENİŞ %93 hit@1 (60 vaka).
# Bedel: 2/3/6/8 tek harfe (b) birleşir — farklı gerçek sayılar aynı köke
# iner (106≡108); doğal sınır, kayıt: aday195-ocr-rakam-suiti-20261218.md.
# aday-198 DÜZELTMESİ: 3→b ÇIKARILDI — girdi-bazlı duyarlılık: '3'ün
# OCR-varyantları ('B','b') tr_lower+identity ile zaten 'b'ye iner; 3→b
# eşleşmeye katkısız, yalnız rakam-tarafında 2/6/8→b çarpışması üretip
# gurultu pair@5 %100→%91,7 + rakam %95→%93,3 düşürüyordu. Çıkarma sonrası:
# rakam 95,0/katlanmaz2 100, gurultu 100/0,611 (aday-176 seviyesi).
# 2→b ŞART (yoksa rakam 73,3 — Karadeniz 6B4 sınıfı çöker).
OCR_KATLAMA = str.maketrans({
    "ı": "i", "ş": "s", "ğ": "g", "ç": "c", "ö": "o", "ü": "u",
    "0": "o", "1": "l", "5": "s", "6": "b", "8": "b",
    "9": "g", "2": "b", "7": "t", "z": "b",
})


def bm25_ayarlar() -> tuple[float, float]:
    """BM25 k1/b ayarı — env ile üstüne-yazılabilir varsayılanlar.

    Varsayılanlar bm25s/rank_bm25 kütüphane-varsayılanlarıyla aynıdır
    (k1=1.5, b=0.75), yani env verilmeden davranış değişmez.
    PDFCHAT_BM25_K1 / PDFCHAT_BM25_B.
    """
    try:
        k1 = float(os.environ.get("PDFCHAT_BM25_K1") or 1.5)
    except (TypeError, ValueError):
        k1 = 1.5
    try:
        b = float(os.environ.get("PDFCHAT_BM25_B") or 0.75)
    except (TypeError, ValueError):
        b = 0.75
    return k1, b


# Sözlük satır baytları önbelleği: anahtar satırın kendi değerleridir
# (refs dahil); bir alan değişince anahtar da değişir ve baytlar
# yeniden kurulur. İşlem sırası ve baytlar eski akışla birebir aynı.
_SATIR_BAYTLARI: dict = {}


def pipeline_signature(index, lemma):
    """Return a deterministic fingerprint or None if provenance is uncertain."""
    try:
        # The normal Docker/AppImage entry point runs the application as
        # __main__. Never import a second copy of the app just to identify it.
        app = sys.modules.get(type(lemma).__module__)
        if (app is None or type(index) is not getattr(app, 'BM25PageIndex', None) or
                type(lemma) is not getattr(app, 'TurkishLemmatizer', None)):
            return None
        import pdfchat_chunking
        import zeyrek_combined as z
        from pdfchat_semantic_compat import _stable_file_hash
        h = hashlib.sha256(b'pdfchat-bm25-pipeline-v1\0')
        tok = type(index)._tokenize
        g = tok.__globals__
        for value in (inspect.getsource(type(index).build), inspect.getsource(tok),
                      inspect.getsource(g['tr_lower']), inspect.getsource(type(lemma)),
                      inspect.getsource(app.tr_lower), _stable_file_hash(Path(pdfchat_chunking.__file__))):
            _feed(h, value)
        k1, b = bm25_ayarlar()
        settings = {'stop': sorted(index._STOP_STEMS), 'stop_surface': sorted(index._STOP_SURFACE),
                    'minimum_token': g['MIN_BM25_TOKEN_LEN'],
                    # BM25 skor parametreleri motora gömülür; env değişince
                    # diskteki eski motorun yeniden kurulması gerekir.
                    'k1': k1, 'b': b,
                    'suffixes': list(app.TURKISH_SUFFIXES), 'minimum_stem': app.MIN_STEM_LEN,
                    # aday-196: katlama tablosunu İÇERİĞİYLE al — yalnız sözlük-
                    # değerlerini değiştirmek _tokenize kaynak-metnini aynı
                    # tutar ve imza bayat-indeksi yanlışlıkla geçerli sayardı.
                    'ocr_katlama': sorted((k, v) for k, v in OCR_KATLAMA.items()),
                    # v2: rank_bm25 fallback idf'sine Lucene tarzı pozitif taban;
                    # eski kayıtlar bozuk idf'li motoru yeniden kullanmasın.
                    'rank_idf_floor': 2,
                    'python': list(sys.version_info[:3]), 'unicode': unicodedata.unidata_version,
                    'active': bool(lemma.is_active)}
        _feed(h, json.dumps(settings, ensure_ascii=False, sort_keys=True, separators=(',', ':')))
        if lemma.is_active:
            analyzer = lemma._analyzer
            # Only the packaged analyzer and known dictionary types are identifiable.
            if type(analyzer) is not z.MorphAnalyzer or type(analyzer.lexicon) is not z.RootLexicon:
                return None
            try:
                _feed(h, importlib.metadata.version('nltk'))
            except importlib.metadata.PackageNotFoundError:
                _feed(h, 'nltk-absent')
            _feed(h, _stable_file_hash(Path(z.__file__)))
            root = Path(z.RootLexicon.RESOURCES_DIR)
            for relative in z.RootLexicon.DEFAULT_DICTIONARY_RESOURCES:
                name = Path(relative)
                if name.is_absolute() or '..' in name.parts:
                    return None
                _feed(h, str(name));_feed(h, _stable_file_hash(root / name))
            # Hash loaded dictionary entries too: files may have changed after
            # loading, or a user dictionary may have been added in memory.
            items = analyzer.lexicon.item_set
            count = len(items)
            # Aynı sözlük öğeleri için satır baytları süreç içinde yeniden
            # kullanılıyor; değerler değişince anahtar da değişir.
            # İşlem sırası ve baytlar eski akışla birebir aynı.
            satirlar = []
            for item in sorted(items, key=lambda obj: obj.id_):
                if type(item) is not z.DictionaryItem:
                    return None
                refs = (getattr(getattr(item, 'reference_item', None), 'id_', ''),
                        getattr(getattr(item, 'ref_item', None), 'id_', ''))
                anahtar = (item.id_, item.lemma, item.root, item.normalized_lemma,
                           item.pronunciation, str(item.primary_pos.value),
                           str(item.secondary_pos.value), str(item.index),
                           tuple(sorted(a.name for a in item.attributes)), refs)
                parca = _SATIR_BAYTLARI.get(anahtar)
                if parca is None:
                    values = (*anahtar[:8], ','.join(anahtar[8]), *refs)
                    parca = bytearray()
                    for value in values:
                        bayt = value.encode('utf-8') if isinstance(value, str) else value
                        parca.extend(len(bayt).to_bytes(8, 'big'))
                        parca.extend(bayt)
                    parca = bytes(parca)
                    _SATIR_BAYTLARI[anahtar] = parca
                satirlar.append(parca)
            h.update(b''.join(satirlar))
            if len(items) != count:
                return None
            # A small behavioral probe can catch some other in-memory/model drift.
            for word in ('kitabı', 'çocuklardan', 'istanbul', 'xyzqzxabc'):
                _feed(h, word);_feed(h, lemma._get_stem_internal(word))
            if not lemma.is_active or lemma._analyzer is not analyzer:
                return None
        return h.hexdigest()
    except Exception:
        return None


def begin_build(index):
    index._bm25_cache_signature = None
    index._bm25_identity_changed = False
    lemma = index._lemmatizer
    state = (bool(getattr(lemma, 'is_active', False)), getattr(lemma, '_analyzer', None))
    return pipeline_signature(index, lemma), state


def finish_build(index, before):
    signature, state = before
    lemma = index._lemmatizer
    after = pipeline_signature(index, lemma)
    active, analyzer = state
    if (bool(getattr(lemma, 'is_active', False)) != active or
            getattr(lemma, '_analyzer', None) is not analyzer or
            (signature is not None and after is not None and signature != after)):
        index._bm25_identity_changed = True
    elif signature is not None and signature == after:
        index._bm25_cache_signature = signature
