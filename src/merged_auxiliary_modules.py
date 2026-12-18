#!/usr/bin/env python3
"""
Merged Auxiliary Modules for PDF Chat v44+
Consolidates all auxiliary scripts into a single cohesive file.

Source modules merged:
  - document_processor.py   → DocumentData, DocumentProcessor ABC, TXTProcessor, HTMLProcessor, MarkdownProcessor, MultiFormatDocumentProcessor
  - advanced_processors.py  → PDFProcessor (full), DOCXProcessor, EPUBProcessor, ODTProcessor, RTFProcessor, EPUBToPDFConverter, register_advanced_processors
  - multi_format_integration.py → UniversalDocumentProcessor, read_document_universal, etc.
  - semantic_search_patch.py → TurkishNormalizer v3, chunk_document v3, _VectorDiskCache v3, SemanticSearchEngine v3
  - bm25s_patch.py          → BM25PageIndexFast (full with _STOP_STEMS, _tokenize, build, get_top_pages)
  - librarian_mode.py       → TaskType, PageIntent, LibrarianPlan, LibrarianMode (full with PyMuPDF)
  - pdf_page_processor.py   → PDFPageProcessor
  - local_preprocessor.py   → LocalPreprocessor (aday-61 G2: ThreadedLocalPreprocessor/PreprocessingResult silindi)
  - old merged              → FileConverter, Pymupdf4llmPatch, PDF Cache (aday-61 G2: TableSupport,
                              RuntimeProtectionLinux, VNLPActivationResult, VNLPPatch, MACDetector,
                              JsonToTomlConverter silindi)
"""

from __future__ import annotations

import os
import sys
import re
import json
import logging
import time
import threading
import hashlib
import socket
import uuid
import queue
import pickle
from typing import Any, Callable, Dict, TypedDict

# aday-91 F8: modül tek-başına import edildiğinde de motor-kapısı çalışır
import pdfchat_fitz_compat as _fitz_compat
_fitz_compat.uygula()

# aday-176: OCR karışım katlaması — yaprak modüldeki paylaşımlı tablo.
from pdfchat_bm25_compat import OCR_KATLAMA

# requests opsiyonel bağımlılık — ağ erişimi gerektiren exception tipleri için
try:
    import requests
except ImportError:  # pragma: no cover
    requests = None  # type: ignore[assignment]
from pathlib import Path
from dataclasses import dataclass, field
from functools import lru_cache
from abc import ABC, abstractmethod
from datetime import datetime
from enum import Enum

# SpaCy opsiyonel bağımlılık — cümle bazlı context optimizasyonu için
try:
    import spacy as _spacy_mod
    _SPACY_AVAILABLE = True
    _SPACY_NLP = None
    _SPACY_MODEL_LOADED = False
except ImportError:
    _SPACY_AVAILABLE = False
    _SPACY_NLP = None
    _SPACY_MODEL_LOADED = False

log = logging.getLogger("pdfchat.merged_auxiliary")  # A17: pdfchat hiyerarşisine bağla

# A17 guard: Logger isimlendirme + propagation regression koruması.
# Biri yanlışlıkla "merged_auxiliary" (pdfchat.'siz) veya propagate=False
# yazarsa, loglar sessizce pdfchat.log'a ulaşmayı durdurur — bu guard
# uygulama başlangıcında patlar, sessiz kaybolma olmaz.
assert log.name.startswith("pdfchat."), \
    f"Logger 'pdfchat.' ile başlamalı, gerçek: {log.name!r}"
assert log.propagate is True, \
    f"Logger.propagate True olmalı (pdfchat handler'ına mesaj akışı için): {log.name}"


def tr_lower_saf(text: str) -> str:
    """tr_lower'\u0131n \u00f6nbelleksiz karde\u015fi (aday 9).

    Sayfa metinleri / sohbet i\u00e7erikleri gibi b\u00fcy\u00fck dizelerde lru_cache
    bellekte birikir; bu variant \u00f6nbelleksizdir ve \u00e7\u0131kt\u0131 birebir ayn\u0131d\u0131r.
    """
    return (text or "").replace('\u0130', 'i').replace('I', '\u0131').lower().replace('i\u0307', 'i')


@lru_cache(maxsize=4096)
def _tr_lower_onbellekli(text: str) -> str:
    """Kısa metinler için lru katmanı (aday-48)."""
    return tr_lower_saf(text)


def tr_lower(text: str) -> str:
    """Türkçe-safe lowercase — Python'un .lower() hatasını düzeltir.

    Python'da 'İ'.lower() → 'i̇' (U+0069 + U+0307, 2 karakter) olur.
    Bu, BM25/Semantic search'te "İngilizce" → "i̇ngilizce" yapar ve
    "ingilizce" araması eşleşmez.

    aday-48: kısa metinler önbellekli; >1024 kr belge-parçaları (sayfa
    metinleri gibi tek-kullanımlık dizeler) 4096-girişli lru'yu doldurmasın
    diye önbelleksiz kardeşe gider. Çıktı iki yolda da BİREBİR aynıdır;
    ad (kimlik-pini: app.tr_lower is aux.tr_lower) korunur.
    Kullanım: query.lower() YERİNE tr_lower(query) kullan.
    """
    if len(text or "") > 1024:
        return tr_lower_saf(text)
    return _tr_lower_onbellekli(text)


# A17: propagate = False KALDIRILDI
# Eskiden: log.propagate = False (root logger'a yazmayı engelliyordu)
# Şimdi: pdfchat.merged_auxiliary → pdfchat hiyerarşisi, propagate=True (default)
# Bu sayede merged_auxiliary'nin log'ları pdfchat.log dosyasına akıyor.

# ============================================================================
# CONDITIONAL IMPORTS (consolidated at top)
# ============================================================================

try:
    import fitz  # PyMuPDF
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False

try:
    import diskcache
    DISKCACHE_AVAILABLE = True
except ImportError:
    DISKCACHE_AVAILABLE = False

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False
    np = None

try:
    from fastembed import TextEmbedding
    FASTEMBED_AVAILABLE = True
except ImportError:
    FASTEMBED_AVAILABLE = False
    TextEmbedding = None

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

try:
    import pdfplumber
    PDFPLUMBER_AVAILABLE = True
except ImportError:
    PDFPLUMBER_AVAILABLE = False

try:
    import pymupdf4llm
    PYMUPDF4LLM_AVAILABLE = True
except ImportError:
    PYMUPDF4LLM_AVAILABLE = False

try:
    from vnlp import Normalizer, NamedEntityRecognizer
    VNLP_AVAILABLE = True
except ImportError:
    VNLP_AVAILABLE = False

try:
    from weasyprint import HTML, CSS
    WEASYPRINT_AVAILABLE = True
except ImportError:
    WEASYPRINT_AVAILABLE = False

try:
    import bm25s
    BM25S_AVAILABLE = True
except ImportError:
    BM25S_AVAILABLE = False

try:
    from rank_bm25 import BM25Okapi
    RANK_BM25_AVAILABLE = True
except ImportError:
    BM25Okapi = None
    RANK_BM25_AVAILABLE = False

try:
    from llama_cpp import Llama
    LLAMA_CPP_AVAILABLE = True
except ImportError:
    LLAMA_CPP_AVAILABLE = False
    Llama = None

try:
    from llama_cpp import StoppingCriteriaList
except ImportError:
    StoppingCriteriaList = None

try:
    import tomli_w
    TOML_AVAILABLE = True
except ImportError:
    TOML_AVAILABLE = False

try:
    import tomllib as _tomllib_mod
except ImportError:
    try:
        import tomli as _tomllib_mod  # type: ignore[no-redef]
    except ImportError:
        _tomllib_mod = None  # type: ignore[assignment]

# GUI imports for PdfVisualViewer (conditional)
try:
    import tkinter as tk
    import customtkinter as ctk
    GUI_AVAILABLE = True
except ImportError:
    GUI_AVAILABLE = False

try:
    from tkinterweb import HtmlFrame
    TKWEB_AVAILABLE = True
except ImportError:
    TKWEB_AVAILABLE = False

try:
    from rapidfuzz.distance import Levenshtein as _rf_levenshtein
    RAPIDFUZZ_AVAILABLE = True
except ImportError:
    RAPIDFUZZ_AVAILABLE = False
    _rf_levenshtein = None  # type: ignore[assignment]  # guard: if RAPIDFUZZ_AVAILABLE: ile korunuyor

# ============================================================================
# FALLBACK DEFINITIONS (when pdf_chat_app_v44 is not available)
# ============================================================================
# NOT: Modül seviyesinde from pdf_chat_app_v44 import YAPILAMAZ çünkü
# CIRCULAR IMPORT oluşur:
#   pdf_chat_app_v44 → merged_auxiliary_modules → pdf_chat_app_v44 (kısmen yüklü)
#
# ÇÖZÜM: Modül seviyesinde import DENEMİYOR, sadece fallback kullanılıyor.
# Gerçek import _lazy_get_main_module() ile fonksiyon içine ERTELENİYOR.
# Bu sayede pdf_chat_app_v44 tamamen yüklendikten SONRA bile
# gerçek CONFIG/TurkishLemmatizer erişilebilir olur.
# ============================================================================

MIN_BM25_TOKEN_LEN = 2
DATA_DIR = str(Path(os.environ.get('PDFCHAT_DATA_DIR') or (Path(os.environ.get('XDG_DATA_HOME') or '~/.local/share').expanduser() / 'pdf-chat/data/user')).expanduser())


# ══════════════════════════════════════════════════════════════════
#  UNIFIED CHUNK PIPELINE — Paylaşılan paragraf bazlı bölücü
#  BM25PageIndexFast ve SemanticSearchEngine aynı granülaritede çalışır
# ══════════════════════════════════════════════════════════════════

class TurkishLemmatizer:  # pragma: no cover
    """Fallback TurkishLemmatizer when pdf_chat_app_v44 is not available."""

    def get_stem(self, word: str) -> str:
        return word.lower()


class _FallbackCONFIG:  # pragma: no cover
    """Fallback CONFIG when pdf_chat_app_v44 is not available."""
    SEMANTIC_SEARCH_ENABLED = True
    SEMANTIC_MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    SEMANTIC_TOP_K = 5
    SEMANTIC_CHUNK_WORDS = 120
    SEMANTIC_CHUNK_OVERLAP = 20
    SEMANTIC_BM25_WEIGHT = 0.4
    SEMANTIC_EMBED_WEIGHT = 0.6
    SEMANTIC_RETRIEVAL_INTERVAL_SEC = 30
    SEMANTIC_VECTOR_CACHE = True
    # A9: Reranker ayarları
    RERANKER_ENABLED = False
    RERANKER_MODEL_DIR = ""
    RERANKER_CANDIDATE_COUNT = 20


# Modül seviyesinde fallback kullan — circular import'u önle
CONFIG = _FallbackCONFIG

# ── Lazy import mekanizması ──
_main_module_ref = None  # Cache: bir kez başarılı olursa tekrar deneme
_main_module_tried = False


def _lazy_get_main_module():
    """Ana modülü (pdf_chat_app_v44) tembel yükleme.

    Modül seviyesinde import YAPILAMAZ çünkü circular import oluşur.
    Bu fonksiyon sadece her iki modül de tamamen yüklendikten SONRA
    çağrıldığında başarılı olur. İlk başarısızlıkta sessizce None döner.

    Returns:
        Modül objesi veya None
    """
    global _main_module_ref, _main_module_tried
    if _main_module_tried:
        return _main_module_ref
    _main_module_tried = True
    try:
        import importlib
        _main_module_ref = importlib.import_module("pdf_chat_app_v44")
        return _main_module_ref
    except (ImportError, AttributeError):
        return None


def get_real_config():
    """Ana uygulamadan gerçek CONFIG objesini al (lazy).

    Her iki modül de yüklendikten sonra çağrılırsa gerçek CONFIG döner,
    yoksa fallback CONFIG döner.
    """
    global CONFIG
    mod = _lazy_get_main_module()
    if mod and hasattr(mod, "CONFIG"):
        CONFIG = mod.CONFIG
    return CONFIG


# ============================================================================
# DOCUMENT PROCESSING FRAMEWORK
# ============================================================================

@dataclass
class DocumentData:
    """Standardized document data structure."""
    title: str
    content: str
    metadata: dict[str, Any]
    page_count: int
    word_count: int
    format: str
    language: str
    encoding: str
    created_date: datetime | None
    modified_date: datetime | None
    file_path: str
    file_size: int


class DocumentProcessor(ABC):
    """Abstract base class for document processors (full version from document_processor.py)."""

    @property
    @abstractmethod
    def supported_extensions(self) -> list[str]:
        """Return list of supported file extensions."""
        pass

    @abstractmethod
    def extract_content(self, file_path: str) -> DocumentData:
        """Extract content from document file."""
        pass

    def validate_file(self, file_path: str) -> bool:
        """Validate if file can be processed."""
        if not Path(file_path).exists():
            return False
        ext = Path(file_path).suffix.lower()
        return ext in self.supported_extensions

    def get_file_info(self, file_path: str) -> dict[str, Any]:
        """Get basic file information."""
        stat = os.stat(file_path)
        return {
            'file_size': stat.st_size,
            'created_date': datetime.fromtimestamp(stat.st_ctime),
            'modified_date': datetime.fromtimestamp(stat.st_mtime),
            'file_path': file_path
        }


# ============================================================================
# BASIC PROCESSORS (from document_processor.py)
# ============================================================================

class TXTProcessor(DocumentProcessor):
    """Plain text processor with encoding detection."""

    def __init__(self):
        super().__init__()
        self._supported_extensions = ['.txt']

    @property
    def supported_extensions(self):
        return self._supported_extensions

    def validate_file(self, file_path: str) -> bool:
        """Accept readable files by extension; decoding is handled by extract_content."""
        path = Path(file_path)
        return path.is_file() and path.suffix.lower() in self.supported_extensions and os.access(path, os.R_OK)

    def extract_content(self, file_path: str) -> DocumentData:
        """Extract content from text file with multi-encoding support."""
        if not self.validate_file(file_path):
            raise ValueError(f"Invalid text file: {file_path}")

        encodings = ['utf-8-sig', 'utf-16', 'cp1254', 'latin-1']
        content = None
        encoding = 'utf-8'

        for enc in encodings:
            try:
                with open(file_path, 'r', encoding=enc) as f:
                    content = f.read()
                encoding = enc
                break
            except UnicodeError:
                continue

        if content is None:
            raise ValueError(f"Could not decode text file: {file_path}")

        file_info = self.get_file_info(file_path)
        word_count = len(content.split())
        estimated_pages = max(1, word_count // 500)

        return DocumentData(
            title=Path(file_path).stem,
            content=content.strip(),
            metadata={'encoding': encoding},
            page_count=estimated_pages,
            word_count=word_count,
            format='TXT',
            language='auto',
            encoding=encoding,
            created_date=file_info['created_date'],
            modified_date=file_info['modified_date'],
            file_path=file_path,
            file_size=file_info['file_size']
        )


class HTMLProcessor(DocumentProcessor):
    """HTML document processor."""

    @property
    def supported_extensions(self) -> list[str]:
        return ['.html', '.htm']

    def extract_content(self, file_path: str) -> DocumentData:
        """Extract content from HTML file."""
        if not self.validate_file(file_path):
            raise ValueError(f"Invalid HTML file: {file_path}")

        try:
            from bs4 import BeautifulSoup
        except ImportError:
            raise ImportError("BeautifulSoup4 required for HTML processing. Install with: pip install beautifulsoup4") from None  # aday-68 (dr9-7)

        encodings = ['utf-8-sig', 'utf-16', 'cp1254', 'latin-1']
        raw_content = None
        encoding = 'utf-8'

        for enc in encodings:
            try:
                with open(file_path, 'r', encoding=enc) as f:
                    raw_content = f.read()
                encoding = enc
                break
            except UnicodeError:
                continue

        if raw_content is None:
            raise ValueError(f"Could not decode HTML file: {file_path}")

        soup = BeautifulSoup(raw_content, 'html.parser')

        for script in soup(["script", "style"]):
            script.decompose()

        content = soup.get_text()
        lines = (line.strip() for line in content.splitlines())
        chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
        content = ' '.join(chunk for chunk in chunks if chunk)

        file_info = self.get_file_info(file_path)
        title = soup.title.string if soup.title else Path(file_path).stem

        word_count = len(content.split())
        estimated_pages = max(1, word_count // 500)

        return DocumentData(
            title=title.strip(),
            content=content.strip(),
            metadata={'encoding': encoding, 'html_title': title},
            page_count=estimated_pages,
            word_count=word_count,
            format='HTML',
            language='auto',
            encoding=encoding,
            created_date=file_info['created_date'],
            modified_date=file_info['modified_date'],
            file_path=file_path,
            file_size=file_info['file_size']
        )


class MarkdownProcessor(DocumentProcessor):
    """Markdown document processor."""

    @property
    def supported_extensions(self) -> list[str]:
        return ['.md', '.markdown']

    def extract_content(self, file_path: str) -> DocumentData:
        """Extract content from Markdown file."""
        if not self.validate_file(file_path):
            raise ValueError(f"Invalid Markdown file: {file_path}")

        try:
            import markdown
        except ImportError:
            raise ImportError("Markdown required for Markdown processing. Install with: pip install markdown") from None  # aday-68 (dr9-7)

        encodings = ['utf-8-sig', 'utf-16', 'cp1254', 'latin-1']
        raw_content = None
        encoding = 'utf-8'

        for enc in encodings:
            try:
                with open(file_path, 'r', encoding=enc) as f:
                    raw_content = f.read()
                encoding = enc
                break
            except UnicodeError:
                continue

        if raw_content is None:
            raise ValueError(f"Could not decode Markdown file: {file_path}")

        html = markdown.markdown(raw_content)

        try:
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(html, 'html.parser')
            content = soup.get_text()
        except ImportError:
            content = re.sub(r'<[^>]+>', '', html)

        file_info = self.get_file_info(file_path)
        lines = content.strip().split('\n')
        title = Path(file_path).stem
        if lines and lines[0].strip():
            potential_title = lines[0].strip()
            potential_title = re.sub(r'^#+\s*', '', potential_title)
            potential_title = re.sub(r'\*\*(.*?)\*\*', r'\1', potential_title)
            potential_title = re.sub(r'\*(.*?)\*', r'\1', potential_title)
            if potential_title and len(potential_title) < 100:
                title = potential_title

        word_count = len(content.split())
        estimated_pages = max(1, word_count // 500)

        return DocumentData(
            title=title,
            content=content.strip(),
            metadata={'encoding': encoding},
            page_count=estimated_pages,
            word_count=word_count,
            format='Markdown',
            language='auto',
            encoding=encoding,
            created_date=file_info['created_date'],
            modified_date=file_info['modified_date'],
            file_path=file_path,
            file_size=file_info['file_size']
        )


# ============================================================================
# ADVANCED PROCESSORS (from advanced_processors.py)
# ============================================================================

class PDFProcessor(DocumentProcessor):
    """PDF document processor using PyMuPDF (full version from advanced_processors.py)."""

    def __init__(self):
        super().__init__()
        self.format = 'PDF'

    @property
    def supported_extensions(self) -> list[str]:
        return ['.pdf']

    def extract_content(self, file_path: str) -> DocumentData:
        """Extract content from PDF file."""
        if not self.validate_file(file_path):
            raise ValueError(f"Invalid PDF file: {file_path}")

        try:
            import fitz  # PyMuPDF
        except ImportError:
            raise ImportError("PyMuPDF required for PDF processing. Install with: pip install PyMuPDF") from None  # aday-68 (dr9-7)

        try:
            doc = fitz.open(file_path)
            content_parts = []
            metadata = {}

            # aday-53 (G7): istisna-yolunda da kapanma garantisi (finally)
            try:
                try:
                    metadata_dict = doc.metadata
                    if metadata_dict.get('title'):
                        metadata['title'] = metadata_dict['title']
                    if metadata_dict.get('author'):
                        metadata['author'] = metadata_dict['author']
                    if metadata_dict.get('subject'):
                        metadata['subject'] = metadata_dict['subject']
                except Exception as e:
                    log.warning("Could not extract PDF metadata: %s", e, exc_info=True)  # aday-66: traceback-koru

                page_count = 0
                for page_num in range(len(doc)):
                    try:
                        page = doc[page_num]
                        text = page.get_text()
                        if text.strip():
                            content_parts.append(text.strip())
                        page_count += 1
                    except (OSError, RuntimeError, ValueError) as e:
                        log.warning("Could not extract text from page %s: %s", page_num, e)

                content = '\n'.join(content_parts)
            finally:
                try:
                    doc.close()
                except Exception:
                    log.debug("PDFProcessor doc.close() istisnası yoksayıldı", exc_info=True)

            file_info = self.get_file_info(file_path)

            return DocumentData(
                title=metadata.get('title', Path(file_path).stem),
                content=content.strip(),
                metadata=metadata,
                page_count=page_count,
                word_count=len(content.split()),
                format='PDF',
                language='auto',
                encoding='utf-8',
                created_date=file_info['created_date'],
                modified_date=file_info['modified_date'],
                file_path=file_path,
                file_size=file_info['file_size']
            )
        except Exception as e:
            log.error("Error processing PDF file %s: %s", file_path, e, exc_info=True)  # aday-66: traceback-koru
            raise ValueError(f"Failed to process PDF file: {e}") from e  # aday-68 (dr9-7)


class DOCXProcessor(DocumentProcessor):
    """DOCX document processor using python-docx."""

    def __init__(self):
        super().__init__()
        self._supported_extensions = ['.docx']
        self.format = 'DOCX'

    @property
    def supported_extensions(self) -> list[str]:
        return self._supported_extensions

    def extract_content(self, file_path: str) -> DocumentData:
        """Extract content from DOCX file."""
        if not self.validate_file(file_path):
            raise ValueError(f"Invalid DOCX file: {file_path}")

        try:
            import docx
        except ImportError:
            raise ImportError("python-docx required for DOCX processing. Install with: pip install python-docx") from None  # aday-68 (dr9-7)

        try:
            doc = docx.Document(file_path)

            content_parts = []
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    content_parts.append(paragraph.text)

            content = '\n'.join(content_parts)

            metadata = {}
            if doc.core_properties.title:
                metadata['title'] = doc.core_properties.title
            if doc.core_properties.author:
                metadata['author'] = doc.core_properties.author
            if doc.core_properties.created:
                metadata['created'] = doc.core_properties.created
            if doc.core_properties.modified:
                metadata['modified'] = doc.core_properties.modified
        except (OSError, RuntimeError, ValueError) as e:
            if "not a Word file" in str(e) or "content type" in str(e):
                raise ValueError(
                    f"This appears to be a legacy .doc file, not a .docx file. "
                    f"The LegacyDOCProcessor should handle this file. Original error: {e}"
                ) from e  # aday-68 (dr9-7)
            else:
                raise ValueError(f"Failed to process DOCX file: {e}") from e  # aday-68 (dr9-7)

        file_info = self.get_file_info(file_path)

        return DocumentData(
            title=metadata.get('title', Path(file_path).stem),
            content=content.strip(),
            metadata=metadata,
            page_count=len(doc.paragraphs),
            word_count=len(content.split()),
            format='DOCX',
            language='auto',
            encoding='utf-8',
            created_date=metadata.get('created', file_info['created_date']),
            modified_date=metadata.get('modified', file_info['modified_date']),
            file_path=file_path,
            file_size=file_info['file_size']
        )


class EPUBProcessor(DocumentProcessor):
    """EPUB e-book processor."""

    def __init__(self):
        super().__init__()
        self.format = 'EPUB'

    @property
    def supported_extensions(self) -> list[str]:
        return ['.epub']

    def extract_content(self, file_path: str) -> DocumentData:
        """Extract content from EPUB file."""
        if not self.validate_file(file_path):
            raise ValueError(f"Invalid EPUB file: {file_path}")

        try:
            import ebooklib
            from ebooklib import epub
        except ImportError:
            raise ImportError("ebooklib required for EPUB processing. Install with: pip install ebooklib") from None  # aday-68 (dr9-7)

        try:
            book = epub.read_epub(file_path)

            metadata = {}
            try:
                title_metadata = book.get_metadata('DC', 'title')
                if title_metadata:
                    metadata['title'] = title_metadata[0][0]
                creator_metadata = book.get_metadata('DC', 'creator')
                if creator_metadata:
                    metadata['author'] = creator_metadata[0][0]
                language_metadata = book.get_metadata('DC', 'language')
                if language_metadata:
                    metadata['language'] = language_metadata[0][0]
                date_metadata = book.get_metadata('DC', 'date')
                if date_metadata:
                    metadata['date'] = date_metadata[0][0]
            except (KeyError, AttributeError, ValueError) as e:
                log.warning("Could not extract EPUB metadata: %s", e)

            content_parts = []
            for item in book.get_items():
                if item.get_type() == ebooklib.ITEM_DOCUMENT:
                    try:
                        from bs4 import BeautifulSoup
                        soup = BeautifulSoup(item.get_content(), 'html.parser')
                        for script in soup(["script", "style"]):
                            script.decompose()
                        text = soup.get_text()
                        if text.strip():
                            content_parts.append(text.strip())
                    except ImportError:
                        html_content = item.get_content().decode('utf-8')
                        text = re.sub(r'<[^>]+>', '', html_content)
                        if text.strip():
                            content_parts.append(text.strip())

            content = '\n'.join(content_parts)
            file_info = self.get_file_info(file_path)

            return DocumentData(
                title=metadata.get('title', Path(file_path).stem),
                content=content.strip(),
                metadata=metadata,
                page_count=len(content_parts),
                word_count=len(content.split()),
                format='EPUB',
                language=metadata.get('language', 'auto'),
                encoding='utf-8',
                created_date=file_info['created_date'],
                modified_date=file_info['modified_date'],
                file_path=file_path,
                file_size=file_info['file_size']
            )
        except Exception as e:
            log.error("Error processing EPUB file %s: %s", file_path, e, exc_info=True)  # aday-66: traceback-koru
            raise ValueError(f"Failed to process EPUB file: {e}") from e  # aday-68 (dr9-7)


class ODTProcessor(DocumentProcessor):
    """ODT document processor using odfpy."""

    def __init__(self):
        super().__init__()
        self.format = 'ODT'

    @property
    def supported_extensions(self) -> list[str]:
        return ['.odt']

    def extract_content(self, file_path: str) -> DocumentData:
        """Extract content from ODT file."""
        if not self.validate_file(file_path):
            raise ValueError(f"Invalid ODT file: {file_path}")

        try:
            import odf
            from odf import text, teletype
            from odf.opendocument import load
        except ImportError:
            raise ImportError("odfpy required for ODT processing. Install with: pip install odfpy") from None  # aday-68 (dr9-7)

        try:
            doc = load(file_path)

            content_parts = []
            for paragraph in doc.getElementsByType(text.P):
                text_content = teletype.extractText(paragraph)
                if text_content.strip():
                    content_parts.append(text_content)

            for heading in doc.getElementsByType(text.H):
                text_content = teletype.extractText(heading)
                if text_content.strip():
                    content_parts.append(text_content)

            content = '\n'.join(content_parts)

            metadata = {}
            try:
                if hasattr(doc, 'meta') and doc.meta:
                    title_elements = doc.meta.getElementsByType(text.Title)
                    if title_elements:
                        metadata['title'] = teletype.extractText(title_elements[0])
                    creator_elements = doc.meta.getElementsByType(text.Creator)
                    if creator_elements:
                        metadata['author'] = teletype.extractText(creator_elements[0])
                    date_elements = doc.meta.getElementsByType(text.Date)
                    if date_elements:
                        metadata['date'] = teletype.extractText(date_elements[0])
                    language_elements = doc.meta.getElementsByType(text.Language)
                    if language_elements:
                        metadata['language'] = teletype.extractText(language_elements[0])
            except Exception as e:
                log.warning("Could not extract ODT metadata: %s", e, exc_info=True)  # aday-66: traceback-koru

            file_info = self.get_file_info(file_path)

            return DocumentData(
                title=metadata.get('title', Path(file_path).stem),
                content=content.strip(),
                metadata=metadata,
                page_count=len(content_parts),
                word_count=len(content.split()),
                format='ODT',
                language=metadata.get('language', 'auto'),
                encoding='utf-8',
                created_date=file_info['created_date'],
                modified_date=file_info['modified_date'],
                file_path=file_path,
                file_size=file_info['file_size']
            )
        except Exception as e:
            log.error("Error processing ODT file %s: %s", file_path, e, exc_info=True)  # aday-66: traceback-koru
            raise ValueError(f"Failed to process ODT file: {e}") from e  # aday-68 (dr9-7)


class RTFProcessor(DocumentProcessor):
    """RTF document processor using striprtf."""

    def __init__(self):
        super().__init__()
        self.format = 'RTF'

    @property
    def supported_extensions(self) -> list[str]:
        return ['.rtf']

    def extract_content(self, file_path: str) -> DocumentData:
        """Extract content from RTF file."""
        if not self.validate_file(file_path):
            raise ValueError(f"Invalid RTF file: {file_path}")

        try:
            from striprtf.striprtf import rtf_to_text
        except ImportError:
            raise ImportError("striprtf required for RTF processing. Install with: pip install striprtf") from None  # aday-68 (dr9-7)

        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                rtf_content = f.read()

            content = rtf_to_text(rtf_content)
            file_info = self.get_file_info(file_path)
            word_count = len(content.split())
            estimated_pages = max(1, word_count // 500)

            return DocumentData(
                title=Path(file_path).stem,
                content=content.strip(),
                metadata={},
                page_count=estimated_pages,
                word_count=word_count,
                format='RTF',
                language='auto',
                encoding='utf-8',
                created_date=file_info['created_date'],
                modified_date=file_info['modified_date'],
                file_path=file_path,
                file_size=file_info['file_size']
            )
        except Exception as e:
            log.error("Error processing RTF file %s: %s", file_path, e, exc_info=True)  # aday-66: traceback-koru
            raise ValueError(f"Failed to process RTF file: {e}") from e  # aday-68 (dr9-7)


class EPUBToPDFConverter:
    """EPUB to PDF converter using ebooklib and weasyprint."""

    def __init__(self):
        self.conversion_callbacks = []

    def register_callback(self, callback):
        """Register callback to be called when conversion completes."""
        self.conversion_callbacks.append(callback)

    def convert_epub_to_pdf(self, epub_path: str, output_dir: str = None) -> str:
        """Convert EPUB to PDF using ebooklib and weasyprint."""
        try:
            import ebooklib
            from ebooklib import epub
        except ImportError:
            raise ImportError("ebooklib required for EPUB conversion. Install with: pip install ebooklib") from None  # aday-68 (dr9-7)

        try:
            from weasyprint import HTML, CSS
        except ImportError:
            raise ImportError("weasyprint required for PDF generation. Install with: pip install weasyprint") from None  # aday-68 (dr9-7)

        try:
            from bs4 import BeautifulSoup
        except ImportError:
            BeautifulSoup = None

        if output_dir is None:
            output_dir = str(Path(epub_path).parent)

        pdf_path = str(Path(output_dir) / (Path(epub_path).stem + '.pdf'))

        log.info("Converting EPUB to PDF: %s -> %s", epub_path, pdf_path)

        try:
            book = epub.read_epub(epub_path)

            metadata = {}
            try:
                title_metadata = book.get_metadata('DC', 'title')
                if title_metadata:
                    metadata['title'] = title_metadata[0][0]
            except (KeyError, AttributeError, ValueError) as e:
                log.warning("Could not extract EPUB metadata: %s", e)

            html_parts = []
            for item in book.get_items():
                if item.get_type() == ebooklib.ITEM_DOCUMENT:
                    try:
                        html_content = item.get_content()
                        if isinstance(html_content, bytes):
                            html_content = html_content.decode('utf-8')

                        if BeautifulSoup:
                            soup = BeautifulSoup(html_content, 'html.parser')
                            for script in soup(["script", "style"]):
                                script.decompose()
                            clean_html = str(soup)
                        else:
                            clean_html = html_content

                        if clean_html.strip():
                            html_parts.append(clean_html)
                    except (ValueError, AttributeError, TypeError) as e:
                        log.warning("Error extracting content from EPUB item: %s", e)
                        continue

            if not html_parts:
                raise ValueError("No content found in EPUB file")

            combined_html = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="UTF-8">
                <title>{metadata.get('title', 'EPUB Document')}</title>
                <style>
                    /* A6 fix: font-family 'serif' jenerik yerine explicit font listesi.
                       Eski kodda font-family: serif kullanılmıştı, bu bazı sistemlerde
                       (Docker minimal image) monospace'e (DejaVu Sans Mono) düşüyordu.
                       Monospace font her karakteri sabit genişlikte render ettiği için
                       her satır ~74 karaktere kesiliyor ve paragraflar kayboluyordu.
                       Explicit font listesi: Liberation Serif → DejaVu Serif → Noto Serif. */
                    body {{
                        font-family: 'Liberation Serif', 'DejaVu Serif', 'Noto Serif', serif;
                        line-height: 1.6;
                        margin: 2cm;
                        font-size: 11pt;
                        text-align: justify;
                    }}
                    h1, h2, h3 {{ color: #333; }}
                    h1 {{ font-size: 18pt; margin-top: 1em; }}
                    h2 {{ font-size: 14pt; margin-top: 0.8em; }}
                    p {{ margin-bottom: 1em; orphans: 2; widows: 2; }}
                    @page {{ margin: 2cm; }}
                </style>
            </head>
            <body>
                <h1>{metadata.get('title', 'EPUB Document')}</h1>
                {''.join(html_parts)}
            </body>
            </html>
            """

            # A7 fix: weasyprint'e base_url ver — EPUB içindeki <img src="links/images/...">
            # gibi relative yolları çözebilsin. Aksi halde "Relative URI reference
            # without a base URI" ERROR'ları veriyor ve resimler PDF'e gömülmüyor.
            # EPUB dosyasının bulunduğu dizini base_url olarak kullan.
            epub_dir = str(Path(epub_path).parent.resolve())
            HTML(string=combined_html, base_url=epub_dir).write_pdf(pdf_path)

            log.info("EPUB converted to PDF successfully: %s", pdf_path)

            for callback in self.conversion_callbacks:
                try:
                    callback(epub_path, pdf_path)
                except (OSError, RuntimeError, ValueError) as e:
                    log.error("Error in conversion callback: %s", e, exc_info=True)  # aday-66: traceback-koru

            return pdf_path

        except (OSError, RuntimeError, ValueError) as e:
            log.error("Error converting EPUB to PDF: %s", e, exc_info=True)  # aday-66: traceback-koru
            raise ValueError(f"Failed to convert EPUB to PDF: {e}") from e  # aday-68 (dr9-7)


# Global converter instance
epub_to_pdf_converter = EPUBToPDFConverter()


def register_advanced_processors(processor_manager):
    """Register advanced processors with the multi-format processor."""
    if processor_manager is None:
        log.warning("Cannot register advanced processors: processor_manager is None")
        return False

    processors = [
        PDFProcessor(),
        DOCXProcessor(),
        EPUBProcessor(),
        ODTProcessor(),
        RTFProcessor()
    ]

    for processor in processors:
        for ext in processor.supported_extensions:
            processor_manager.processors[ext] = processor

    log.info("Registered %s advanced processors: %s", len(processors), [p.format for p in processors])
    return True


# ============================================================================
# MULTI-FORMAT DOCUMENT PROCESSOR MANAGER
# ============================================================================

class MultiFormatDocumentProcessor:
    """Multi-format document processor manager (full version from document_processor.py)."""

    def __init__(self):
        self.processors: dict[str, DocumentProcessor] = {}
        self._register_processors()

    def _register_processors(self):
        """Register all available processors."""
        processors = [
            TXTProcessor(),
            HTMLProcessor(),
            MarkdownProcessor()
        ]

        for processor in processors:
            for ext in processor.supported_extensions:
                self.processors[ext] = processor

        log.info("Registered %s format processors: %s", len(self.processors), list(self.processors.keys()))

    def register_processor(self, processor: DocumentProcessor):
        """Register a new processor."""
        for ext in processor.supported_extensions:
            self.processors[ext] = processor
        log.info("Registered %s processor for extensions: %s", type(processor).__name__, processor.supported_extensions)

    def get_supported_formats(self) -> list[str]:
        """Get list of supported file extensions."""
        return list(self.processors.keys())

    def process_document(self, file_path: str) -> DocumentData:
        """Process document with appropriate processor."""
        file_path = str(Path(file_path))

        if not Path(file_path).exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        ext = Path(file_path).suffix.lower()

        if ext not in self.processors:
            raise ValueError(f"Unsupported format: {ext}. Supported formats: {self.get_supported_formats()}")

        processor = self.processors[ext]
        return processor.extract_content(file_path)

    def is_format_supported(self, file_path: str) -> bool:
        """Check if file format is supported."""
        file_path = str(Path(file_path))

        if not Path(file_path).exists():
            return False

        ext = Path(file_path).suffix.lower()
        return ext in self.processors


# Global instance (eager initialization to avoid None issues)
multi_format_processor = MultiFormatDocumentProcessor()

# Register advanced processors
try:
    register_advanced_processors(multi_format_processor)
except (ValueError, AttributeError, TypeError) as e:
    log.warning("Failed to register advanced processors: %s", e)




# ============================================================================
# MULTI-FORMAT INTEGRATION (from multi_format_integration.py)
# ============================================================================

class UniversalDocumentProcessor:
    """Universal document processor that integrates with existing PDF system."""

    def __init__(self):
        """Initialize universal document processor."""
        self.supported_formats = ['.txt', '.html', '.htm', '.md', '.markdown']
        self.advanced_formats = ['.docx', '.epub', '.odt', '.rtf']
        self.supported_formats.extend(self.advanced_formats)

        # Get supported formats from the multi-format processor
        try:
            self.supported_formats = multi_format_processor.get_supported_formats()
            log.info("Universal processor initialized with %s formats: %s", len(self.supported_formats), self.supported_formats)
        except (ValueError, AttributeError, TypeError) as e:
            log.warning("Failed to get supported formats: %s", e)
            self.supported_formats = ['.txt', '.html', '.htm', '.md', '.markdown']

    def process_document_universal(self, file_path: str) -> tuple[str, int]:
        """
        Universal document processor that returns (content, page_count)
        Compatible with existing read_pdf() function signature.
        """
        try:
            doc_data = multi_format_processor.process_document(file_path)
            return doc_data.content, doc_data.page_count
        except (OSError, RuntimeError, ValueError) as e:
            log.error("Error processing document %s: %s", file_path, e, exc_info=True)  # aday-66: traceback-koru
            raise

    def get_document_info(self, file_path: str) -> dict[str, Any]:
        """Get comprehensive document information."""
        try:
            doc_data = multi_format_processor.process_document(file_path)
            return {
                'title': doc_data.title,
                'format': doc_data.format,
                'page_count': doc_data.page_count,
                'word_count': doc_data.word_count,
                'language': doc_data.language,
                'encoding': doc_data.encoding,
                'created_date': doc_data.created_date,
                'modified_date': doc_data.modified_date,
                'file_size': doc_data.file_size,
                'metadata': doc_data.metadata
            }
        except Exception as e:
            log.error("Error getting document info for %s: %s", file_path, e, exc_info=True)  # aday-66: traceback-koru
            return {}

    def is_supported_format(self, file_path: str) -> bool:
        """Check if file format is supported."""
        return multi_format_processor.is_format_supported(file_path)

    def is_format_supported(self, file_path: str) -> bool:
        """Check if file format is supported (alias for compatibility)."""
        return self.is_supported_format(file_path)

    def get_supported_extensions(self) -> list[str]:
        """Get list of all supported file extensions."""
        return self.supported_formats


# Global universal processor instance
universal_processor = UniversalDocumentProcessor()


def read_document_universal(path: str) -> tuple[str, int]:
    """
    Universal document reader that replaces read_pdf().
    Maintains backward compatibility while adding multi-format support.
    """
    return universal_processor.process_document_universal(path)


def read_document_cached_universal(path: str) -> tuple[str, int]:
    """Universal document reader with caching."""
    path = str(Path(path))

    # Try cache first
    cache_key = _get_cache_key(path)
    with _path_cache_lock:
        if DISKCACHE_AVAILABLE:
            cached_data = _pdf_cache.get(cache_key)
            if cached_data and isinstance(cached_data, dict):
                return cached_data["text"], cached_data["pages"]
        else:
            cached_data = _pdf_cache.get(cache_key)
            if cached_data:
                return cached_data

    # Process document
    content, page_count = read_document_universal(path)

    # Cache the result
    if DISKCACHE_AVAILABLE:
        try:
            stat = os.stat(path)
            _pdf_cache.set(cache_key, {"text": content, "pages": page_count, "mtime": stat.st_mtime, "size": stat.st_size}, expire=86400 * 7)
        except (OSError, KeyError, pickle.PicklingError):
            _pdf_cache[cache_key] = (content, page_count)
    else:
        _pdf_cache[cache_key] = (content, page_count)

    return content, page_count


def get_file_filter_patterns() -> list[str]:
    """Get file filter patterns for file dialog."""
    extensions = universal_processor.get_supported_extensions()

    format_groups = {
        'Documents': ['.docx', '.odt', '.rtf'],
        'E-books': ['.epub'],
        'Web Content': ['.html', '.htm'],
        'Text Files': ['.txt', '.md'],
        'PDF Files': ['.pdf']
    }

    patterns = []
    patterns.append(('PDF Files', '*.pdf'))

    for group_name, exts in format_groups.items():
        if any(ext in extensions for ext in exts):
            pattern_files = [f'*{ext}' for ext in exts if ext in extensions]
            if pattern_files:
                patterns.append((group_name, ' '.join(pattern_files)))

    all_files = [f'*{ext}' for ext in extensions]
    patterns.append(('All Supported Files', ' '.join(all_files)))
    patterns.append(('All Files', '*.*'))

    return patterns




# ============================================================================
# MULTI-FORMAT UI INTEGRATION (gömülü - artık ayrı dosyaya gerek yok)
# Bu bölüm, eskiden multi_format_ui_integration.py olarak ayrı dosyaydı.
# Merge sonrası burada doğrudan sağlanıyor.
# ============================================================================

def get_file_dialog_types() -> list:
    """Tkinter filedialog için dosya tipleri döndürür (multi-format destekli)."""
    try:
        patterns = get_file_filter_patterns()
        if patterns:
            return patterns
    except (KeyError, AttributeError, ValueError) as e:
        log.warning("Pattern matching başarısız: %s", e)

    # Fallback
    return [
        ("PDF Files", "*.pdf"),
        ("Documents", "*.docx *.odt *.rtf"),
        ("E-books", "*.epub"),
        ("Web Content", "*.html *.htm"),
        ("Text Files", "*.txt *.md *.markdown"),
        ("All Supported Files", "*.*"),
        ("All Files", "*.*"),
    ]


def validate_document(file_path: str) -> tuple:
    """Belgeyi doğrular. (is_valid: bool, message: str)"""
    if not file_path or not Path(file_path).exists():
        return False, "Dosya bulunamadı"

    try:
        if universal_processor and hasattr(universal_processor, 'is_supported_format'):
            if universal_processor.is_supported_format(file_path):
                return True, "Desteklenen format"
            else:
                return False, f"Desteklenmeyen format: {Path(file_path).suffix}"
    except (ValueError, AttributeError, TypeError) as e:
        log.warning("is_supported_format kontrolü başarısız: %s", e)

    # Basit uzantı kontrolü
    ext = Path(file_path).suffix.lower()
    supported = {'.pdf', '.txt', '.md', '.html', '.htm', '.docx', '.epub', '.odt', '.rtf'}
    if ext in supported:
        return True, "Dosya kabul edildi"
    return False, f"Desteklenmeyen format: {ext}"


def process_document_for_ui(file_path: str) -> tuple:
    """UI için belgeyi işler → (text: str, page_count: int).
    read_pdf_cached ile uyumlu.
    """
    try:
        if 'read_document_cached_universal' in dir():
            return read_document_cached_universal(file_path)
        return read_document_universal(file_path)
    except (OSError, RuntimeError, ValueError) as e:
        log.error("process_document_for_ui hatası: %s", e, exc_info=True)  # aday-66: traceback-koru
        return "", 0


def get_document_info(file_path: str) -> dict:
    """Belge hakkında detaylı bilgi döndürür."""
    try:
        if universal_processor and hasattr(universal_processor, 'get_document_info'):
            info = universal_processor.get_document_info(file_path)
            if info:
                return info
    except Exception as e:
        log.warning("Dosya bilgisi alınamadı: %s", e, exc_info=True)  # aday-66: traceback-koru

    # Minimal bilgi
    return {
        'title': Path(file_path).name,
        'format': Path(file_path).suffix,
        'page_count': 0,
        'word_count': 0,
        'supported': False,
    }


def get_format_display_name(file_path: str) -> str:
    """Kullanıcıya gösterilecek format adı (PDF, DOCX, EPUB vb.)."""
    ext = Path(file_path).suffix.lower().lstrip('.')

    names = {
        'pdf': 'PDF',
        'docx': 'Word (DOCX)',
        'doc': 'Word',
        'odt': 'OpenDocument',
        'rtf': 'Rich Text',
        'epub': 'EPUB',
        'html': 'HTML',
        'htm': 'HTML',
        'md': 'Markdown',
        'markdown': 'Markdown',
        'txt': 'Düz Metin',
    }
    return names.get(ext, ext.upper() or 'Belge')


# ============================================================================
# (Son) MULTI-FORMAT UI INTEGRATION bitti
# ============================================================================



# ============================================================================
# PDF PAGE PROCESSOR (from pdf_page_processor.py)
# ============================================================================

class PDFPageProcessor:
    """PyMuPDF ile dogrudan sayfa cekme motoru"""

    def __init__(self, app=None):
        self.app = app
        self._available = PYMUPDF_AVAILABLE

    @property
    def available(self) -> bool:
        """PyMuPDF kullanilabilir mi?"""
        return self._available

    def extract_page_numbers(self, prompt: str) -> list[int]:
        """Prompt'tan sayfa numaralarini cikar."""
        if not prompt:
            return []
        lower = prompt.lower()
        numbers = []

        # Tekil sayfa
        singles = re.findall(r'(?:sayfa|page|sf\.?|p\.?)[\s:]*(\d+)', lower)
        numbers.extend(int(x) for x in singles)

        # Aralik — aday-37: karakter sinifindaki 'tove' HARFLERI '3 ve 5'i
        # 3–5 ARALIGINA ceviriyordu; 've' baglacı aralık değildir. Yalnız
        # cizgi/tire ve bosluklu 'ile|to' aralık sayılır; 've' iki AYRI sayfa.
        ranges = re.findall(r'(\d+)\s*(?:-|\u2013|\u2014|\s+(?:ile|to)\s+)\s*(\d+)', lower)
        for s, e in ranges:
            start, end = int(s), int(e)
            numbers.extend(range(min(start, end), max(start, end) + 1))

        # '3 ve 5' → 3 ve 5 AYRI sayfalar (aralık değil; aday-37)
        for s, e in re.findall(r'(\d+)\s+ve\s+(\d+)', lower):
            numbers.extend((int(s), int(e)))

        return sorted(set(n for n in numbers if n >= 1))

    def get_page_text(self, pdf_path: str, page_num: int) -> str | None:
        """Tek sayfa metnini PyMuPDF ile cek."""
        if not self._available:
            log.warning("PyMuPDF kullanilamiyor")
            return None

        if not pdf_path or not Path(pdf_path).exists():
            log.warning("PDF bulunamadi: %s", pdf_path)
            return None

        try:
            doc = fitz.open(pdf_path)
            if 1 <= page_num <= len(doc):
                text = doc[page_num - 1].get_text("text").strip()
                doc.close()
                if text:
                    log.info("Sayfa %s PyMuPDF ile cekildi: %s karakter", page_num, len(text))
                    return text
                else:
                    log.warning("Sayfa %s bos veya taranmis", page_num)
                    return None
            else:
                log.warning("Sayfa %s PDF sinirlari disinda (1-%s)", page_num, len(doc))
                doc.close()
                return None
        except Exception as e:
            log.error("Sayfa %s okuma hatasi: %s", page_num, e, exc_info=True)  # aday-66: traceback-koru
            return None

    def get_pages_text(self, pdf_path: str, page_numbers: list[int]) -> str:
        """Birden fazla sayfa metnini cek."""
        if not page_numbers:
            return ""

        parts = []
        for num in page_numbers:
            text = self.get_page_text(pdf_path, num)
            if text:
                parts.append(f"--- Sayfa {num} ---\n{text}")
            else:
                parts.append(f"--- Sayfa {num} ---\n[Bos veya taranmis sayfa]")

        return "\f".join(parts)

    def process(self, user_prompt: str, pdf_path: str) -> tuple[bool, str, dict[str, Any]]:
        """
        Sayfa bazli islem yap.

        Returns:
            (success, enhanced_prompt, metadata)
        """
        pages = self.extract_page_numbers(user_prompt)
        if not pages:
            return False, "", {}

        if not pdf_path or not Path(pdf_path).exists():
            log.warning("PDF bulunamadi")
            return False, "", {"error": "no_pdf"}

        pages_text = self.get_pages_text(pdf_path, pages)

        enhanced_prompt = f"""
Kullanici Istegi: {user_prompt}

Ilgili Sayfa Icerikleri:
{pages_text}

Yukaridaki icerikleri kullanarak kullanicinin istegini en dogal ve kaliteli sekilde cevapla.
"""

        return True, enhanced_prompt, {
            "pages": pages,
            "pdf_path": pdf_path,
            "page_count": len(pages)
        }


# ============================================================================
# TURKISH NORMALIZER v3 (from semantic_search_patch.py)
# ============================================================================

class TurkishNormalizer:
    """
    BM25PageIndexFast._tokenize ile TAM AYNI pipeline.
    Iki modul artik ayni koku uretiyor -> hibrit skor karsilastirmasi tutarli.
    """

    _STOP_STEMS: frozenset[str] = frozenset({
        "bir", "bu", "ne", "ve", "ile", "de", "da", "mi",
        "ic", "ol", "var", "yok", "nas", "ned", "hang", "gib",
        "dah", "cok", "her", "tum", "su", "o",
    })

    def __init__(self, lemmatizer: TurkishLemmatizer):
        self._lemmatizer = lemmatizer

    def normalize(self, text: str) -> str:
        """Metni lemmatize edilmis token dizisine cevir.

        aday-182: BM25 paritesi onarildi — aday-175/176 katlamasi (OCR_KATLAMA)
        BM25PageIndexFast._tokenize'da kok CIKTISINA eklenmisti; bu normalizer
        katlamasiz kalmisti ('fındık' → ['fındık'] vs BM25 ['findik']).
        Katlama kok çıktısında, stop süzgeci gerçek kökle — BM25 ile aynı sıra.
        """
        tokens = []
        for word in re.findall(r"\b\w+\b", tr_lower(text)):
            if len(word) < MIN_BM25_TOKEN_LEN:
                continue
            stem = self._lemmatizer.get_stem(word)
            if stem in self._STOP_STEMS:
                continue
            tokens.append(stem.translate(OCR_KATLAMA))
        return " ".join(tokens)

    def tokenize(self, text: str) -> list[str]:
        return self.normalize(text).split()


# ============================================================================
# CHUNK DOCUMENT v3 (from semantic_search_patch.py)
# ============================================================================

def _split_page_into_chunks(
    page_text: str,
    page_num: int,
    max_words: int,
    overlap_words: int,
) -> list[dict[str, Any]]:
    """
    Tek bir sayfayi chunk'lara boler ve her chunk'a page_num ekler.
    Dahili yardimci -- disaridan chunk_document() kullanilir.
    """
    text = re.sub(r"\s+", " ", page_text).strip()
    words = text.split()
    if not words:
        return []

    chunks: list[dict[str, Any]] = []
    start = 0

    while start < len(words):
        end = min(start + max_words, len(words))
        if end < len(words):
            window = words[max(start, end - 20): end]
            for i in range(len(window) - 1, -1, -1):
                if re.search(r"[.!?\u2026]$", window[i]):
                    end = max(start, end - 20) + i + 1
                    break

        chunk_str = " ".join(words[start:end]).strip()
        if chunk_str:
            chunks.append({"text": chunk_str, "page_num": page_num})
        start = end - overlap_words if end - overlap_words > start else end

    return chunks


def chunk_document(
    pages: list[str],
    max_words: int = 120,
    overlap_words: int = 20,
) -> list[dict[str, Any]]:
    """
    Sayfa listesini (full_text.split('\\f')) chunk'lara boler.
    Her chunk {"text": str, "page_num": int} formatindadir.
    page_num, BM25PageIndexFast sayfa indeksleriyle birebir eslesir.
    """
    max_words = getattr(CONFIG, "SEMANTIC_CHUNK_WORDS", max_words)
    overlap_words = getattr(CONFIG, "SEMANTIC_CHUNK_OVERLAP", overlap_words)

    all_chunks: list[dict[str, Any]] = []
    for page_num, page_text in enumerate(pages):
        all_chunks.extend(
            _split_page_into_chunks(page_text, page_num, max_words, overlap_words)
        )
    return all_chunks


# ============================================================================
# VECTOR DISK CACHE v3 (from semantic_search_patch.py)
# ============================================================================

class _VectorDiskCache:
    """
    np.save/np.load ile hafif vektor cache'i.
    diskcache ile metadata (chunk metinleri, path->indeks haritasi) saklanir.
    diskcache yoksa JSON fallback kullanilir.
    """

    def __init__(self, cache_dir: str):
        self._dir = Path(cache_dir) / "semantic_vectors"
        self._dir.mkdir(parents=True, exist_ok=True)
        try:
            self._dir.chmod(0o700)  # aday-64 (A1)
        except OSError as e:
            log.warning("Vektor cache dizin izni ayarlanamadı: %s", e)
        # aday-64 (A1): metadata yalnız JSON (diskcache/pickle yolu kalktı);
        # eski diskcache-meta girdileri yetim kalır — yeniden build güvenli.
        self._meta_path = self._dir / "meta.json"
        self._meta = self._load_json_meta()

    def _load_json_meta(self) -> dict[str, Any]:
        """JSON fallback icin metadata'yi diskten oku."""
        if self._meta_path.exists():
            try:
                with open(self._meta_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except (OSError, json.JSONDecodeError, ValueError) as e:
                log.warning("JSON meta okuma hatasi: %s", e)
        return {}

    def _save_json_meta(self) -> None:
        """JSON fallback icin metadata'yi diske yaz."""
        try:
            with open(self._meta_path, 'w', encoding='utf-8') as f:
                json.dump(self._meta, f, ensure_ascii=False, indent=2)
        except (OSError, json.JSONDecodeError, ValueError) as e:
            log.warning("JSON meta yazma hatasi: %s", e)

    def _key(self, path: str) -> str:
        # Aday 9: yaln\u0131z yol anahtar\u0131 bayat vekt\u00f6r d\u00f6nd\u00fcrebiliyordu;
        # mtime_ns + boyut eklendi (i\u00e7erik de\u011fi\u015fimi \u00f6nbelle\u011fi bozar).
        try:
            st = os.stat(path)
            kimlik = f"{path}:{st.st_mtime_ns}:{st.st_size}"
        except OSError:
            kimlik = f"{path}:-:-"
        return hashlib.md5(kimlik.encode(), usedforsecurity=False).hexdigest()  # aday 22: kripto değil, önbellek kimliği

    def save(self, path: str, vectors: Any, chunks: list[dict[str, Any]]) -> None:
        if not NUMPY_AVAILABLE:
            return
        k = self._key(path)
        vec_path = self._dir / f"{k}.npy"
        try:
            np.save(str(vec_path), vectors)
            meta_data = {"chunks": chunks, "path": path}
            self._meta[k] = meta_data
            self._save_json_meta()
        except (OSError, json.JSONDecodeError, ValueError) as e:
            log.warning("Vektor cache yazma hatasi (%s): %s", path, e)

    def load(self, path: str) -> tuple[Any, list[dict[str, Any]]] | tuple[None, None]:
        k = self._key(path)
        vec_path = self._dir / f"{k}.npy"
        try:
            if not vec_path.exists():
                return None, None
            vectors = np.load(str(vec_path))
            meta = self._meta.get(k)
            if meta is None:
                return None, None
            return vectors, meta["chunks"]
        except (OSError, ValueError, TypeError) as e:
            log.warning("Vektor cache okuma hatasi (%s): %s", path, e)
            return None, None

    def delete(self, path: str) -> None:
        k = self._key(path)
        vec_path = self._dir / f"{k}.npy"
        try:
            if vec_path.exists():
                vec_path.unlink()
            self._meta.pop(k, None)
            self._save_json_meta()
        except (OSError, json.JSONDecodeError, ValueError) as e:
            log.warning("Vektor cache silme hatasi (%s): %s", path, e)


# ============================================================================
# RERANKER MANAGER (A9 — Cross-encoder reranking)
# ============================================================================

_RERANKER_MANAGER: Any = None
_RERANKER_AVAILABLE = False

try:
    import onnxruntime as _ort
    _ONNXRUNTIME_AVAILABLE = True
except ImportError:
    _ONNXRUNTIME_AVAILABLE = False

try:
    from tokenizers import Tokenizer as _HFTokenizer
    _TOKENIZERS_AVAILABLE = True
except ImportError:
    _TOKENIZERS_AVAILABLE = False


class RerankerManager:
    """ONNX tabanlı cross-encoder reranker (bge-reranker-v2-m3 INT8).

    A9: BM25+semantic hybrid_search'in RRF fusion çıktısındaki top-N adayı
    cross-encoder ile yeniden sıralar. Tamamen offline, saf Python.
    """

    def __init__(self, model_path: str, tokenizer_path: str | None = None):
        self._model_path = model_path
        self._tokenizer_path = tokenizer_path or str(Path(model_path).parent / "tokenizer.json")
        self._session: Any = None
        self._tokenizer: Any = None
        self._available = False
        self._max_length = 512
        self._batch_size = 8

    @property
    def available(self) -> bool:
        return self._available

    def load(self) -> bool:
        if not _ONNXRUNTIME_AVAILABLE or not _TOKENIZERS_AVAILABLE:
            return False
        if not Path(self._model_path).exists() or not Path(self._tokenizer_path).exists():
            log.warning("Reranker model/tokenizer bulunamadı")
            return False
        try:
            self._session = _ort.InferenceSession(str(self._model_path), providers=['CPUExecutionProvider'])
            self._tokenizer = _HFTokenizer.from_file(str(self._tokenizer_path))
            self._tokenizer.enable_padding(pad_id=1, pad_token="<pad>")
            self._input_names = [inp.name for inp in self._session.get_inputs()]
            self._available = True
            log.info("Reranker hazır (bge-reranker-v2-m3 INT8 ONNX)")
            return True
        except (OSError, ValueError, RuntimeError) as e:
            log.warning("Reranker yükleme hatası: %s", e)
            return False

    def rerank(self, query: str, passages: list[str], top_k: int = 5) -> list[int]:
        if not self._available or not passages:
            return list(range(min(top_k, len(passages))))
        if len(passages) <= top_k:
            return list(range(len(passages)))
        try:
            scores = self._score_batch(query, passages)
            ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
            return ranked[:top_k]
        except (RuntimeError, ValueError, OSError) as e:
            log.warning("Rerank hatası, RRF korunuyor: %s", e)
            return list(range(min(top_k, len(passages))))

    def _score_batch(self, query: str, passages: list[str]) -> list[float]:
        all_scores: list[float] = []
        for start in range(0, len(passages), self._batch_size):
            batch = passages[start:start + self._batch_size]
            pairs = [(query, p[:2000]) for p in batch]
            encodings = self._tokenizer.encode_batch(pairs)
            bs = len(encodings)
            max_len = min(max(len(e.ids) for e in encodings), self._max_length)
            input_ids = np.zeros((bs, max_len), dtype=np.int64)
            attention_mask = np.zeros((bs, max_len), dtype=np.int64)
            for i, enc in enumerate(encodings):
                ids = enc.ids[:max_len]
                input_ids[i, :len(ids)] = ids
                attention_mask[i, :len(enc.attention_mask[:max_len])] = enc.attention_mask[:max_len]
            feed = {'input_ids': input_ids, 'attention_mask': attention_mask}
            if 'token_type_ids' in self._input_names:
                feed['token_type_ids'] = np.zeros_like(input_ids)
            outputs = self._session.run(None, feed)
            all_scores.extend(outputs[0].flatten().tolist())
        return all_scores


def get_reranker_manager() -> RerankerManager | None:
    """Singleton reranker manager — lazy load. Model yoksa None döner (RRF fallback)."""
    global _RERANKER_MANAGER, _RERANKER_AVAILABLE
    if _RERANKER_MANAGER is not None:
        return _RERANKER_MANAGER if _RERANKER_AVAILABLE else None
    model_dir = getattr(CONFIG, 'RERANKER_MODEL_DIR', '')
    if not model_dir:
        # Ev önbelleği değil; sistem dizini (testler evi korur, reranker
        # dosyası oraya yazılmaz). CONFIG doluysa o dizin aynen kullanılır.
        _sys = os.environ.get('PDFCHAT_SYSTEM_DIR')
        if not _sys:
            _veri = os.environ.get('PDFCHAT_DATA_DIR')
            _sys = (str(Path(_veri).expanduser().parent / 'system') if _veri
                    else str(Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share').expanduser() / 'pdf-chat/data/system'))
        model_dir = str(Path(_sys) / 'reranker')
    model_path = str(Path(model_dir) / 'model.onnx')
    _RERANKER_MANAGER = RerankerManager(model_path=model_path)
    if not getattr(CONFIG, 'RERANKER_ENABLED', False):
        log.debug("Reranker devre dışı (CONFIG.RERANKER_ENABLED=False)")
        _RERANKER_AVAILABLE = False
        return None
    _RERANKER_AVAILABLE = _RERANKER_MANAGER.load()
    return _RERANKER_MANAGER if _RERANKER_AVAILABLE else None


# ============================================================================
# SEMANTIC SEARCH ENGINE v3 (from semantic_search_patch.py)
# ============================================================================

class SemanticSearchEngine:
    """
    FastEmbed (ONNX) tabanli anlamsal arama motoru.

    Ozellikler:
    - GPU bagimliligi yok -- saf CPU / ONNX Runtime
    - Lazy model yukleme -- uygulama baslangicini yavaslalmaz
    - TurkishNormalizer: BM25PageIndexFast ile ayni pipeline
    - RRF hibrit skorlama -- BM25 + semantic tutarli birlestirme
    - invalidate_index(path) -- PDF silinince vektorler temizlenir
    - Disk cache -- yeniden baslamada model indirmeden yuklenir
    - Incremental build -- np.vstack O(n) kopya problemi yok
    """

    def __init__(self, lemmatizer: TurkishLemmatizer):
        self._normalizer = TurkishNormalizer(lemmatizer)
        self._model: Any | None = None
        self._lock = threading.Lock()

        self._available = False
        self._loading = False
        self._load_attempted = False
        self._last_attempt_ts = 0.0

        self._entries: list[dict[str, Any]] = []
        self._vec_list: list[Any] = []
        self._matrix: Any | None = None

        self._path_ranges: dict[str, tuple[int, int]] = {}
        self._page_to_entries: dict[int, list[int]] = {}

        cache_dir = getattr(CONFIG, "DATA_DIR", DATA_DIR) if hasattr(CONFIG, "DATA_DIR") else DATA_DIR
        self._disk_cache = _VectorDiskCache(cache_dir)

        self._model_name = getattr(CONFIG, "SEMANTIC_MODEL_NAME",
                                   "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
        self._top_k = getattr(CONFIG, "SEMANTIC_TOP_K", 5)

        log.info("SemanticSearchEngine hazir (model yukleme lazy)")

    def chunk_document(self, pages: list[str]) -> list[dict[str, Any]]:
        """Sayfa listesini chunk'lara boler (full_text.split('\\f') sonucu)."""
        return chunk_document(pages)

    @property
    def is_ready(self) -> bool:
        return self._available and self._matrix is not None

    def _ensure_loaded(self) -> bool:
        if self._available:
            return True

        with self._lock:
            if self._available:
                return True
            if self._loading:
                return False

            retry = getattr(CONFIG, "SEMANTIC_RETRIEVAL_INTERVAL_SEC", 30)
            if self._load_attempted and (time.time() - self._last_attempt_ts) < retry:
                return False

            if not FASTEMBED_AVAILABLE or not NUMPY_AVAILABLE:
                log.debug("fastembed/numpy eksik -- semantic search kapali")
                return False

            if not getattr(CONFIG, "SEMANTIC_SEARCH_ENABLED", True):
                log.debug("SEMANTIC_SEARCH_ENABLED=False")
                return False

            self._loading = True
            self._load_attempted = True
            self._last_attempt_ts = time.time()

        model, ok = None, False
        try:
            log.info("FastEmbed modeli yükleniyor: %s", self._model_name)
            from pdfchat_models import fastembed_kwargs
            model = TextEmbedding(**fastembed_kwargs(self._model_name, threads=4))
            ok = True
            log.info("FastEmbed model hazir")
        except Exception as e:
            log.warning("FastEmbed yuklenemedi: %s", e, exc_info=True)  # aday-66: traceback-koru

        with self._lock:
            self._model = model if ok else None
            self._available = ok
            self._loading = False

        return ok

    def build_index(
        self,
        chunks: list[dict[str, Any]],
        pdf_path: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """Chunk listesini vektorlestirir ve indekse ekler."""
        if not chunks:
            return

        use_disk_cache = getattr(CONFIG, "SEMANTIC_VECTOR_CACHE", True)
        if use_disk_cache and pdf_path and NUMPY_AVAILABLE:
            cached_vecs, cached_chunks = self._disk_cache.load(pdf_path)
            if cached_vecs is not None and cached_chunks:
                log.info("Disk cache'ten vektorler yuklendi: %s", pdf_path)
                self._merge(cached_vecs, cached_chunks, pdf_path, metadata or {})
                return

        if not self._ensure_loaded():
            log.warning("Semantic motor hazir degil, indeks atlandi")
            return

        meta = metadata or {}
        texts = [c["text"] for c in chunks]
        norm_chunks = [self._normalizer.normalize(t) for t in texts]

        try:
            vecs = np.array(list(self._model.embed(norm_chunks)), dtype=np.float32)
        except (ValueError, TypeError) as e:
            log.error("Vektorlestirme hatasi: %s", e, exc_info=True)  # aday-66: traceback-koru
            return

        if use_disk_cache and pdf_path:
            self._disk_cache.save(pdf_path, vecs, chunks)

        self._merge(vecs, chunks, pdf_path, meta)
        log.info("Semantic indeks guncellendi: +%s chunk (toplam %s)", len(chunks), len(self._entries))

    def _merge(
        self,
        vecs: Any,
        chunks: list[dict[str, Any]],
        pdf_path: str,
        meta: dict[str, Any],
    ) -> None:
        """Vektor ve chunk listesini mevcut indekse ekler."""
        start = len(self._entries)

        for chunk_data, vec in zip(chunks, vecs):
            entry_idx = len(self._entries)
            page_num = chunk_data.get("page_num", 0)
            self._entries.append({
                "text": chunk_data["text"],
                "page_num": page_num,
                "pdf_path": pdf_path,
                "meta": meta,
            })
            self._vec_list.append(np.asarray(vec, dtype=np.float32))
            self._page_to_entries.setdefault(page_num, []).append(entry_idx)

        end = len(self._entries)
        if pdf_path:
            self._path_ranges[pdf_path] = (start, end)

        self._matrix = np.array(self._vec_list, dtype=np.float32)

    def invalidate_index(self, pdf_path: str) -> None:
        """Verilen PDF'e ait tum chunk ve vektorleri indeksten cikarir."""
        pdf_path = str(Path(pdf_path))
        if pdf_path not in self._path_ranges:
            return

        start, end = self._path_ranges.pop(pdf_path)
        del self._entries[start:end]
        del self._vec_list[start:end]

        removed = end - start
        for p, (s, e) in list(self._path_ranges.items()):
            if s >= end:
                self._path_ranges[p] = (s - removed, e - removed)

        self._page_to_entries.clear()
        for idx, entry in enumerate(self._entries):
            pn = entry.get("page_num", 0)
            self._page_to_entries.setdefault(pn, []).append(idx)

        self._matrix = np.array(self._vec_list, dtype=np.float32) if self._vec_list else None
        self._disk_cache.delete(pdf_path)

        log.info("Semantic indeks temizlendi: %s (%s chunk)", pdf_path, removed)

    def clear_index(self) -> None:
        """Tum indeksi sifirlar."""
        self._entries.clear()
        self._vec_list.clear()
        self._matrix = None
        self._path_ranges.clear()
        self._page_to_entries.clear()
        log.info("Tum semantic indeks temizlendi")

    def semantic_search(
        self,
        query: str,
        top_k: int | None = None,
    ) -> list[dict[str, Any]]:
        """Kosinus benzerligi ile en yakin chunk'lari dondurur."""
        if self._matrix is None or not self._ensure_loaded():
            return []

        top_k = top_k or self._top_k
        norm_q = self._normalizer.normalize(query)

        try:
            qvec = np.array(list(self._model.embed([norm_q])))[0]
        except (ValueError, TypeError) as e:
            log.error("Sorgu vektorlestirme hatasi: %s", e, exc_info=True)  # aday-66: traceback-koru
            return []

        norms = np.linalg.norm(self._matrix, axis=1)
        norms[norms == 0] = 1.0
        qnorm = np.linalg.norm(qvec) or 1.0
        scores = np.dot(self._matrix, qvec) / (norms * qnorm)

        top_idxs = np.argsort(scores)[::-1][:top_k]

        return [
            {
                "score": float(scores[i]),
                "text": self._entries[i]["text"],
                "page_num": self._entries[i]["page_num"],
                "pdf_path": self._entries[i]["pdf_path"],
                "meta": self._entries[i]["meta"],
                "idx": int(i),
            }
            for i in top_idxs
        ]

    def hybrid_search(
        self,
        query: str,
        bm25_page_idxs: list[int],
        top_k: int | None = None,
        alpha: float = 0.6,
    ) -> list[dict[str, Any]]:
        """
        Reciprocal Rank Fusion (RRF) ile BM25 ve semantic sonuclari birlestirir.
        """
        alpha = getattr(CONFIG, "SEMANTIC_EMBED_WEIGHT", alpha)
        beta = 1.0 - alpha
        top_k = top_k or self._top_k
        K = 60

        sem_scores: dict[int, float] = {}
        if self._matrix is not None and self._ensure_loaded():
            sem_results = self.semantic_search(query, top_k=max(top_k * 3, 20))
            for rank, r in enumerate(sem_results):
                sem_scores[r["idx"]] = alpha * (1.0 / (K + rank + 1))

        bm25_scores: dict[int, float] = {}
        for rank, page_num in enumerate(bm25_page_idxs):
            entry_idxs = self._page_to_entries.get(page_num, [])
            rrf = beta * (1.0 / (K + rank + 1))
            for eidx in entry_idxs:
                bm25_scores[eidx] = bm25_scores.get(eidx, 0.0) + rrf

        all_idxs = set(sem_scores) | set(bm25_scores)
        combined = []
        for i in all_idxs:
            if i >= len(self._entries):
                continue
            e = self._entries[i]
            combined.append({
                "score": sem_scores.get(i, 0.0) + bm25_scores.get(i, 0.0),
                "sem_score": sem_scores.get(i, 0.0),
                "bm25_score": bm25_scores.get(i, 0.0),
                "text": e["text"],
                "page_num": e["page_num"],
                "pdf_path": e["pdf_path"],
                "idx": i,
            })
        combined.sort(key=lambda x: x["score"], reverse=True)

        # A9: Cross-encoder reranking — RRF top-N adaylarını reranker'a ver
        reranker = get_reranker_manager()
        if reranker is not None and len(combined) > top_k:
            rerank_n = getattr(CONFIG, 'RERANKER_CANDIDATE_COUNT', 20)
            candidates = combined[:rerank_n]
            import time as _t
            t0 = _t.perf_counter()
            ranked = reranker.rerank(query, [c["text"] for c in candidates], top_k=top_k)
            log.info("PERF: Reranker %d→%d: %.0fms", len(candidates), top_k, (_t.perf_counter()-t0)*1000)
            return [candidates[i] for i in ranked]

        return combined[:top_k]

    def get_stats(self) -> dict[str, Any]:
        return {
            "engine": "fastembed",
            "model": self._model_name,
            "available": self._available,
            "ready": self.is_ready,
            "chunks": len(self._entries),
            "pdf_files": len(self._path_ranges),
            "vector_dim": int(self._matrix.shape[1]) if self._matrix is not None else 0,
            "top_k": self._top_k,
            "disk_cache": DISKCACHE_AVAILABLE,
        }


# ============================================================================
# BM25 PAGE INDEX FAST (from bm25s_patch.py - full version)
# ============================================================================

def sanitize_rank_bm25_idf(engine) -> bool:
    """rank_bm25 yedek motorunun idf'sini Lucene tarzı pozitif tabana çeker.

    rank_bm25'in Okapi idf'si (``log(N-n+0.5)-log(n+0.5)``) terim paragrafların
    yarısından fazlasında geçtiğinde negatifleşir; epsilon tabanı da ortalama
    idf negatifse negatif kalır. Eşleşen paragraf böylece 0/negatif puan alır ve
    ``score > 0`` süzgeci gerçek eşleşmeyi gizler. Lucene varyantı
    ``log(1 + (N-n+0.5)/(n+0.5))`` her zaman pozitiftir; terim içermeyen
    paragrafın puanı yine 0 kalır, yalnız sık terimlerin katkısı küçülür.
    bm25s motoru zaten bu varyantı kullandığından iki motorun skorları
    karşılaştırılabilir olur. Yalnız tanınan BM25Okapi alanlarına dokunulur;
    belge sıklıkları ``doc_freqs`` sayılarak beklenmedik yapıdaki motorlar
    olduğu gibi bırakılır.
    """
    import math
    idf = getattr(engine, 'idf', None)
    size = getattr(engine, 'corpus_size', None)
    doc_freqs = getattr(engine, 'doc_freqs', None)
    if (not isinstance(idf, dict) or not idf or type(size) is not int or size < 1 or
            not isinstance(doc_freqs, list) or len(doc_freqs) != size):
        return False
    counts: dict = {}
    for doc in doc_freqs:
        if not isinstance(doc, dict):
            return False
        for term in doc:
            counts[term] = counts.get(term, 0) + 1
    if set(counts) != set(idf):
        return False
    for term, n in counts.items():
        idf[term] = math.log(1.0 + (size - n + 0.5) / (n + 0.5))
    return True


def bm25_ayarlar() -> tuple[float, float]:
    """aday-201: BM25 k1/b ayarı — env ile üstüne-yazılabilir varsayılanlar.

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


class BM25PageIndexFast:
    """
    bm25s tabanli ultra hizli paragraf indeksleme (Unified Chunk Pipeline).

    Artik sayfa degil **paragraf** granülaritesinde calisir.
    SemanticSearchEngine ile ayni split_document_chunks() yolunu kullanir.

    Geriye uyumluluk için:
    - _pages property: paragraflari sayfa bazinda birlestirip döndürür
    - get_top_pages(): paragraf skorlarini sayfa seviyesine toplayip döndürür (list[int])
    - get_top_chunks():  yeni — dogrudan (chunk_idx, page_idx, score, text) döndürür
    """

    # Yüzey biçimi ile kök aynı şey değildir: "için" → "iç" ve
    # "ile" → "il" olabilir; anlamlı "iç" ve "il" köklerini silme.
    _STOP_SURFACE: frozenset[str] = frozenset({"için", "ile"})
    _STOP_STEMS: set[str] = {
        "bir", "bu", "ne", "ve", "ile", "de", "da", "mi", "mı", "mu", "mü",
        "ic", "ol", "var", "yok", "nas", "ned", "hang", "gib",
        "dah", "cok", "her", "tum", "şu", "o",
    }

    def __init__(self, lemmatizer: TurkishLemmatizer):
        self._lemmatizer = lemmatizer
        self._bm25: Any = None
        self._engine = "none"
        self._chunks: list[str] = []        # Paragraf metinleri
        self._page_map: list[int] = []      # Her paragrafın sayfa indeksi
        self._chunk_metadata: list[dict] = []
        self._corpus_tokens: list[list[str]] = []
        # aday-41: _pages sayfa-birleşim önbelleği; build() başında düşürülür.
        self._pages_onbellek: list[str] | None = None

        if BM25S_AVAILABLE:
            log.info("BM25PageIndexFast: bm25s motoru kullanilacak")
        else:
            log.warning("BM25PageIndexFast: rank_bm25 fallback kullanilacak")

    @property
    def is_ready(self) -> bool:
        return self._bm25 is not None

    @property
    def _pages(self) -> list[str]:
        """Geriye uyumluluk: paragraflari sayfa bazinda birlestirip döndürür.

        Orijinal sayfa numaralarına göre indekslenir — eksik sayfalar için
        boş string döndürür. Böylece pages[page_idx] her zaman doğru sayfayı verir.

        aday-41: birleşim önbellekte tutulur (build() başında düşürülür);
        her erişimde tüm-belge metni yeniden birleştirilmez. Dönüş her zaman
        taze liste kopyasıdır — çağıranın mutasyonu önbelleği bozamaz.
        """
        onbellek = getattr(self, "_pages_onbellek", None)
        if onbellek is None:
            if not self._page_map:
                onbellek = list(self._chunks)
            else:
                max_page = max(self._page_map)
                page_texts: dict[int, str] = {}
                for i, page_idx in enumerate(self._page_map):
                    if i < len(self._chunk_metadata) and self._chunk_metadata[i].get("table_candidate"):
                        continue  # generated rows are not original page text
                    page_texts.setdefault(page_idx, "")
                    page_texts[page_idx] += self._chunks[i] + "\n"
                onbellek = [page_texts.get(p, "").strip() for p in range(max_page + 1)]
            self._pages_onbellek = onbellek
        return list(onbellek)  # aday-122 (DIŞ-ANALİZ-14 P3): ölü-ikinci-return silindi

    def _tokenize(self, text: str, memo: dict[str, str] | None = None) -> list[str]:
        """Kökleri bul; tek indeks kurulumunda yinelenen kelimeleri tekrar çözümleme.

        aday-175/176: OCR i/ı ve harf/rakam karışıklığına tolerans — katlama
        kök ÇIKTISINA uygulanır (girdiye değil): kökleyici gerçek Türkçe
        yüzeyi görür, '-lığı/-lar' gibi ek desenleri bozulmaz; sorgu ve
        derlem aynı katlamalı kök uzayında buluşur ('fındık'/'findık' →
        'findik', 'yağ'/'yag' → 'yag', '2021'/'2O2l' → '2o2l').
        """
        tokens = []
        for word in re.findall(r"\b\w+\b", tr_lower(text)):
            if len(word) < MIN_BM25_TOKEN_LEN or word in self._STOP_SURFACE:
                continue
            if memo is not None and word in memo:
                lemma = memo[word]
            else:
                lemma = self._lemmatizer.get_stem(word)
                if lemma in self._STOP_STEMS:
                    rescue = getattr(self._lemmatizer, "get_bm25_stem", None)
                    if callable(rescue):
                        lemma = rescue(word, lemma, self._STOP_STEMS)
                if lemma in self._STOP_STEMS:
                    continue  # stop kök: token yok, memo'ya yazma
                # aday-175/176: katlama kök çıktısında; stop süzgeci gerçek kökle yapıldı.
                lemma = lemma.translate(OCR_KATLAMA)
                if memo is not None and len(memo) < 100_000:
                    memo[word] = lemma
            tokens.append(lemma)
        return tokens

    def build(self, full_text: str) -> None:
        """Paragraf bazli tokenizasyon ve indeks olusturma.

        split_document_chunks() kullanir — SemanticSearchEngine ile ayni granülarite.
        bm25s ile ultra hizli indeksleme.
        """
        # aday-41: sayfa-birleşim önbelleğini düşür (yeniden kurulum güvenliği).
        self._pages_onbellek = None
        self._bm25 = None
        self._engine = "none"
        self._chunks = []
        self._page_map = []
        self._chunk_metadata = []
        self._corpus_tokens = []
        from pdfchat_bm25_compat import begin_build, finish_build
        pipeline_before = begin_build(self)
        from pdfchat_chunking import split_document_with_metadata, metadata_search_text
        chunks, page_map, metadata = split_document_with_metadata(full_text)
        if not chunks:
            log.warning("BM25 indeksleme için chunk bulunamadı")
            return

        self._chunks = chunks
        self._page_map = page_map
        self._chunk_metadata = metadata
        # Önbellek yalnızca bu build sırasında yaşar; belge bitince bellek bırakılır.
        stems_for_build: dict[str, str] = {}
        self._corpus_tokens = [self._tokenize(c + "\n" + metadata_search_text(m), stems_for_build)
                               for c, m in zip(self._chunks, self._chunk_metadata)]

        # Boş token listesi olan chunk'ları filtrele
        filtered_chunks: list[str] = []
        filtered_tokens: list[list[str]] = []
        filtered_page_map: list[int] = []
        filtered_metadata: list[dict] = []
        for chunk, tokens, pidx, meta in zip(self._chunks, self._corpus_tokens, self._page_map, self._chunk_metadata):
            if tokens:
                filtered_chunks.append(chunk)
                filtered_tokens.append(tokens)
                filtered_page_map.append(pidx)
                filtered_metadata.append(meta)

        self._chunks = filtered_chunks
        self._corpus_tokens = filtered_tokens
        self._page_map = filtered_page_map
        self._chunk_metadata = filtered_metadata

        if not self._corpus_tokens:
            log.warning("BM25 indeksleme icin token bulunamadi")
            return

        self._rebuild_engine()
        finish_build(self, pipeline_before)

    def _rebuild_engine(self) -> None:
        """Tokenlardan mevcut en iyi motoru kur; eski rank önbelleğini de yükselt."""
        self._bm25 = None
        self._engine = "none"
        if not self._corpus_tokens:
            return
        if BM25S_AVAILABLE:
            try:
                _k1, _b = bm25_ayarlar()
                engine = bm25s.BM25(k1=_k1, b=_b)  # aday-201: k1/b env-ayarlanabilir
                engine.index(self._corpus_tokens, show_progress=False)
                self._bm25 = engine
                self._engine = "bm25s"
                log.info("bm25s indeks olusturuldu: %s paragraf", len(self._chunks))
                return
            except Exception as e:
                log.warning("bm25s indeksleme hatasi: %s; rank_bm25 deneniyor", e, exc_info=True)  # aday-66: traceback-koru
        self._fallback_to_rank_bm25()

    def _fallback_to_rank_bm25(self) -> None:
        """rank_bm25 fallback."""
        if BM25Okapi is None:
            log.error("Hem bm25s hem de rank_bm25 bulunamadi")
            return

        try:
            _k1, _b = bm25_ayarlar()  # aday-201: fallback da aynı ayarları izler
            self._bm25 = BM25Okapi(self._corpus_tokens, k1=_k1, b=_b)
            self._engine = "rank_bm25_fallback"
            sanitize_rank_bm25_idf(self._bm25)
            log.info("rank_bm25 fallback indeks olusturuldu: %s paragraf", len(self._chunks))
        except (OSError, ValueError, AttributeError) as e:
            log.error("rank_bm25 indeksleme hatasi: %s", e, exc_info=True)  # aday-66: traceback-koru

    def get_top_chunks(
        self, query: str, top_k: int = 10
    ) -> list[tuple[int, int, float, str]]:
        """Sorguya gore en benzer paragraflari detayli döndürür.

        Returns: list[tuple[chunk_idx, page_idx, score, text]]
        - chunk_idx: Paragraf indeksi
        - page_idx:  Paragrafın ait olduğu sayfa indeksi
        - score:     BM25 skoru
        - text:      Paragraf metni
        """
        if not self.is_ready or top_k <= 0:
            return []

        query_tokens = self._tokenize(query)
        if not query_tokens:
            return []

        try:
            if hasattr(self._bm25, "retrieve"):
                # bm25s sonuçları (sorgu, sonuç) boyutunda numpy dizileridir;
                # k, belge sayısını aşamaz ve tek sorgu iç içe liste olmalıdır.
                k = min(max(int(top_k), 0), len(self._chunks))
                if not k:
                    return []
                results, scores = self._bm25.retrieve([query_tokens], k=k, show_progress=False)
                out: list[tuple[int, int, float, str]] = []
                for cidx, score in zip(results[0], scores[0]):
                    cidx, score = int(cidx), float(score)
                    if 0 <= cidx < len(self._chunks) and score > 0:
                        out.append((cidx, self._page_map[cidx], score, self._chunks[cidx]))
                return out

            elif hasattr(self._bm25, "get_scores"):
                # Indekste hiç olmayan bir kök BM25Okapi.get_scores'u
                # düşürür; bilinen köklere süzüp öyle puanla.
                idf = getattr(self._bm25, "idf", None)
                if isinstance(idf, dict):
                    query_tokens = [token for token in query_tokens if token in idf]
                    if not query_tokens:
                        return []
                all_scores = self._bm25.get_scores(query_tokens)
                if np is not None:
                    top_idx = np.argsort(all_scores)[::-1][:top_k]
                    top_idx_list = top_idx.tolist()
                else:
                    indexed = [(i, s) for i, s in enumerate(all_scores)]
                    indexed.sort(key=lambda x: x[1], reverse=True)
                    top_idx_list = [i for i, _ in indexed[:top_k]]

                return [
                    (cidx, self._page_map[cidx], float(all_scores[cidx]), self._chunks[cidx])
                    for cidx in top_idx_list
                    if 0 <= cidx < len(self._chunks) and all_scores[cidx] > 0
                ]

        except Exception as e:
            log.error("BM25 arama hatasi: %s", e, exc_info=True)  # aday-66: traceback-koru

        return []

    def get_top_pages(self, query: str, top_k: int = 10) -> list[int]:
        """Geriye uyumluluk: paragraf skorlarindan sayfa indekslerini türetir.

        Returns: list[int] — page_idx listesi (skor azalan sira)
        """
        chunks = self.get_top_chunks(query, top_k=top_k * 3)
        if not chunks:
            return []

        # Sayfa bazlı skor toplama (max score + count bonus)
        page_scores: dict[int, float] = {}
        page_chunk_count: dict[int, int] = {}
        for _cidx, page_idx, score, _text in chunks:
            page_scores[page_idx] = page_scores.get(page_idx, 0) + score
            page_chunk_count[page_idx] = page_chunk_count.get(page_idx, 0) + 1

        # Sayfa skorunu normalize et: ortalama + count bonus
        for page_idx in page_scores:
            count = page_chunk_count[page_idx]
            page_scores[page_idx] = page_scores[page_idx] / count + 0.1 * count

        sorted_pages = sorted(page_scores.items(), key=lambda x: -x[1])[:top_k]
        return [pidx for pidx, _score in sorted_pages]

    def get_page_text(self, page_idx: int) -> str:
        """Geriye uyumluluk: sayfa index'ine gore birlestirilmis metin dondurur."""
        pages = self._pages
        if 0 <= page_idx < len(pages):
            return pages[page_idx]
        return ""

    def get_stats(self) -> dict[str, Any]:
        """Indeks istatistiklerini dondurur."""
        return {
            "engine": self._engine,
            "chunks": len(self._chunks),
            "pages": len(set(self._page_map)),
            "total_tokens": sum(len(tokens) for tokens in self._corpus_tokens),
            "ready": self.is_ready,
        }


# ============================================================================
# LIBRARIAN MODE (from librarian_mode.py + WRITE/TASK_SYSTEM_PROMPTS from old merged)
# ============================================================================

class TaskType(Enum):
    """Gorev tipleri."""
    FIND = "find"
    WRITE = "write"          # Sayfayi oldugu gibi yaz / goster (API bypass)
    SUMMARIZE = "summarize"
    TRANSLATE = "translate"
    EXPLAIN = "explain"
    EXTRACT = "extract"


@dataclass
class PageIntent:
    """Sayfa bazli intent."""
    pages: list[int]
    page_range: tuple[int, int] | None = None
    task: TaskType = TaskType.FIND
    original_query: str = ""
    confidence: float = 1.0

    @property
    def is_page_request(self) -> bool:
        """Bu bir sayfa istegi mi?"""
        return len(self.pages) > 0 or self.page_range is not None

    @property
    def is_range_request(self) -> bool:
        """Bu bir sayfa araligi istegi mi?"""
        return self.page_range is not None


@dataclass
class LibrarianPlan:
    """Kutuphane gorevlisi plani (TOML formatinda saklanir)."""
    request_type: str = "page_fetch"
    pages: list[int] = field(default_factory=list)
    page_range: tuple[int, int] | None = None
    task: str = "find"
    original_query: str = ""
    fetched_pages: int = 0
    total_pages: int = 0
    skip_bm25: bool = True
    system_prompt_override: str | None = None
    bypass_online_ai: bool = False  # True -> API cagrisi yapma, metni direkt goster

    def to_toml(self) -> str:
        """TOML formatina cevir."""
        lines = ["[request]"]
        lines.append(f'type = "{self.request_type}"')
        if self.pages:
            lines.append(f"pages = {self.pages}")
        if self.page_range:
            lines.append(f"page_range = [{self.page_range[0]}, {self.page_range[1]}]")
        lines.append(f'task = "{self.task}"')
        lines.append(f'original_query = "{self.original_query}"')
        lines.append("")
        lines.append("[context]")
        lines.append(f"fetched_pages = {self.fetched_pages}")
        lines.append(f"total_pages = {self.total_pages}")
        lines.append(f"skip_bm25 = {str(self.skip_bm25).lower()}")
        if self.system_prompt_override:
            lines.append("")
            lines.append("[system]")
            lines.append(f'prompt = """{self.system_prompt_override}"""')
        return "\n".join(lines)


class LibrarianMode:
    """
    Kutuphane gorevlisi - sayfa bazli direkt erisim modu.

    Kullanici mesajlarindan intent tespiti yapar, sayfa numaralarini cikarir,
    ve istenen sayfalari dogrudan PDF metninden keser veya PyMuPDF ile ceker.
    """

    PAGE_PATTERNS = [
        r"sayfa\s+(\d+)",
        r"page\s+(\d+)",
        r"sf\.?\s*(\d+)",
        r"p\.?\s*(\d+)",
        r"(\d+)\.?\s*sayfa",
        r"(\d+)\.?\s*page",
    ]

    RANGE_PATTERNS = [
        r"sayfa\s+(\d+)\s*(?:[-\u2013]|ile|to|ve|arası|aralığı)\s*(\d+)",
        r"page\s+(\d+)\s*(?:[-\u2013]|to|and|through)\s*(\d+)",
        r"(\d+)\s*(?:[-\u2013]|ile|to|ve|arası)\s*(\d+)\s*sayfa",
        r"(\d+)\s*(?:[-\u2013]|to|and|through)\s*(\d+)\s*page",
    ]

    # Türkçe sıra sayıları → rakam karşılıkları
    TURKISH_ORDINALS = {
        "birinci": 1, "ilk": 1, "1inci": 1, "1nci": 1,
        "ikinci": 2, "2nci": 2,
        "üçüncü": 3, "ucuncu": 3, "3üncü": 3, "3uncu": 3,
        "dördüncü": 4, "dorduncu": 4, "4üncü": 4, "4uncu": 4,
        "beşinci": 5, "besinci": 5, "5inci": 5,
        "altıncı": 6, "altinci": 6, "6ıncı": 6, "6inci": 6,
        "yedinci": 7, "7inci": 7,
        "sekizinci": 8, "8inci": 8,
        "dokuzuncu": 9, "9uncu": 9,
        "onuncu": 10, "10uncu": 10,
        "on birinci": 11, "onbirinci": 11,
        "on ikinci": 12, "onikinci": 12,
        "yirminci": 20, "20nci": 20,
        "otuzuncu": 30, "30uncu": 30,
        "kırkıncı": 40, "kirkinci": 40, "40ıncı": 40,
        "ellinci": 50, "50nci": 50,
        "yüzüncü": 100, "yuzuncu": 100, "100üncü": 100,
        "son": -1,    # son sayfa
        "sonuncu": -1, # sonuncu sayfa
    }

    # Göreceli sayfa ifadeleri pattern'leri
    RELATIVE_PAGE_PATTERNS = [
        (r"(?:son|sonuncu)\s*sayfa", "last"),
        (r"(?:ilk|birinci)\s*sayfa", "first"),
        (r"(?:önceki|bir önceki|evvelki)\s*sayfa", "previous"),
        (r"(?:sonraki|bir sonraki|ardındaki)\s*sayfa", "next"),
    ]

    TASK_PATTERNS = {
        TaskType.FIND: [
            r"bul", r"find", r"getir", r"fetch", r"show", r"goster",
            r"neyi", r"nedir", r"hangi", r"what", r"which",
            r"ne var", r"icerigi nedir",
            r"onemli\s+cumle", r"önemli\s+cümle",         # "önemli cümle"
            r"onemli\s+bir\s+cumle", r"önemli\s+bir\s+cümle",  # "önemli bir cümle"
            r"sec", r"seç",                              # "seç"
            r"one\s+cikar", r"öne\s+çıkar",              # "öne çıkar"
            r"belirle", r"isaret", r"işaret",            # "belirle", "işaretle"
            r"nerede", r"nerede", r"kim", r"kaç",        # "nerede", "kim", "kaç tane"
            r"göster", r"bak", r"oku", r"ver",           # "göster", "bak", "oku", "ver"
            r"ara\s", r"ara\b",                           # "ara" (kelime sonu)
            r"gotur", r"götür",                           # "götür"
        ],
        TaskType.WRITE: [
            r"\byaz\b", r"\byansıt\b", r"\bçıkıtı ver\b", r"\bwrite\b",
            r"sayfayi\s+yaz", r"sayfayı\s+yaz",          # "sayfayı yaz" (tam sayfa)
            r"tamamini\s+yaz", r"tamamını\s+yaz",        # "tamamını yaz"
            r"metni\s+yaz",                              # "metni yaz" (tam metin)
            r"aktar", r"dök",                             # "aktar", "dök"
            # NOT: "önemli cümle yaz" FIND kapsamındadır — WRITE değildir!
        ],
        TaskType.SUMMARIZE: [
            r"ozetle", r"özetle", r"summarize", r"ozet", r"özet",
            r"summary", r"topla",
            r"kisaca", r"kısaca", r"briefly", r"ozetini", r"özetini"
        ],
        TaskType.TRANSLATE: [
            r"tercume", r"tercüme",
            r"cevir", r"çevir",
            r"translate", r"translation", r"ceviri", r"çeviri",
            r"turkceye", r"türkçeye", r"turkce", r"türkçe",
            r"ingilizceye", r"ingilizce",
            r"almancaya", r"almanca",
            r"fransızcaya", r"fransızca", r"fransizca",
            r"rusça", r"rusca", r"arapça", r"arapca",
            r"ispanyolca", r"italyanca", r"çince", r"cince",
            r"japonca", r"korece",
        ],
        TaskType.EXPLAIN: [
            r"acikla", r"açıkla", r"explain", r"anlat",
            r"describe", r"aciklama", r"açıklama",
            r"nedir", r"ne demek"
        ],
        TaskType.EXTRACT: [
            r"cikar", r"çıkar", r"extract", r"al", r"listele",
            r"verileri", r"pull", r"get data"
        ],
    }

    # Gorev bazli sistem talimati (from librarian_mode.py SYSTEM_PROMPTS + old merged TASK_SYSTEM_PROMPTS)
    SYSTEM_PROMPTS = {
        TaskType.FIND: (
            "Kullanici belirli bir sayfadaki bilgiyi ariyor. "
            "Verilen sayfa metnini dikkatlice incele ve istenen bilgiyi bul. "
            "Sayfa numarasini ve ilgili bolumu belirt.\n\n"
            "ONEMLI: Sayfa metni zaten asagida verilmistir. "
            "'Erisimim yok' gibi yanitlar VERME.\n\n"
            "KRITIK KURAL — CUMLE SECME:\n"
            "Kullanici 'önemli cümle', 'önemli bir cümle', 'cümle seç' gibi bir istekte bulunursa:\n"
            "1. Sayfadaki TUM cumleleri oku ve degerlendir.\n"
            "2. En anlamli, en etkili veya en ayirt edici TEK cumleyi seç.\n"
            "3. SADECE o bir cumleyi yaz — sayfa tamamini YAZMA.\n"
            "4. Neden o cumleyi seçtigini kisa bir sekilde acikla.\n"
            "Örnek: Kullanici: '81. sayfadan önemli bir cümle yaz' →\n"
            "Yanit: '81. sayfada en dikkat çekici cümle: \"[seçilen cümle]\". \n"
            "Bu cümle [konu] ile ilgili en kapsayıcı ifade.'"
        ),
        TaskType.WRITE: (
            "Asagida bir PDF sayfasinin tam metni verilmistir.\n"
            "Bu metni kullaniciya oldugu gibi, eksiksiz bicimde sun.\n"
            "Yorum ekleme, kisaltma yapma; sadece metni duzenli sekilde aktar.\n"
            "Paragraf yapisini ve basliklari koru."
        ),
        TaskType.SUMMARIZE: (
            "Kullanici belirli sayfa(lar)in ozetini istiyor. "
            "Verilen sayfa metnini ana fikirleri vurgulayarak ozetle. "
            "Ozetin hangi sayfalardan geldigini belirt.\n\n"
            "ONEMLI: Sayfa metni zaten asagida verilmistir. "
            "'Erisimim yok' gibi yanitlar VERME."
        ),
        TaskType.TRANSLATE: (
            "Kullanici belirli bir sayfanin cevirisini istiyor. "
            "Verilen sayfa metnini istenen dile cevir. "
            "Ceviride orijinal anlami koru ve sayfa numarasini belirt.\n\n"
            "ONEMLI: Sayfa metni zaten asagida verilmistir. "
            "'Erisimim yok' gibi yanitlar VERME."
        ),
        TaskType.EXPLAIN: (
            "Kullanici belirli bir sayfadaki kavrami aciklamayi istiyor. "
            "Verilen sayfa metnindeki ilgili kavrami detayli acikla. "
            "Baglami ve sayfa numarasini belirt.\n\n"
            "ONEMLI: Sayfa metni zaten asagida verilmistir. "
            "'Erisimim yok' veya 'sayfa numarasina gore erisemem' gibi yanitlar VERME. "
            "Metin senin onunde, dogrudan aciklama yap."
        ),
        TaskType.EXTRACT: (
            "Kullanici belirli bir sayfadan veri cikarmayi istiyor. "
            "Verilen sayfa metninden istenen verileri yapilandirilmis sekilde cikar. "
            "Verilerin kaynagi sayfa numarasini belirt.\n\n"
            "ONEMLI: Sayfa metni zaten asagida verilmistir. "
            "'Erisimim yok' gibi yanitlar VERME."
        ),
    }

    # Online AI'a verilecek detayli sistem talimatlari (from old merged TASK_SYSTEM_PROMPTS)
    TASK_SYSTEM_PROMPTS = {
        TaskType.WRITE: (
            "Asagida bir PDF sayfasinin tam metni verilmistir.\n"
            "Bu metni kullaniciya oldugu gibi, eksiksiz bicimde sun.\n"
            "Yorum ekleme, kisaltma yapma; sadece metni duzenli sekilde aktar.\n"
            "Paragraf yapisini ve basliklari koru."
        ),
        TaskType.FIND: (
            "Asagida istenen sayfanin tam metni verilmistir.\n"
            "Kullanicinin sorusunu yalnizca bu icerige dayanarak yanitla.\n"
            "Cevap bu sayfada yoksa acikca belirt. Sayfa numarasini belirt.\n\n"
            "KRITIK: Sayfanin tum metnini isle, hicbir bolumu atlama.\n\n"
            "ONEMLI: Kullanicinin istedigi sayfa metni zaten asagida verilmiştir.\n"
            "'Sayfa erisimim yok' gibi bir yanit VERME. Metin senin onunde.\n\n"
            "CUMLE SECME KURALI:\n"
            "Kullanici 'önemli cümle', 'cümle seç', 'en önemli cümle' gibi bir istekte bulunursa:\n"
            "- Sayfadaki cumleler arasindan en anlamli TEK cumleyi seç.\n"
            "- SADECE o bir cumleyi ver, sayfanin tamamini YAZMA.\n"
            "- Kisa bir aciklama ekle: neden bu cumleyi seçtin."
        ),
        TaskType.SUMMARIZE: (
            "Asagida bir PDF sayfasinin tam metni verilmistir.\n"
            "Bu sayfanin ana fikirlerini ve onemli bilgilerini ozetle.\n"
            "Madde madde yaz. Sayfa numarasini belirt.\n\n"
            "ONEMLI: Kullanicinin istedigi sayfa metni zaten asagida verilmiştir.\n"
            "'Sayfa erisimim yok' gibi bir yanit VERME. Metin senin onunde."
        ),
        TaskType.TRANSLATE: (
            "Asagida bir PDF sayfasinin tam metni verilmistir.\n"
            "Bu metni Turkceye cevir. Teknik terimleri koruyarak akici ve dogal bir Turkce kullan.\n"
            "Orijinal yapiyi (paragraflar, basliklar, listeler) koru.\n"
            "Sadece cevriyi ver, orijinal metni tekrarlama.\n\n"
            "KRITIK: Sayfanin tamamini cevir, hicbir paragrafi atlama.\n\n"
            "ONEMLI: Kullanicinin istedigi sayfa metni zaten asagida verilmiştir.\n"
            "'Sayfa erisimim yok' gibi bir yanit VERME. Metin senin onunde."
        ),
        TaskType.EXPLAIN: (
            "Asagida bir PDF sayfasinin tam metni verilmistir.\n"
            "Bu sayfadaki kavramlari, terimleri ve fikirleri acikla.\n"
            "Basit ve anlasilir bir dil kullan. Ornekler ver.\n"
            "Sayfa numarasini belirt.\n\n"
            "ONEMLI: Kullanicinin istedigi sayfa metni zaten asagida verilmiştir.\n"
            "'Sayfa erisimim yok' veya 'sayfa numarasina gore erisemem' gibi bir yanit VERME.\n"
            "Metin senin onunde, dogrudan aciklama yap."
        ),
        TaskType.EXTRACT: (
            "Asagida bir PDF sayfasinin tam metni verilmistir.\n"
            "Kullanicinin istedigi bilgiyi bu metinden cikar.\n"
            "Sadece ilgili bilgiyi ver, gereksiz detaylara girme.\n"
            "Sayfa numarasini belirt.\n\n"
            "ONEMLI: Kullanicinin istedigi sayfa metni zaten asagida verilmiştir.\n"
            "'Sayfa erisimim yok' gibi bir yanit VERME. Metin senin onunde."
        ),
    }

    # Hedef dil tespiti icin regex pattern'leri
    _TARGET_LANG_PATTERNS = [
        (r"ingilizce\w*\s*(yaz|cevir|çevir|olarak)", "İngilizce"),
        (r"almanc\w+\s*(yaz|cevir|çevir|olarak|aya|a)", "Almanca"),
        (r"frans\w+\s*(yaz|cevir|çevir|olarak|ca)", "Fransızca"),
        (r"arapça\w*\s*(yaz|cevir|çevir|olarak)", "Arapça"),
        (r"rusça\w*\s*(yaz|cevir|çevir|olarak)", "Rusça"),
        (r"ispanyolca\w*\s*(yaz|cevir|çevir|olarak)", "İspanyolca"),
        (r"çince\w*\s*(yaz|cevir|çevir|olarak)", "Çince"),
        (r"japonca\w*\s*(yaz|cevir|çevir|olarak)", "Japonca"),
        # İngilizce anahtar kelimeler
        (r"(?:to\s+)?english\b", "İngilizce"),
        (r"(?:to\s+)?german\b", "Almanca"),
        (r"(?:to\s+)?french\b", "Fransızca"),
        (r"(?:to\s+)?arabic\b", "Arapça"),
        (r"(?:to\s+)?russian\b", "Rusça"),
        (r"(?:to\s+)?spanish\b", "İspanyolca"),
    ]

    def __init__(self):
        self._compiled_page_patterns = [re.compile(p, re.IGNORECASE) for p in self.PAGE_PATTERNS]
        self._compiled_range_patterns = [re.compile(p, re.IGNORECASE) for p in self.RANGE_PATTERNS]
        self._compiled_task_patterns = {
            task_type: [re.compile(p, re.IGNORECASE) for p in patterns]
            for task_type, patterns in self.TASK_PATTERNS.items()
        }

        # PyMuPDF ile dogrudan sayfa cekme
        self._page_processor: PDFPageProcessor | None = None
        if PYMUPDF_AVAILABLE:
            self._page_processor = PDFPageProcessor()
            log.info("LibrarianMode: PyMuPDF sayfa cekme aktif")

    def _build_translate_prompt(self, query: str, default_prompt: str) -> str:
        """Sorgudaki hedef dili tespit edip çeviri prompt'unu özelleştirir.

        Varsayılan TASK_SYSTEM_PROMPTS[TRANSLATE] Türkçeye çeviri için yazılmıştır.
        Kullanıcı başka bir hedef dil belirtirse (İngilizce, Almanca, Fransızca vb.),
        prompt o dile göre güncellenir. Türkçe hedef belirtilirse veya hedef dil
        tespit edilemezse varsayılan prompt döndürülür.

        Args:
            query: Kullanıcının orijinal sorgusu (ör: "5. sayfayı İngilizce yaz")
            default_prompt: TASK_SYSTEM_PROMPTS[TRANSLATE] — varsayılan çeviri prompt'u

        Returns:
            Hedef dile göre özelleştirilmiş çeviri prompt'u
        """
        # Türkçe hedef → varsayılan prompt (zaten Türkçeye çeviri için)
        turkce_patterns = [
            r"türkçe\w*\s*(yaz|çevir|cevir|olarak|ye|ya)",
            r"türkçeye\s*çevir",
            r"to\s+turkish",
        ]
        for pattern in turkce_patterns:
            if re.search(pattern, query, re.IGNORECASE):
                log.debug("☰ Librarian [translate]: Türkçe hedef → varsayılan prompt")
                return default_prompt

        # Hedef dil tespiti
        target_lang = None
        for pattern, lang_name in self._TARGET_LANG_PATTERNS:
            if re.search(pattern, query, re.IGNORECASE):
                target_lang = lang_name
                break

        if target_lang is None:
            log.debug("☰ Librarian [translate]: Hedef dil tespit edilemedi → varsayılan prompt")
            return default_prompt

        # Özel çeviri prompt'u oluştur
        custom_prompt = (
            f"Asagida bir PDF sayfasinin tam metni verilmistir.\n"
            f"Bu metni {target_lang} diline cevir. Teknik terimleri koruyarak "
            f"akici ve dogal bir {target_lang} kullan.\n"
            f"Orijinal yapiyi (paragraflar, basliklar, listeler) koru.\n"
            f"Sadece cevriyi ver, orijinal metni tekrarlama.\n\n"
            f"KRITIK: Sayfanin tamamini {target_lang} diline cevir, hicbir paragrafi atlama.\n\n"
            f"ONEMLI: Kullanicinin istedigi sayfa metni zaten asagida verilmistir.\n"
            f"'Sayfa erisimim yok' gibi bir yanit VERME. Metin senin onunde."
        )
        log.info("☰ Librarian [translate]: Hedef dil=%s → özel prompt oluşturuldu", target_lang)
        return custom_prompt

    def detect_intent(self, query: str, total_pages: int = 0) -> PageIntent:
        """Kullanici sorgusundan intent tespiti yapar.

        Args:
            query: Kullanıcı sorgusu
            total_pages: PDF toplam sayfa sayısı (göreceli sayfa referansları için gerekli:
                         "son sayfa" → total_pages, "önceki sayfa" → current-1)
        """
        query_lower = query.lower()

        # 0. Türkçe sıra sayısı normalizasyonu: "üçüncü sayfa" → "3. sayfa"
        query_normalized = query
        query_norm_lower = query_lower
        # UZUN kelimeler ÖNCE denenmeli — "sonuncu" > "son", "on birinci" > "on"
        sorted_ordinals = sorted(self.TURKISH_ORDINALS.items(), key=lambda x: len(x[0]), reverse=True)
        for word, num in sorted_ordinals:
            if word in query_lower:
                if num == -1:
                    # "son sayfa" → toplam sayfa sayısı
                    if total_pages > 0:
                        query_normalized = query_normalized.replace(word, str(total_pages))
                        query_norm_lower = query_norm_lower.replace(word, str(total_pages))
                else:
                    query_normalized = query_normalized.replace(word, str(num))
                    query_norm_lower = query_norm_lower.replace(word, str(num))

        # 1. Göreceli sayfa ifadeleri tespiti
        # NOT: Bu adım total_pages gerektirir; yoksa atlanır
        if total_pages > 0:
            for pattern, rel_type in self.RELATIVE_PAGE_PATTERNS:
                if re.search(pattern, query_norm_lower):
                    if rel_type == "last":
                        resolved_page = total_pages
                    elif rel_type == "first":
                        resolved_page = 1
                    else:
                        # previous/next — mevcut sayfa bilgisi olmadan çözülemez
                        # LLM'e bırak
                        continue
                    task = self._detect_task(query_lower)
                    log.info(
                        "☰ Librarian [intent]: GÖRECELİ SAYFA tespit → '%s' → sayfa %d, task=%s",
                        rel_type, resolved_page, task.value
                    )
                    return PageIntent(
                        pages=[resolved_page],
                        task=task,
                        original_query=query,
                        confidence=0.85
                    )

        # 2. Sayfa aralığı tespiti
        for pattern in self._compiled_range_patterns:
            match = pattern.search(query_normalized)
            if match:
                start = int(match.group(1))
                end = int(match.group(2))
                if start > end:
                    start, end = end, start
                task = self._detect_task(query_lower)
                log.info(
                    "☰ Librarian [intent]: RANGE tespit → sayfa %d-%d, task=%s, conf=0.95",
                    start, end, task.value
                )
                return PageIntent(
                    pages=list(range(start, end + 1)),
                    page_range=(start, end),
                    task=task,
                    original_query=query,
                    confidence=0.95
                )

        # 3. Tek sayfa tespiti (normalizasyon sonrası)
        pages = []
        for pattern in self._compiled_page_patterns:
            matches = pattern.findall(query_normalized)
            if matches:
                pages.extend([int(m) for m in matches])

        if pages:
            pages = sorted(list(set(pages)))
            task = self._detect_task(query_lower)
            log.info(
                "☰ Librarian [intent]: PAGE tespit → sayfa %s, task=%s, conf=0.90",
                pages, task.value
            )
            return PageIntent(
                pages=pages,
                task=task,
                original_query=query,
                confidence=0.90
            )

        # 4. Sayfa isteği yok
        log.debug("☰ Librarian [intent]: sayfa isteği yok → general_search")
        return PageIntent(
            pages=[],
            task=TaskType.FIND,
            original_query=query,
            confidence=0.0
        )

    # Türkçe→ASCII normalizasyon tablosu
    # Her karakter sıralı eşleşir: ç→c, ğ→g, ı→i, ö→o, ş→s, ü→u
    _TR_NORM_TABLE = str.maketrans("çğıöşü ÇĞİÖŞÜ", "cgiosu CGIOSU")

    @staticmethod
    def _normalize_tr(text: str) -> str:
        """Türkçe karakterleri ASCII karşılıklarına dönüştürür.

        'çevir' → 'cevir', 'özetle' → 'ozetle', 'açıkla' → 'acikla'
        Bu, TASK_PATTERNS'deki ASCII regex'lerin Türkçe sorgularla
        eşleşebilmesi için gereklidir.
        """
        return text.translate(LibrarianMode._TR_NORM_TABLE)

    def _detect_task(self, query_lower: str) -> TaskType:
        """Gorev tipini tespit et — Türkçe karakter normalize edilir."""
        query_norm = self._normalize_tr(query_lower)

        # Dil belirteci varsa TRANSLATE'e zorla
        # (yaz/write çakışmasını engelle: "Türkçe yaz" → TRANSLATE, WRITE değil)
        _LANG_MARKERS = {
            "turkce", "ingilizce", "almanca", "fransizca",
            "arapca", "rusca", "ispanyolca", "italyanca",
            "japonca", "korece", "cince",
        }
        if any(marker in query_norm for marker in _LANG_MARKERS):
            log.debug(
                "☰ Librarian [task]: dil belirteci tespit → TRANSLATE (zorla)"
            )
            return TaskType.TRANSLATE

        task_scores = {task_type: 0 for task_type in TaskType}

        for task_type, patterns in self._compiled_task_patterns.items():
            for pattern in patterns:
                if pattern.search(query_lower) or pattern.search(query_norm):
                    task_scores[task_type] += 1

        max_task = max(task_scores.items(), key=lambda x: x[1])
        if max_task[1] > 0:
            log.debug(
                "☰ Librarian [task]: kazanan=%s (skor=%d, tum skorlar=%s)",
                max_task[0].value, max_task[1],
                {t.value: s for t, s in task_scores.items() if s > 0}
            )
            return max_task[0]

        log.debug("☰ Librarian [task]: eşleşme yok → FIND (varsayılan)")
        return TaskType.FIND

    def fetch_page(self, pdf_text: str, page_num: int, pdf_path: str | None = None) -> str | None:
        """
        PDF metninden belirli bir sayfayi keser.

        Once PyMuPDF ile dogrudan sayfa cekmeyi dener, basarisiz olursa
        metinden kesme yontemini kullanir.
        """
        # Once PyMuPDF ile dogrudan cekmeyi dene
        if self._page_processor and pdf_path:
            page_text = self._page_processor.get_page_text(pdf_path, page_num)
            if page_text:
                log.info("Sayfa %s PyMuPDF ile cekildi", page_num)
                return page_text
            else:
                log.info("Sayfa %s PyMuPDF ile bulunamadi, metin kesme deneniyor", page_num)

        # Metinden kesme yontemi (fallback)
        if len(pdf_text) > 500:
            sample = pdf_text[:500]
            log.debug("PDF format sample (ilk 500 karakter): %s", repr(sample[:200]))

        page_patterns = [
            f"--- Sayfa {page_num} ---",
            f"--- Page {page_num} ---",
            f"\fSayfa {page_num}",
            f"\fPage {page_num}",
            f"=== Sayfa {page_num} ===",
            f"== Sayfa {page_num} ==",
        ]

        for page_header in page_patterns:
            start_idx = pdf_text.find(page_header)
            if start_idx != -1:
                next_page_patterns = [
                    r"--- Sayfa \d+ ---",
                    r"--- Page \d+ ---",
                    r"\fSayfa \d+",
                    r"\fPage \d+",
                    r"=== Sayfa \d+ ===",
                    r"== Sayfa \d+ ==",
                ]

                for next_pattern in next_page_patterns:
                    next_page_pattern = re.compile(next_pattern)
                    remaining_text = pdf_text[start_idx + len(page_header):]
                    next_match = next_page_pattern.search(remaining_text)

                    if next_match:
                        end_idx = start_idx + len(page_header) + next_match.start()
                        page_text = pdf_text[start_idx:end_idx].strip()
                        log.info("Sayfa %s cekildi (format: %s): %s karakter", page_num, page_header, len(page_text))
                        return page_text

                end_idx = len(pdf_text)
                page_text = pdf_text[start_idx:end_idx].strip()
                log.info("Sayfa %s cekildi (format: %s, son sayfa): %s karakter", page_num, page_header, len(page_text))
                return page_text

        log.warning("Sayfa %s hicbir yontemle bulunamadi", page_num)
        return None

    def fetch_pages(self, pdf_text: str, pages: list[int], pdf_path: str | None = None) -> list[str]:
        """Birden fazla sayfayi ceker."""
        results = []
        for page_num in pages:
            page_text = self.fetch_page(pdf_text, page_num, pdf_path)
            results.append(page_text)
        return results

    def fetch_range(self, pdf_text: str, start: int, end: int, pdf_path: str | None = None) -> list[str]:
        """Sayfa araligini ceker."""
        pages = list(range(start, end + 1))
        return self.fetch_pages(pdf_text, pages, pdf_path)

    def create_plan(
        self,
        intent: PageIntent,
        total_pages: int,
        pdf_text: str | None = None,
        pdf_path: str | None = None
    ) -> tuple[LibrarianPlan, str | None]:
        """Kutuphane gorevlisi plani olusturur."""
        # Gorev bazli sistem talimati ve bypass karari
        task_prompt = self.TASK_SYSTEM_PROMPTS.get(intent.task, self.TASK_SYSTEM_PROMPTS[TaskType.FIND])
        bypass = (intent.task == TaskType.WRITE)

        # TRANSLATE gorevinde hedef dile gore prompt'u ozellestir
        if intent.task == TaskType.TRANSLATE:
            task_prompt = self._build_translate_prompt(intent.original_query, task_prompt)

        plan = LibrarianPlan(
            request_type="page_fetch",
            pages=intent.pages,
            page_range=intent.page_range,
            task=intent.task.value,
            original_query=intent.original_query,
            total_pages=total_pages,
            skip_bm25=True,
            system_prompt_override=task_prompt,
            bypass_online_ai=bypass,
        )

        fetched_text = None

        if pdf_text:
            if intent.is_range_request and intent.page_range:
                page_numbers = list(range(intent.page_range[0], intent.page_range[1] + 1))
                pages = self.fetch_range(pdf_text, intent.page_range[0], intent.page_range[1], pdf_path)
                plan.fetched_pages = len([p for p in pages if p])
                fetched_text = "\n\n".join(
                    f"--- Sayfa {number} ---\n" + re.sub(r"^\s*--- Sayfa \d+ ---\s*", "", page).strip()
                    for number, page in zip(page_numbers, pages) if page)
            elif intent.pages:
                pages = self.fetch_pages(pdf_text, intent.pages, pdf_path)
                plan.fetched_pages = len([p for p in pages if p])
                fetched_text = "\n\n".join(
                    f"--- Sayfa {number} ---\n" + re.sub(r"^\s*--- Sayfa \d+ ---\s*", "", page).strip()
                    for number, page in zip(intent.pages, pages) if page)

        log.info(
            "☰ Librarian [plan]: task=%s pages=%s fetched=%d sayfa bypass=%s ctx=%d chars",
            intent.task.value, intent.pages, plan.fetched_pages,
            bypass, len(fetched_text) if fetched_text else 0
        )

        return plan, fetched_text

    def should_use_librarian_mode(self, query: str) -> bool:
        """Bu sorgu kutuphane gorevlisi modu kullanmali mi?"""
        intent = self.detect_intent(query)
        result = intent.is_page_request and intent.confidence >= 0.8
        log.debug(
            "☰ Librarian [gate]: is_page=%s conf=%.2f → aktif=%s",
            intent.is_page_request, intent.confidence, result
        )
        return result


# ============================================================================
# LOCAL PREPROCESSOR (from local_preprocessor.py - full version)
# ============================================================================

MIN_AVAILABLE_RAM_GB = 2.0




# ============================================================================
# SEMANTIC INTENT RESOLVER — FastEmbed embedding ile semantik intent tespiti
# ============================================================================
#
# Statik regex yerine sorguyu önceden tanımlı intent şablonlarına karşı
# semantik benzerlik skorlaması yapar. "Bu belgenin ana fikri nedir?" gibi
# karmaşık sorguları "main_idea" intent'ine eşleyebilir — regex bunu yapamaz.
#
# İşleyiş:
#   1. Her intent şablonu bir referans cümle kümesine sahiptir
#   2. FastEmbed ile hem sorgu hem şablonlar embed edilir
#   3. Cosine similarity ile en yakın intent bulunur
#   4. Eşik üstündeki en yüksek skorlu intent seçilir
#   5. GGUF LLM'e gerek kalmadan semantik anlama sağlar (~50ms)
# ============================================================================

# Intent şablonları — her intent tipi için Türkçe referans cümleler
_INTENT_TEMPLATES: dict[str, list[str]] = {
    # page_fetch — Sayfa bazlı istekler
    "page_fetch": [
        "sayfa 20 yi getir",
        "20. sayfayı göster",
        "sayfa 39 daki içeriği yaz",
        "5. sayfayı bul",
        "sayfa 44 ü oku",
        "3 ve 5 sayfalarını getir",
        "sayfa 10 ile 20 arasını göster",
        "bu sayfanın metnini yaz",
        "ilgili sayfayı aç",
        "o sayfaya git",
    ],
    # page_fetch + write — Tam sayfa yazdırma
    "page_write": [
        "sayfa 20 yi yaz",
        "20. sayfayı olduğu gibi yaz",
        "sayfanın tamamını yaz",
        "metni eksiksiz yazdır",
        "sayfayı bir bütün olarak göster",
        "tam metni yaz",
    ],
    # page_fetch + translate — Çeviri istekleri
    "page_translate": [
        "sayfa 44 ü Türkçe yaz",
        "bu sayfayı İngilizceye çevir",
        "sayfayı Almancaya tercüme et",
        "Türkçe çevirisini yap",
        "bu bölümü Fransızca yaz",
        "bu metni Rusça çevir",
    ],
    # page_fetch + find + single_sentence — Tek cümle seçme
    "page_find_sentence": [
        "sayfa 39 da bir cümle yaz",
        "önemli bir cümle seç",
        "en önemli cümleyi yaz",
        "sayfadaki en dikkat çekici cümleyi bul",
        "bir cümle söyle",
        "bu sayfadan bir cümle al",
    ],
    # summarize — Özet istekleri
    "summarize": [
        "bu belgeyi özetle",
        "sayfanın özetini yaz",
        "kısa özet ver",
        "ana fikri özetle",
        "kısaca özetle",
        "bu bölümün özeti nedir",
        "özetini çıkar",
        "özetle lütfen",
    ],
    # explain — Açıklama istekleri
    "explain": [
        "bu kavramı açıkla",
        "ne demek açıkla",
        "bu konuyu anlat",
        "nedir açıkla",
        "bu terimi açıkla",
        "ne anlama geliyor",
        "bu bölümü açıkla",
    ],
    # general_search — Genel soru
    "general_search": [
        "bu belgede ana tema ne",
        "belgenin ana fikri nedir",
        "hakkında ne diyor",
        "bu konuda ne var",
        "belgede bahsedilen konular neler",
        "hangi konular işleniyor",
        "belgenin odak noktası ne",
        "ne hakkında",
    ],
    # extract — Veri çıkarma
    "extract": [
        "verileri çıkar",
        "listele",
        "tabloyu çıkar",
        "rakamları ver",
        "istatistikleri al",
        "önemli noktaları listele",
    ],
}

# Lazy-loaded semantic resolver instance
_semantic_resolver_instance: 'SemanticIntentResolver' | None = None
_semantic_resolver_lock = threading.Lock()


class SemanticIntentResolver:
    """
    FastEmbed embedding tabanlı semantik intent çözümleyici.

    Statik regex'in yakalayamadığı karmaşık/nöanslı Türkçe sorguları
    önceden tanımlı intent şablonlarına karşı semantik benzerlik ile eşler.

    Örnekler (regex'in başaramadığı, bu sınıfın başardığı):
      "Bu belgenin can alıcı noktası nedir?" → page_find_sentence (0.87)
      "Bu sayfayı sadeleştir" → summarize (0.82)
      "Bu konuyu bana izah et" → explain (0.79)
      "Bu kısımda hangi veriler var?" → extract (0.76)

    Performans: ~50-150ms (ilk çağrıda model yükleme ~2-5s, sonraki çağrılar hızlı)
    """

    # Benzerlik eşiği — bu altındaki sonuçlar güvenilmez
    SIMILARITY_THRESHOLD = 0.55

    def __init__(self):
        self._model: Any | None = None
        self._template_embeddings: Any | None = None  # numpy array
        self._template_labels: list[tuple[str, float]] = []  # (intent_type, weight)
        self._loaded = False

    def _ensure_loaded(self) -> bool:
        """FastEmbed modelini ve şablon embed'lerini lazy yükle."""
        if self._loaded:
            return True

        if not FASTEMBED_AVAILABLE or not NUMPY_AVAILABLE:
            log.debug("SemanticIntentResolver: FastEmbed veya numpy mevcut değil")
            return False

        try:
            # Model yükleme (FastEmbed otomatik cache kullanır); thread sayısı
            # PDFCHAT_EMBEDDING_THREADS env'sinden gelir (varsayılan 2).
            model_name = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
            from pdfchat_models import fastembed_kwargs
            self._model = TextEmbedding(**fastembed_kwargs(model_name))

            # Tüm şablon cümlelerini embed et
            all_sentences = []
            all_labels = []
            for intent_type, sentences in _INTENT_TEMPLATES.items():
                for sentence in sentences:
                    all_sentences.append(sentence)
                    # Intent'in özgüllüğüne göre ağırlık ver
                    # Daha spesifik intent'ler (page_write, page_translate) daha yüksek ağırlık
                    specificity = 1.0
                    if "_" in intent_type and intent_type != "page_fetch":
                        specificity = 1.2  # "page_write", "page_translate" vb.
                    all_labels.append((intent_type, specificity))

            # Embed tüm şablonlar (tek seferde, batch)
            embeddings = list(self._model.embed(all_sentences))
            self._template_embeddings = np.array(embeddings)
            self._template_labels = all_labels
            self._loaded = True

            log.info(
                f"SemanticIntentResolver: {len(all_sentences)} şablon embed edildi "
                f"({len(set(l[0] for l in all_labels))} intent tipi)"
            )
            return True

        except Exception as e:
            log.warning("SemanticIntentResolver yükleme hatası: %s", e, exc_info=True)  # aday-66: traceback-koru
            return False

    def resolve(self, query: str, top_k: int = 3) -> list[tuple[str, float]]:
        """
        Sorguyu en yakın intent şablonlarına göre çözümle.

        Args:
            query: Kullanıcı sorgusu
            top_k: En çok döndürülecek intent sayısı

        Returns:
            [(intent_type, similarity_score), ...] — benzerlik skoruna göre azalan
            Boş liste = eşik altında veya model yüklenemedi
        """
        if not self._ensure_loaded():
            return []
        if self._model is None:
            # release_model() ile boşta bırakıldı; yalnızca modeli geri yükle —
            # şablon vektörleri korunur, yeniden embed edilmez.
            try:
                from pdfchat_models import MODEL_NAME as _resolver_model_name, fastembed_kwargs
                self._model = TextEmbedding(**fastembed_kwargs(_resolver_model_name))
            except Exception as e:
                log.warning("SemanticIntentResolver model geri yüklenemedi: %s", e, exc_info=True)  # aday-66: traceback-koru
                return []

        try:
            # Sorguyu embed et
            query_emb = np.array(list(self._model.embed([query])))[0]

            # Cosine similarity hesapla
            norms = np.linalg.norm(self._template_embeddings, axis=1)
            query_norm = np.linalg.norm(query_emb)
            if query_norm == 0:
                return []

            similarities = np.dot(self._template_embeddings, query_emb) / (norms * query_norm)

            # Ağırlıkları uygula (daha spesifik intent'ler öncelikli)
            # NOT: Ağırlık sonrası skor 1.0'ı geçebilir, clamp uygula
            weighted_scores = np.array([
                min(sim * label[1], 1.0)  # specificity ağırlığı, max 1.0
                for sim, label in zip(similarities, self._template_labels)
            ])

            # Intent bazında en yüksek skoru bul
            intent_scores: dict[str, float] = {}
            for idx, (intent_type, _) in enumerate(self._template_labels):
                score = float(weighted_scores[idx])
                # Ek güvenlik: skor asla 1.0'ı geçmemeli
                score = min(score, 1.0)
                if intent_type not in intent_scores or score > intent_scores[intent_type]:
                    intent_scores[intent_type] = score

            # Sırala ve eşik uygula
            sorted_intents = sorted(intent_scores.items(), key=lambda x: x[1], reverse=True)
            # Benzerlik, sayfa isteğine kanıt değildir: "merhaba" gibi kısa
            # sorgular da page_write şablonuna yakın çıkabilir. Sayfa sözcüğü
            # veya yaygın numaralı kısaltma yoksa sayfa intent'lerini atla;
            # FastEmbed diğer intent'lerde normal çalışmaya devam eder.
            has_page_cue = bool(re.search(r"\b(?:sayfa\w*|page\w*|(?:s|sf)\.\s*\d+)", query, re.IGNORECASE))
            result = [(intent, score) for intent, score in sorted_intents
                      if score >= self.SIMILARITY_THRESHOLD and
                      (has_page_cue or not (intent == "page_fetch" or intent.startswith("page_")))]

            if result:
                log.info(
                    "◐ SemanticIntent: query=\"%s\" → %s (top-1=%.2f)",
                    query[:60], [(i, f"{s:.2f}") for i, s in result[:top_k]], result[0][1]
                )

            return result[:top_k]

        except Exception as e:
            log.warning("SemanticIntentResolver.resolve hatası: %s", e, exc_info=True)  # aday-66: traceback-koru
            return []

    @property
    def is_available(self) -> bool:
        """Resolver kullanılabilir mi?"""
        return self._loaded or (FASTEMBED_AVAILABLE and NUMPY_AVAILABLE)

    def release_model(self) -> None:
        """Boşta kalındığında ONNX oturumunu bırak; şablon vektörleri korunur.

        Sonraki resolve() çağrısı modeli lazy yeniden yükler; şablonlar
        yeniden embed edilmez (~2-5 sn tek seferlik maliyet).
        """
        self._model = None


def release_resolver_model() -> None:
    """SemanticIntentResolver'ın ONNX oturumunu varsa bırak (idle unload)."""
    instance = _semantic_resolver_instance
    if instance is not None and instance._model is not None:
        instance.release_model()


# Global resolver erişimi (singleton pattern)
def get_semantic_resolver() -> SemanticIntentResolver | None:
    """Thread-safe global SemanticIntentResolver instance."""
    global _semantic_resolver_instance
    if _semantic_resolver_instance is not None and _semantic_resolver_instance._loaded:
        return _semantic_resolver_instance

    with _semantic_resolver_lock:
        if _semantic_resolver_instance is None:
            _semantic_resolver_instance = SemanticIntentResolver()
        if _semantic_resolver_instance._ensure_loaded():
            return _semantic_resolver_instance

    return None


# ============================================================================
# FUZZY KEYWORD MATCHER — Türkçe morfolojik esnek eşleştirme
# ============================================================================
#
# Regex'in katı eşleşme sorunun çözer:
#   "sadeleştir" → SUMMARIZE (regex ✕, fuzzy ✓)
#   "izah et" → EXPLAIN (regex ✕, fuzzy ✓)
#   "aktar" → EXTRACT (regex ✕, fuzzy ✓)
#
# Yöntem: Türkçe kök (lemma) çıkarma + levenshtein mesafesi
# ============================================================================

class FuzzyKeywordMatcher:
    """
    Türkçe morfolojik analiz ile esnek anahtar kelime eşleştirme.

    1. Zeyrek morfolojik çözümleyici ile kelime kökünü bul
    2. Kök + 2 harf varyasyonları dene (levenshtein ≤ 2)
    3. Türkçe ek tablosu ile olası çekimli formları üret
    """

    # Türkçe yaygın ekler — kök + ek kombinasyonları dene
    _SUFFIXES = [
        "", "le", "la", "ştir", "ştur", "dır", "dir",
        "mek", "mak", "yor", "du", "dı", "tü", "tı",
        "miş", "mış", "se", "sa", "sin", "sın",
        "ler", "lar", "i", "ı", "u", "ü",
        "e", "a", "de", "da", "den", "dan",
        "ince", "ınca", "erek", "arak",
    ]

    # Görev → kök kelimeler eşlemesi
    _TASK_ROOTS: dict[str, list[str]] = {
        "summarize": ["özet", "kıs", "topla", "sade", "öz"],
        "translate": ["çevir", "tercüme", "aktar", "dil"],
        "explain": ["açıkla", "anlat", "izah", "tavsiye", "belirt"],
        "find": ["bul", "seç", "ara", "getir", "göster", "yaz"],
        "extract": ["çık", "al", "listele", "veri", "çek"],
        "write": ["yaz", "dök", "aktar"],
    }

    @staticmethod
    def _levenshtein(s1: str, s2: str) -> int:
        """İki string arasındaki Levenshtein mesafesi.

        rapidfuzz yüklüyse C-optimized versiyonunu kullanır (5-10x hızlı).
        Yüklü değilse saf Python fallback'e döner.
        """
        if RAPIDFUZZ_AVAILABLE:
            return _rf_levenshtein.distance(s1, s2)

        # Saf Python fallback
        if len(s1) < len(s2):
            return FuzzyKeywordMatcher._levenshtein(s2, s1)
        if len(s2) == 0:
            return len(s1)

        previous_row = range(len(s2) + 1)
        for i, c1 in enumerate(s1):
            current_row = [i + 1]
            for j, c2 in enumerate(s2):
                insertions = previous_row[j + 1] + 1
                deletions = current_row[j] + 1
                substitutions = previous_row[j] + (c1 != c2)
                current_row.append(min(insertions, deletions, substitutions))
            previous_row = current_row

        return previous_row[-1]

    def match_task(self, query: str) -> tuple[str, float] | None:
        """
        Sorgudan fuzzy eşleştirme ile görev tipini tespit et.

        Returns:
            (task_type, confidence) veya None
        """
        query_lower = tr_lower(query)
        # Türkçe normalize — A2.5 fix: "cgisou" swap düzeltildi → "cgiosu"
        # (eskiden ö→s, ş→o hatası vardı; artık ö→o, ş→s doğru)
        norm_table = str.maketrans("çğıöşü ÇĞİÖŞÜ", "cgiosu CGIOSU")
        query_norm = query_lower.translate(norm_table)

        # Kelime kelime dene
        words = re.findall(r'\b\w+\b', query_norm)

        best_match = None
        best_score = 0.0

        for task, roots in self._TASK_ROOTS.items():
            for root in roots:
                root_norm = root.translate(norm_table)
                for word in words:
                    # Tam eşleşme
                    if word == root_norm or word.startswith(root_norm):
                        score = 0.95
                        if score > best_score:
                            best_match = task
                            best_score = score

                    # Ek + kök dene
                    for suffix in self._SUFFIXES:
                        candidate = root_norm + suffix
                        if word == candidate:
                            score = 0.90
                            if score > best_score:
                                best_match = task
                                best_score = score

                    # Levenshtein mesafesi ≤ 2
                    dist = self._levenshtein(word, root_norm)
                    if dist <= 2 and len(word) >= 3:
                        score = max(0.5, 0.85 - dist * 0.15)
                        if score > best_score:
                            best_match = task
                            best_score = score

        if best_match and best_score >= 0.5:
            log.debug(
                "⊙ FuzzyKeyword: query=\"%s\" → task=%s conf=%.2f",
                query[:60], best_match, best_score
            )
            return (best_match, best_score)

        return None

    # ── FuzzyKeywordMatcherFast uyumlu API (Patch 04 bridge) ──

    def find_matches(
        self, query: str, candidates: list, threshold: float = 60.0, limit: int = 10
    ) -> list:
        """
        Genel string listesinde fuzzy arama — FuzzyKeywordMatcherFast API'siyle uyumlu.
        Levenshtein tabanlı; rapidfuzz varsa hızlandırılır.
        """
        if not candidates:
            return []
        # A2.5 fix: "cgisou" swap düzeltildi → "cgiosu" + tr_lower kullanımı
        norm_table = str.maketrans("çğıöşü ÇĞİÖŞÜ", "cgiosu CGIOSU")
        q = tr_lower(query).translate(norm_table)
        results = []
        for cand in candidates:
            c = tr_lower(cand).translate(norm_table)
            dist = self._levenshtein(q, c)
            max_len = max(len(q), len(c), 1)
            score = (1.0 - dist / max_len) * 100
            if score >= threshold:
                results.append((cand, score))
        results.sort(key=lambda x: x[1], reverse=True)
        return results[:limit]

    def best_match(self, query: str, candidates: list) -> "tuple | None":
        """En iyi eşleşmeyi döner, yoksa None."""
        results = self.find_matches(query, candidates, limit=1)
        return results[0] if results else None

    def score(self, s1: str, s2: str) -> float:
        """İki string arasındaki ham benzerlik skoru (0-100)."""
        dist = self._levenshtein(s1.lower(), s2.lower())
        max_len = max(len(s1), len(s2), 1)
        return (1.0 - dist / max_len) * 100


# ============================================================================
# INTENT TOML PARSER — Yerel AI ile sorgu analizini yapılandırılmış TOML'e dönüştürme
# ============================================================================
#
# Mimari: Kullanıcı sorgusu → Yerel AI / Regex → TOML ara formatı → Downstream işleyiciler
#
# Örnek sorgular ve TOML çıktıları:
#   "sayfa 20 yi yaz" → [request] type="page_fetch", pages=[20], task="write"
#   "sayfa 39 da bir cümle yaz" → [request] type="page_fetch", pages=[39], task="find", constraint="single_sentence"
#   "sayfa 44 ü Türkçe yaz" → [request] type="page_fetch", pages=[44], task="translate", target_language="tr"
#   "3. ve 5. sayfaları özetle" → [request] type="page_fetch", pages=[3,5], task="summarize"
#   "Bu belgede ana tema ne?" → [request] type="general_search"
#
# TOML ara formatı sayesinde:
#   1. Yerel AI veya regex'in çözümlediği intent bilgisi standart bir formatta saklanır
#   2. Downstream işleyiciler (online AI, kütüphaneci, worker vb.) sadece TOML'i okur
#   3. Debug ve loglama için insan-okunabilir ara çıktı üretilir
#   4. Gelecekte yeni görev tipleri eklendiğinde sadece TOML şeması genişletilir
# ============================================================================

try:
    import tomllib as _tomllib_intent
except ImportError:
    try:
        import tomli as _tomllib_intent  # type: ignore[no-redef]
    except ImportError:
        _tomllib_intent = None  # type: ignore[assignment]

try:
    import tomli_w as _tomli_w_intent
except ImportError:
    _tomli_w_intent = None


@dataclass
class IntentTOMLResult:
    """Intent TOML parse sonucu — hem TOML string hem de yapılandırılmış Python dict içerir."""

    toml_str: str                # TOML formatında serialized string
    parsed: dict[str, Any]       # tomllib ile parse edilmiş dict
    source: str                  # "llm" | "regex" | "librarian" — hangi yöntemle üretildi
    confidence: float = 0.5      # Güven skoru
    raw_query: str = ""          # Orijinal kullanıcı sorgusu

    @property
    def request_type(self) -> str:
        """İstek tipi: page_fetch, general_search, summarize, etc."""
        return self.parsed.get("request", {}).get("type", "general_search")

    @property
    def pages(self) -> list[int]:
        """İstenen sayfa numaraları."""
        return self.parsed.get("request", {}).get("pages", [])

    @property
    def task(self) -> str:
        """Görev tipi: find, write, summarize, translate, explain, extract."""
        return self.parsed.get("request", {}).get("task", "find")

    @property
    def target_language(self) -> str:
        """Çeviri hedef dili (varsa)."""
        return self.parsed.get("request", {}).get("target_language", "")

    @property
    def constraint(self) -> str:
        """Ek kısıtlama: single_sentence, key_points, etc."""
        return self.parsed.get("request", {}).get("constraint", "")

    @property
    def is_page_request(self) -> bool:
        return self.request_type == "page_fetch"

    @property
    def bypass_online_ai(self) -> bool:
        """Online AI'a gitmeye gerek var mı? (task=write → doğrudan sayfa göster)"""
        return self.task == "write" and self.is_page_request


class IntentTOMLParser:
    """
    Kullanıcı sorgusunu yapılandırılmış TOML ara formatına dönüştürür.

    İşleyiş:
      1. LibrarianMode.detect_intent() ile sayfa bazlı intent tespiti
      2. LocalPreprocessor ile LLM/regex analizi
      3. Her iki kaynağın sonuçlarını birleştirip TOML'e serialize eder
      4. Downstream işleyiciler sadece IntentTOMLResult'ı okuyarak
         sayfa numarası, görev tipi, hedef dil gibi bilgileri alır

    TOML Şeması:
      [request]
      type = "page_fetch" | "general_search" | "summarize"
      pages = [20]
      page_range = [3, 7]       # opsiyonel
      task = "find" | "write" | "summarize" | "translate" | "explain" | "extract"
      target_language = "tr"    # translate görevinde
      constraint = "single_sentence"  # "bir cümle yaz", "önemli cümle" gibi
      original_query = "sayfa 20 yi yaz"

      [meta]
      source = "regex" | "llm" | "librarian"
      confidence = 0.9
      timestamp = "2025-01-01T12:00:00"
    """

    # DİL ADI → ISO KOD eşlemesi
    LANGUAGE_MAP = {
        "türkçe": "tr", "turkce": "tr", "turkish": "tr",
        "ingilizce": "en", "english": "en",
        "almanca": "de", "german": "de",
        "fransızca": "fr", "fransizca": "fr", "french": "fr",
        "rusça": "ru", "rusca": "ru", "russian": "ru",
        "arapça": "ar", "arapca": "ar", "arabic": "ar",
        "ispanyolca": "es", "spanish": "es",
        "italyanca": "it", "italian": "it",
        "çince": "zh", "cince": "zh", "chinese": "zh",
        "japonca": "ja", "japanese": "ja",
        "korece": "ko", "korean": "ko",
    }

    # KISITLAMA KALIPLARI — "bir cümle yaz", "önemli cümle", "kısa özet" gibi
    # Türkçe + İngilizce patternler
    CONSTRAINT_PATTERNS = [
        # ── Tek cümle ──
        (r"(?:önemli\s+)?bir\s+cümle\s+(?:ile|olarak)?\s*(?:yaz| açıkla| anlat| söyle| ver)", "single_sentence"),
        (r"(?:önemli\s+)?bir\s+cumle\s+(?:ile|olarak)?\s*(?:yaz| acikla| anlat| soyle| ver)", "single_sentence"),
        (r"cümle\s+seç", "single_sentence"),
        (r"cumle\s+sec", "single_sentence"),
        (r"önemli\s+cümle", "single_sentence"),
        (r"onemli\s+cumle", "single_sentence"),
        (r"en\s+önemli\s+cümle", "single_sentence"),
        (r"en\s+onemli\s+cumle", "single_sentence"),
        (r"tek\s+cümle", "single_sentence"),
        (r"one\s+(?:important\s+)?sentence", "single_sentence"),
        (r"write\s+one\s+sentence", "single_sentence"),
        (r"pick\s+(?:the\s+)?(?:important\s+)?sentence", "single_sentence"),
        # ── Kısa özet ──
        (r"kısa\s+özet", "brief_summary"),
        (r"kisa\s+ozet", "brief_summary"),
        (r"özet\s+geç", "brief_summary"),
        (r"kısaca", "brief_summary"),
        (r"brief\s+summary", "brief_summary"),
        (r"in\s+short", "brief_summary"),
        (r"summarize\s+briefly", "brief_summary"),
        # ── Ana fikir ──
        (r"ana\s+fikir", "main_idea"),
        (r"ana\s+tema", "main_idea"),
        (r"main\s+idea", "main_idea"),
        (r"key\s+point", "main_idea"),
        (r"core\s+(?:idea|theme|message)", "main_idea"),
        # ── Madde listesi ──
        (r"madde\s+madde", "bullet_points"),
        (r"maddeler\s+halinde", "bullet_points"),
        (r"list\s+(?:the\s+)?(?:key\s+)?points", "bullet_points"),
        (r"bullet\s+points", "bullet_points"),
        (r"in\s+bullets", "bullet_points"),
        # ── N madde ──
        (r"3\s+madde", "n_points"),
        (r"5\s+madde", "n_points"),
        (r"üç\s+madde", "n_points"),
        (r"beş\s+madde", "n_points"),
        (r"top\s+(\d+)\s+points?", "n_points"),
        (r"(\d+)\s+key\s+points?", "n_points"),
        # ── Detaylı ──
        (r"detaylı", "detailed"),
        (r"ayrıntılı", "detailed"),
        (r"in\s+detail", "detailed"),
        (r"detailed\s+(?:explanation|analysis)", "detailed"),
    ]

    def __init__(self):
        self._compiled_constraints = [
            (re.compile(p, re.IGNORECASE), c) for p, c in self.CONSTRAINT_PATTERNS
        ]

    def parse(
        self,
        query: str,
        librarian_intent: 'PageIntent' | None = None,
        preprocessor_analysis: dict[str, Any] | None = None,
        source: str = "regex",
    ) -> IntentTOMLResult:
        """
        Kullanıcı sorgusunu analiz edip TOML ara formatına dönüştür.

        Öncelik sırası (3 katmanlı hibrit):
          1. LibrarianMode sonucu (sayfa numarası + görev tipi — en güvenilir)
          2. LocalPreprocessor sonucu (LLM veya regex)
          3. SemanticIntentResolver (FastEmbed — GGUF devre dışıysa en güçlü)
          4. FuzzyKeywordMatcher (Türkçe morfolojik esnek eşleştirme)
          5. Kendi regex analizi (son çare fallback)

        Args:
            query: Orijinal kullanıcı sorgusu
            librarian_intent: LibrarianMode.detect_intent() sonucu (varsa)
            preprocessor_analysis: LocalPreprocessor.analyze_query() sonucu (varsa)
            source: "llm" | "regex" | "librarian" | "semantic" | "fuzzy" — ana kaynak

        Returns:
            IntentTOMLResult — TOML string + parsed dict + meta bilgileri
        """
        # ── 1. Veri kaynaklarını birleştir ──
        request_type = "general_search"
        pages: list[int] = []
        page_range: tuple[int, int] | None = None
        task = "find"
        target_language = ""
        constraint = ""
        confidence = 0.5

        # LibrarianMode sonucu en yüksek öncelik (sayfa tespiti en güvenilir)
        if librarian_intent and librarian_intent.is_page_request and librarian_intent.confidence >= 0.8:
            request_type = "page_fetch"
            pages = librarian_intent.pages
            page_range = librarian_intent.page_range
            task = librarian_intent.task.value
            confidence = librarian_intent.confidence
            source = "librarian"
        # LocalPreprocessor sonucu
        elif preprocessor_analysis:
            request_type = preprocessor_analysis.get("intent", "general_search")
            if request_type == "page_fetch":
                pages = preprocessor_analysis.get("pages", [])
            task = preprocessor_analysis.get("task", "find")
            confidence = preprocessor_analysis.get("confidence", 0.5)
            # LLM/regex'ten gelen constraint ve hedef dil
            if preprocessor_analysis.get("constraint"):
                constraint = preprocessor_analysis["constraint"]
            if preprocessor_analysis.get("target_language"):
                target_language = preprocessor_analysis["target_language"]

        # ── 2. Semantik intent çözümleme (FastEmbed) ──
        # Librarian + preprocessor yetersizse semantik çözümleyici dene
        if confidence < 0.7 or request_type == "general_search":
            try:
                resolver = get_semantic_resolver()
                if resolver:
                    semantic_results = resolver.resolve(query, top_k=3)
                    if semantic_results:
                        top_intent, top_score = semantic_results[0]
                        # Semantik sonuç güvenilirse uygula
                        if top_score > confidence:
                            # Compound intent'leri parse et: "page_write" → type=page_fetch, task=write
                            if "_" in top_intent and top_intent != "general_search":
                                parts = top_intent.split("_", 1)
                                if parts[0] == "page":
                                    request_type = "page_fetch"
                                    sub_task = parts[1] if len(parts) > 1 else "find"
                                    # page_find_sentence → task=find, constraint=single_sentence
                                    if sub_task == "find" and "sentence" in top_intent:
                                        task = "find"
                                        constraint = "single_sentence"
                                    elif sub_task in ("write", "summarize", "translate", "explain", "extract"):
                                        task = sub_task
                                    else:
                                        task = "find"
                                else:
                                    request_type = top_intent
                            else:
                                request_type = top_intent
                            confidence = top_score
                            source = "semantic"
                            log.info(
                                "▣ IntentTOML: Semantik düzeltme → type=%s task=%s conf=%.2f",
                                request_type, task, confidence
                            )
            except (KeyError, AttributeError, ValueError) as e:
                log.warning("SemanticIntentResolver entegrasyon hatası: %s", e)

        # ── 3. Fuzzy keyword eşleştirme (Türkçe morfolojik) ──
        # Task hâlâ belirsizse (find varsayılanı) fuzzy dene
        if task == "find" and confidence < 0.8:
            try:
                fuzzy = FuzzyKeywordMatcher()
                fuzzy_result = fuzzy.match_task(query)
                if fuzzy_result:
                    fuzzy_task, fuzzy_conf = fuzzy_result
                    if fuzzy_conf > confidence:
                        task = fuzzy_task
                        confidence = fuzzy_conf
                        if source == "regex":
                            source = "fuzzy"
                        log.debug(
                            "▣ IntentTOML: Fuzzy düzeltme → task=%s conf=%.2f",
                            task, confidence
                        )
            except (KeyError, AttributeError, ValueError) as e:
                log.warning("FuzzyKeywordMatcher entegrasyon hatası: %s", e)

        # ── 4. Hedef dil tespiti ──
        target_language = self._detect_language(query, task)

        # ── 5. Kısıtlama tespiti ──
        constraint = self._detect_constraint(query) if not constraint else constraint

        # ── 6. Görev düzeltmeleri ──
        # "Türkçe yaz" → write değil translate
        if target_language and task == "write":
            task = "translate"

        # "bir cümle yaz" → write değil find
        if constraint == "single_sentence" and task == "write":
            task = "find"

        # ── 7. TOML oluştur ──
        toml_data = {
            "request": {
                "type": request_type,
                "task": task,
                "original_query": query,
            },
            "meta": {
                "source": source,
                "confidence": round(confidence, 2),
                "timestamp": datetime.now().isoformat(),
            },
        }

        if pages:
            toml_data["request"]["pages"] = pages
        if page_range:
            toml_data["request"]["page_range"] = list(page_range)
        if target_language:
            toml_data["request"]["target_language"] = target_language
        if constraint:
            toml_data["request"]["constraint"] = constraint

        # TOML string serialize
        toml_str = self._serialize_toml(toml_data)

        # Parse edilen dict (doğrulama için)
        parsed = self._safe_parse_toml(toml_str)
        if parsed is None:
            parsed = toml_data  # fallback: ham dict

        log.info(
            "▣ IntentTOML: type=%s task=%s pages=%s lang=%s constraint=%s "
            "conf=%.2f source=%s query=\"%s\"",
            request_type, task, pages, target_language or "—",
            constraint or "—", confidence, source, query[:60]
        )

        return IntentTOMLResult(
            toml_str=toml_str,
            parsed=parsed,
            source=source,
            confidence=confidence,
            raw_query=query,
        )

    def _detect_language(self, query: str, task: str) -> str:
        """Sorgudan hedef dili tespit et — tam kelime eşleşmesi ile.

        'İngilizceye çevir' → 'en' (İngilizce hedef)
        'Türkçe yaz' → 'tr' (Türkçe hedef)
        Sadece substring eşleşmesi YETERLİ DEĞİL — 'turkceye' içinde 'turkce' bulunur
        ama hedef İngilizce olabilir. Bu yüzden dil adından sonra ek kontrolü yapılır.
        """
        query_lower = query.lower()
        # KRİTİK: Python'da 'İ'.lower() → 'i̇' (U+0069+U+0307) olur
        # Bu yüzden "İngilizce" → "i̇ngilizce" olur ve "ingilizce" bulunamaz
        # Combining dot above'ı temizle
        query_lower = query_lower.replace('\u0307', '')  # combining dot above → kaldır
        # Türkçe normalize
        query_norm = query_lower.replace('ö', 'o').replace('ç', 'c').replace('ş', 's').replace('ğ', 'g').replace('ü', 'u').replace('ı', 'i')

        # Hedef dil tespiti — "İngilizceye çevir", "Almanca yaz" gibi kalıplar
        # Önce spesifik hedef dilleri kontrol et (Türkçe son)
        # Sıralama önemli: İngilizce, Almanca vb. önce Türkçe'den
        for lang_name, iso_code in self.LANGUAGE_MAP.items():
            if iso_code == "tr":
                continue  # Türkçe'yi son kontrol edeceğiz
            # Tam kelime veya ek ile eşleşme: "ingilizce" ∈ "ingilizceye"
            if lang_name in query_lower or lang_name in query_norm:
                return iso_code

        # Türkçe hedef — sadece diğer diller bulunamadığında
        if "türkçe" in query_lower or "turkce" in query_norm or "turkish" in query_lower:
            return "tr"

        # Zaten translate görevi ise ama dil bulunamadıysa "tr" varsayalım
        if task == "translate":
            return "tr"

        return ""

    def _detect_constraint(self, query: str) -> str:
        """Sorgudan kısıtlamayı tespit et: single_sentence, brief_summary, vb."""
        for pattern, constraint_type in self._compiled_constraints:
            if pattern.search(query):
                return constraint_type
        return ""

    def _serialize_toml(self, data: dict[str, Any]) -> str:
        """Dict'i TOML string'e dönüştür."""
        if _tomli_w_intent:
            try:
                return _tomli_w_intent.dumps(data)
            except (OSError, ValueError, tomllib.TOMLDecodeError) as e:
                log.warning("tomli_w serialize hatası: %s → manuel serialize", e)

        # Manuel TOML serialize (fallback)
        return self._manual_toml_serialize(data)

    def _manual_toml_serialize(self, data: dict[str, Any], _depth: int = 0) -> str:
        """tomli_w yoksa veya hata verirse manuel TOML üretimi."""
        lines = []

        for key, value in data.items():
            if isinstance(value, dict):
                # Alt tablo — TOML [section] formatı
                lines.append(f"[{key}]")
                for sub_key, sub_value in value.items():
                    lines.append(f"{sub_key} = {self._toml_value(sub_value)}")
                lines.append("")  # Bölümler arası boşluk
            else:
                lines.append(f"{key} = {self._toml_value(value)}")

        return "\n".join(lines)

    @staticmethod
    def _toml_value(value: Any) -> str:
        """Python değerini TOML değerine dönüştür."""
        if isinstance(value, str):
            # Çift tırnak içinde escape
            escaped = value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
            return f'"{escaped}"'
        elif isinstance(value, bool):
            return "true" if value else "false"
        elif isinstance(value, int):
            return str(value)
        elif isinstance(value, float):
            return str(value)
        elif isinstance(value, list):
            items = ", ".join(IntentTOMLParser._toml_value(v) for v in value)
            return f"[{items}]"
        elif value is None:
            return '""'
        else:
            return f'"{str(value)}"'

    def _safe_parse_toml(self, toml_str: str) -> dict[str, Any] | None:
        """Üretilen TOML'i parse edip doğrula."""
        if _tomllib_intent is None:
            return None
        try:
            return _tomllib_intent.loads(toml_str)
        except (json.JSONDecodeError, ValueError) as e:
            log.warning("TOML parse doğrulama hatası: %s", e)
            return None

    @staticmethod
    def read_toml(toml_str: str) -> dict[str, Any] | None:
        """
        Dışarıdan TOML string okuyup parse et.
        Downstream işleyiciler bu metodla TOML'i okuyabilir.

        Args:
            toml_str: TOML formatında string

        Returns:
            Parse edilmiş dict veya None (hata durumunda)
        """
        parser_lib = _tomllib_intent
        if parser_lib is None:
            log.warning("TOML parser mevcut değil — tomllib/tomli yüklenemedi")
            return None
        try:
            return parser_lib.loads(toml_str)
        except (json.JSONDecodeError, ValueError) as e:
            log.warning("TOML okuma hatası: %s", e)
            return None

    @staticmethod
    def extract_field(toml_str: str, *field_path: str) -> Any:
        """
        TOML string'den belirli bir alanı çekip al.

        Örnek:
            IntentTOMLParser.extract_field(toml_str, "request", "pages")
            → [20]

            IntentTOMLParser.extract_field(toml_str, "request", "task")
            → "write"

            IntentTOMLParser.extract_field(toml_str, "meta", "source")
            → "regex"

        Args:
            toml_str: TOML formatında string
            *field_path: Alan yolu (ör: "request", "pages")

        Returns:
            İstenen alan değeri veya None
        """
        parsed = IntentTOMLParser.read_toml(toml_str)
        if parsed is None:
            return None

        current = parsed
        # Aday 22 (F402): döngü değişkeni dataclasses 'field' import'unu
        # gölgeliyordu; bakımda çakışma tuzağı — 'adim' diye adlandırıldı.
        for adim in field_path:
            if isinstance(current, dict) and adim in current:
                current = current[adim]
            else:
                return None
        return current


@dataclass
class PreprocessingResult:
    """Onislem sonucu."""
    enhanced_prompt: str
    intent_type: str
    confidence: float
    metadata: dict[str, Any]
    intent_toml: IntentTOMLResult | None = None  # TOML ara formatı (opsiyonel)

    @property
    def is_page_request(self) -> bool:
        return self.intent_type == "page_fetch"


# ============================================================================
# CASCADE INTENT ROUTER — 3 Seçenekli Katmanlı Intent Sınıflandırma
# ============================================================================
#
# GGUF modellerinin boyut/yetenek trade-off sorununa çözüm olarak
# 3 hafif katmanlı intent sınıflandırma sistemi:
#
#   Katman 1 — Gelişmiş Regex: Hızlı, kesin, sıfır bağımlılık (~0.1ms)
#   Katman 2 — TF-IDF Cosine Similarity: Nöanslı eşleştirme, numpy gerekli (~5-15ms)
#   Katman 3 — FastEmbed Semantic: En güçlü semantik anlayış (~50-150ms)
#
# Her katman bir güven eşiğine sahiptir. Eşik altında kalırsa bir sonraki
# katmana geçilir. Bu sayede basit sorgular için pahalı modeller tetiklenmez,
# karmaşık sorgular için ise yedek katmanlar devreye girer.
#
# Kaynak kullanımı:
#   Katman 1: 0 MB RAM, 0 disk
#   Katman 2: ~5 MB RAM (TF-IDF matrisi), numpy gerekli
#   Katman 3: ~120 MB RAM (FastEmbed model), ~470 MB disk (model cache)
# ============================================================================


class QueryClassification(TypedDict, total=False):
    """CascadeIntentRouter'ın classify_regex/classify_tfidf/classify_semantic/
    classify/analyze_query/_fallback_analysis vb. metotlarının ortak dönüş
    şeması. Önceden her biri ayrı ayrı dict[str, Any] dönüyordu — aynı
    şemayı paylaştıkları hiçbir yerde açıkça yazılı değildi.

    total=False: her katman (regex/tfidf/semantic/llm) kendi alt kümesini
    doldurur — örn. classify_tfidf "pages"/"constraint" döndürmez, sadece
    classify_regex döndürür. Bu, runtime davranışını DEĞİŞTİRMEZ.
    """
    intent: str
    task: str
    confidence: float
    source: str
    pages: list[int]
    constraint: str
    target_language: str
    cascade_log: list[str]


class CascadeIntentRouter:
    """
    Katmanlı intent sınıflandırıcı — GGUF olmadan akıllı routing.

    3 katman sırasıyla denenir; yeterli güven skoru elde edilince durur:

    1. Gelişmiş Regex (hızlı, kesin) → confidence ≥ 0.80
    2. TF-IDF + Cosine Similarity (nöanslı) → confidence ≥ 0.60
    3. FastEmbed Semantic (en güçlü) → her durumda son çare

    Kullanım:
        router = CascadeIntentRouter()
        result = router.classify("bu belgenin can alıcı noktası nedir")
        # result = {"intent": "page_find_sentence", "task": "find", ...}
    """

    # Her katmanın güven eşiği — bu altında kalırsa sonraki katmana geç
    REGEX_CONFIDENCE_THRESHOLD = 0.80
    TFIDF_CONFIDENCE_THRESHOLD = 0.60

    # Türkçe sıra sayıları — sayfa tespiti için
    TURKISH_ORDINALS: dict[str, int] = {
        "birinci": 1, "ikinci": 2, "üçüncü": 3, "ucuncu": 3,
        "dördüncü": 4, "dorduncu": 4, "beşinci": 5, "besinci": 5,
        "altıncı": 6, "altinci": 6, "yedinci": 7, "sekizinci": 8,
        "dokuzuncu": 9, "onuncu": 10,
    }

    # ── Seçenek 1: Gelişmiş Regex Pattern'leri ──
    # Mevcut _fallback_analysis'in kapsamlı genişletilmiş hali.
    # Her intent tipi için: (pattern, task, constraint, confidence_bonus)

    _REGEX_INTENT_PATTERNS: list[tuple[str, str, str, str, float]] = [
        # (regex_pattern, intent, task, constraint, confidence_bonus)

        # ── PAGE_FETCH: Sayfa referansı olan istekler ──
        # Tek cümle istekleri — YAZ'dan ÖNCE gelmeli (yaz=YAZdır ile karışmasın)
        (r'\b(?:sayfa|page|sf\.?|p\.?)\s*\d+.*(?:bir cümle|tek cümle|önemli cümle)',
         'page_fetch', 'find', 'single_sentence', 0.25),
        (r'\b(?:önemli bir cümle|en önemli cümle|dikkat çekici cümle|bir cümle seç)',
         'page_fetch', 'find', 'single_sentence', 0.20),
        # Tam sayfa yazdırma / içerik yazdırma
        (r'\b(?:sayfa|page|sf\.?|p\.?)\s*\d+.*(?:yazdır|tamamını|bütün|olduğu gibi|eksiksiz|bütün olarak|içeriği yaz|metni yaz)',
         'page_fetch', 'write', '', 0.25),
        (r'\b(?:tam|eksiksiz|bütün|olduğu gibi).*yaz(?:dır)?',
         'page_fetch', 'write', '', 0.25),
        # Çeviri istekleri
        (r'\b(?:sayfa|page|sf\.?|p\.?)\s*\d+.*(?:çevir|tercüme|diline)',
         'page_fetch', 'translate', '', 0.25),
        (r'\b(?:bu|o|şu)\s*sayfa.*(?:çevir|tercüme)',
         'page_fetch', 'translate', '', 0.25),
        (r'\b(?:çevir|tercüme).*sayfa',
         'page_fetch', 'translate', '', 0.20),
        # Özet istekleri (sayfa bazlı)
        (r'\b(?:sayfa|page|sf\.?|p\.?)\s*\d+.*(?:özetle|özet|kısaca|özetini)',
         'page_fetch', 'summarize', '', 0.25),
        # Açıklama istekleri (sayfa bazlı)
        (r'\b(?:sayfa|page|sf\.?|p\.?)\s*\d+.*(?:açıkla|anlat|izah)',
         'page_fetch', 'explain', '', 0.25),
        # Basit sayfa getirme — "bu sayfa" gibi göreceli referanslar dahil
        (r'\b(?:bu|o|şu)\s*sayfa',
         'page_fetch', 'find', '', 0.20),
        (r'\b(?:sayfa|page|sf\.?|p\.?)\s*[:\-]?\s*\d+',
         'page_fetch', 'find', '', 0.20),
        # Sıra sayıları + sayfa
        (r'\b(?:birinci|ikinci|üçüncü|dördüncü|beşinci|altıncı|yedinci|sekizinci|dokuzuncu|onuncu)\s*sayfa',
         'page_fetch', 'find', '', 0.20),
        # Göreceli sayfa referansları
        (r'\b(?:son|sonuncu|ilk|önceki|evvelki|sonraki|ardındaki)\s*sayfa',
         'page_fetch', 'find', '', 0.20),
        # Rakam + "sayfa"
        (r'\b\d+\.?\s*sayfa',
         'page_fetch', 'find', '', 0.20),

        # ── SUMMARIZE: Genel özet istekleri ──
        (r'\b(?:kısa\s+özet|genel\s+özet|kitabın\s+özet|kitap\s+özet|özet\s+çıkar|özet\s+ver)\b',
         'general_search', 'summarize', 'brief', 0.25),
        (r'\b(?:özetini\s+çık|özetini\s+ver|özetini\s+yaz|özetini\s+anlat|özetle)\b',
         'general_search', 'summarize', '', 0.20),
        (r'\b(?:tümünü\s+özetle|özet(?:le|ini)?)\b',
         'general_search', 'summarize', '', 0.15),
        (r'\b(?:ana\s+fikir|ana\s+tema|özü\s+nedir)\b',
         'general_search', 'summarize', '', 0.15),
        (r'\b(?:genel\s+bakış|genel\s+bir\s+(?:özet|bakış))\b',
         'general_search', 'summarize', '', 0.15),
        (r'\bsummar(?:ize|y|ise)\b',
         'general_search', 'summarize', '', 0.20),
        (r'\b(?:brief\s+overview|short\s+summary|book\s+summary|general\s+summary)\b',
         'general_search', 'summarize', '', 0.20),

        # ── EXPLAIN: Açıklama istekleri ──
        (r'\b(?:bu\s+kavramı\s+açıkla|bu\s+konuyu\s+anlat|bu\s+terimi\s+açıkla)\b',
         'general_search', 'explain', '', 0.25),
        (r'\b(?:nedir\s+açıkla|ne\s+demek\s+açıkla|açıkla\s+nasıl)\b',
         'general_search', 'explain', '', 0.20),
        (r'\b(?:ne\s+anlama\s+geliyor|ne\s+demek|nedir)\b',
         'general_search', 'explain', '', 0.15),

        # ── TRANSLATE: Çeviri istekleri ──
        (r'\b(?:çevir|tercüme|diline\s+çevir|çevirisini\s+yap)\b',
         'general_search', 'translate', '', 0.20),
        (r'\b(?:türkçe(?:ye)?|ingilizce(?:ye)?|almanca(?:ya)?|fransızca(?:ya)?|rusça(?:ya)?|arapça(?:ya)?)\s*(?:çevir|yaz|tercüme)',
         'general_search', 'translate', '', 0.25),

        # ── EXTRACT: Veri çıkarma ──
        (r'\b(?:verileri\s+çıkar|rakamları\s+ver|istatistik(?:leri)?\s+al|tabloyu\s+çıkar)\b',
         'general_search', 'extract', '', 0.25),
        (r'\b(?:önemli noktaları listele|listele|çıkar)\b',
         'general_search', 'extract', '', 0.15),

        # ── CONSTRAINT-ONLY: Kısıtlama ifadeleri ──
        (r'\b(?:önemli cümle|önemli bir cümle|tek cümle|bir cümle|cümle seç|cümle yaz)\b',
         'general_search', 'find', 'single_sentence', 0.10),
        (r'\b(?:kısaca|özet geç|brief)\b',
         'general_search', 'find', 'brief', 0.10),
        (r'\b(?:detaylı|ayrıntılı|detailed|uzun)\b',
         'general_search', 'find', 'detailed', 0.10),
        (r'\b(?:madde madde|bullet|maddeler)\b',
         'general_search', 'find', 'bullet_points', 0.10),
    ]

    # ── Seçenek 2: TF-IDF Intent Şablonları ──
    # Her intent tipi için örnek cümleler — TF-IDF vektörleri ile karşılaştırma

    _TFIDF_INTENT_TEMPLATES: dict[str, list[str]] = {
        "page_fetch": [
            "sayfa 20 yi getir", "20. sayfayı göster", "sayfa 39 daki içeriği yaz",
            "5. sayfayı bul", "sayfa 44 ü oku", "3 ve 5 sayfalarını getir",
            "sayfa 10 ile 20 arasını göster", "bu sayfanın metnini yaz",
            "ilgili sayfayı aç", "o sayfaya git", "sayfa 15 i görüntüle",
            "7. sayfayı oku bana", "üçüncü sayfayı aç", "son sayfayı göster",
        ],
        "page_write": [
            "sayfa 20 yi yaz", "20. sayfayı olduğu gibi yaz",
            "sayfanın tamamını yazdır", "metni eksiksiz yazdır",
            "sayfayı bir bütün olarak göster", "tam metni yaz",
            "sayfayı tamamen aktar", "bütün sayfayı yaz",
        ],
        "page_translate": [
            "sayfa 44 ü Türkçe yaz", "bu sayfayı İngilizceye çevir",
            "sayfayı Almancaya tercüme et", "Türkçe çevirisini yap",
            "bu bölümü Fransızca yaz", "bu metni Rusça çevir",
            "sayfayı İspanyolcaya aktar", "bu kısma İtalyanca çeviri yap",
        ],
        "page_find_sentence": [
            "sayfa 39 da bir cümle yaz", "önemli bir cümle seç",
            "en önemli cümleyi yaz", "sayfadaki en dikkat çekici cümleyi bul",
            "bir cümle söyle", "bu sayfadan bir cümle al",
            "bu sayfada en çarpıcı cümle hangisi",
        ],
        "summarize": [
            "bu belgeyi özetle", "sayfanın özetini yaz", "kısa özet ver",
            "ana fikri özetle", "kısaca özetle", "bu bölümün özeti nedir",
            "özetini çıkar", "özetle lütfen", "özet geç", "kısa bir özet yaz",
            "bu belgenin can alıcı noktası nedir", "ana fikir ne",
        ],
        "explain": [
            "bu kavramı açıkla", "ne demek açıkla", "bu konuyu anlat",
            "nedir açıkla", "bu terimi açıkla", "ne anlama geliyor",
            "bu bölümü açıkla", "bana izah et", "bu konuyu bana izah et",
            "bu meseleyi izah et", "detaylıca anlat", "neden böyle",
        ],
        "general_search": [
            "bu belgede ana tema ne", "belgenin ana fikri nedir",
            "hakkında ne diyor", "bu konuda ne var",
            "belgede bahsedilen konular neler", "hangi konular işleniyor",
            "belgenin odak noktası ne", "ne hakkında", "bu belge ne anlatıyor",
            "burada ne var", "içerik hakkında bilgi ver",
        ],
        "extract": [
            "verileri çıkar", "listele", "tabloyu çıkar",
            "rakamları ver", "istatistikleri al", "önemli noktaları listele",
            "bu kısımda hangi veriler var", "rakamları çıkar",
            "istedatistiksel verileri göster", "sayıları listele",
        ],
    }

    def __init__(self):
        # TF-IDF state (lazy-loaded)
        self._tfidf_vocab: dict[str, int] = {}
        self._tfidf_idf: Any | None = None  # numpy array
        self._tfidf_template_vectors: Any | None = None  # numpy matrix
        self._tfidf_template_labels: list[tuple[str, float]] = []
        self._tfidf_loaded: bool = False

        # FastEmbed resolver (lazy-loaded, singleton)
        self._semantic_resolver: SemanticIntentResolver | None = None
        self._semantic_attempted: bool = False

        # Fuzzy keyword matcher (lazy)
        self._fuzzy_matcher: FuzzyKeywordMatcher | None = None

    # ────────────────────────────────────────────────────────────────
    #  SEÇENEK 1: Gelişmiş Regex Tabanlı Intent Sınıflandırma
    # ────────────────────────────────────────────────────────────────

    def classify_regex(self, query: str) -> QueryClassification:
        """Katman 1: Gelişmiş regex ile intent tespiti (~0.1ms).

        Mevcut _fallback_analysis'ten çok daha kapsamlı pattern seti.
        Öncelik sırasına göre eşleştirilir — ilk eşleşen kazanır.

        Returns:
            {"intent": str, "pages": list, "task": str, "confidence": float,
             "constraint": str, "target_language": str, "source": "regex"}
        """
        t0 = time.time()
        query_lower = query.lower()
        query_norm = self._normalize_turkish(query_lower)

        # ── 1. Sayfa numarası tespiti ──
        pages = self._detect_pages(query)

        # ── 2. Pattern eşleştirme — öncelik sırasına göre ──
        best_match: dict[str, Any] = {
            "intent": "general_search",
            "task": "find",
            "constraint": "",
            "target_language": "",
            "confidence": 0.40,  # başlangıç güveni (düşük)
        }

        for pattern, intent, task, constraint, bonus in self._REGEX_INTENT_PATTERNS:
            if re.search(pattern, query_lower) or re.search(pattern, query_norm):
                best_match["intent"] = intent
                best_match["task"] = task
                if constraint and not best_match["constraint"]:
                    best_match["constraint"] = constraint
                best_match["confidence"] = min(0.95, 0.55 + bonus)
                break  # İlk eşleşme kazanır (öncelik sırası)

        # ── 3. Sayfa referansı varsa intent'i page_fetch'e yükselt ──
        if pages and best_match["intent"] != "page_fetch":
            best_match["intent"] = "page_fetch"
            best_match["confidence"] = max(best_match["confidence"], 0.75)

        # ── 4. Task tespiti: FuzzyKeywordMatcher ile destekle ──
        if best_match["task"] == "find" and best_match["confidence"] < 0.70:
            fuzzy_result = self._get_fuzzy_match(query)
            if fuzzy_result:
                fuzzy_task, fuzzy_conf = fuzzy_result
                if fuzzy_conf > 0.70 and fuzzy_task != "find":
                    best_match["task"] = fuzzy_task
                    best_match["confidence"] = max(best_match["confidence"], fuzzy_conf * 0.85)

        # ── 5. Constraint tespiti ──
        if not best_match["constraint"]:
            best_match["constraint"] = self._detect_constraint(query_lower)

        # ── 6. Hedef dil tespiti ──
        if not best_match["target_language"]:
            best_match["target_language"] = self._detect_language(query_lower)

        # ── 7. Sayfa varsa güveni artır ──
        if pages:
            best_match["confidence"] = min(0.95, best_match["confidence"] + 0.10)

        best_match["pages"] = pages
        best_match["source"] = "regex"

        dt = (time.time() - t0) * 1000
        log.debug(
            "Cascade [regex]: query=\"%s\" → intent=%s task=%s pages=%s "
            "conf=%.2f constraint=%s lang=%s (%.1fms)",
            query[:60], best_match["intent"], best_match["task"],
            pages, best_match["confidence"],
            best_match["constraint"] or "—",
            best_match["target_language"] or "—",
            dt
        )

        return best_match

    # ────────────────────────────────────────────────────────────────
    #  SEÇENEK 2: TF-IDF + Cosine Similarity Intent Sınıflandırma
    # ────────────────────────────────────────────────────────────────

    def classify_tfidf(self, query: str) -> QueryClassification:
        """Katman 2: TF-IDF vektör benzerliği ile intent tespiti (~5-15ms).

        Scikit-learn gerektirmez — saf Python + numpy ile uygulanmıştır.
        Her intent şablonuyla TF-IDF cosine similarity hesaplar.

        Returns:
            {"intent": str, "task": str, "confidence": float, "source": "tfidf"}
        """
        if not NUMPY_AVAILABLE:
            return {"intent": "general_search", "task": "find", "confidence": 0.0, "source": "tfidf"}

        t0 = time.time()

        # Lazy-load TF-IDF modeli
        if not self._tfidf_loaded:
            self._build_tfidf_model()
            if not self._tfidf_loaded:
                return {"intent": "general_search", "task": "find", "confidence": 0.0, "source": "tfidf"}

        # Sorguyu TF-IDF vektörüne dönüştür
        query_vec = self._text_to_tfidf(query)
        if query_vec is None:
            return {"intent": "general_search", "task": "find", "confidence": 0.0, "source": "tfidf"}

        # Cosine similarity hesapla
        similarities = self._cosine_similarity(query_vec, self._tfidf_template_vectors)

        # En yüksek skoru bul
        if len(similarities) == 0:
            return {"intent": "general_search", "task": "find", "confidence": 0.0, "source": "tfidf"}

        best_idx = int(np.argmax(similarities))
        best_score = float(similarities[best_idx])
        best_intent, specificity = self._tfidf_template_labels[best_idx]

        # Specificity ağırlığı uygula
        weighted_score = min(best_score * specificity, 1.0)

        # Intent → task mapping
        intent_to_task = {
            "page_fetch": "find",
            "page_write": "write",
            "page_translate": "translate",
            "page_find_sentence": "find",
            "summarize": "summarize",
            "explain": "explain",
            "general_search": "find",
            "extract": "extract",
        }

        result = {
            "intent": best_intent,
            "task": intent_to_task.get(best_intent, "find"),
            "confidence": weighted_score,
            "source": "tfidf",
        }

        # Sayfa tespiti ekle (TF-IDF sayfa tespiti yapmaz, regex'ten al)
        pages = self._detect_pages(query)
        result["pages"] = pages
        result["constraint"] = self._detect_constraint(query.lower())
        result["target_language"] = self._detect_language(query.lower())

        dt = (time.time() - t0) * 1000
        log.debug(
            "Cascade [tfidf]: query=\"%s\" → intent=%s task=%s conf=%.2f (%.1fms)",
            query[:60], result["intent"], result["task"], result["confidence"], dt
        )

        return result

    def _build_tfidf_model(self) -> None:
        """TF-IDF modelini oluştur — vocabulary + IDF + şablon vektörleri."""
        if not NUMPY_AVAILABLE:
            return

        try:
            # Tüm şablon cümlelerini topla
            all_sentences = []
            all_labels: list[tuple[str, float]] = []

            for intent_type, sentences in self._TFIDF_INTENT_TEMPLATES.items():
                for sentence in sentences:
                    all_sentences.append(sentence)
                    specificity = 1.2 if ("_" in intent_type and intent_type != "page_fetch") else 1.0
                    all_labels.append((intent_type, specificity))

            if not all_sentences:
                return

            # Vocabulary oluştur
            vocab: dict[str, int] = {}
            doc_freq: dict[str, int] = {}
            tokenized_docs: list[list[str]] = []

            for sentence in all_sentences:
                tokens = self._tokenize_for_tfidf(sentence)
                tokenized_docs.append(tokens)
                unique_tokens = set(tokens)
                for token in unique_tokens:
                    doc_freq[token] = doc_freq.get(token, 0) + 1
                    if token not in vocab:
                        vocab[token] = len(vocab)

            self._tfidf_vocab = vocab

            # IDF hesapla: log(N / df + 1) + 1 (smooth IDF)
            n_docs = len(all_sentences)
            idf_values = np.zeros(len(vocab))
            for token, idx in vocab.items():
                idf_values[idx] = np.log(n_docs / (doc_freq.get(token, 0) + 1)) + 1.0

            self._tfidf_idf = idf_values

            # Şablon vektörlerini oluştur
            template_vecs = []
            for tokens in tokenized_docs:
                vec = self._tokens_to_tfidf_vector(tokens)
                template_vecs.append(vec)

            self._tfidf_template_vectors = np.array(template_vecs)
            self._tfidf_template_labels = all_labels
            self._tfidf_loaded = True

            log.info(
                "Cascade TF-IDF model oluşturuldu: %d vocab, %d şablon, %d intent tipi",
                len(vocab), len(all_sentences),
                len(set(l[0] for l in all_labels))
            )

        except Exception as e:
            log.warning("Cascade TF-IDF model oluşturma hatası: %s", e, exc_info=True)  # aday-66: traceback-koru
            self._tfidf_loaded = False

    def _tokenize_for_tfidf(self, text: str) -> list[str]:
        """Metni TF-IDF için tokenize et — Türkçe normalize + n-gram."""
        # Türkçe normalize
        norm = self._normalize_turkish(text.lower())
        # Kelimelere böl
        words = re.findall(r'\b\w+\b', norm)
        # Unigrams
        tokens = list(words)
        # Bigrams — nöanslı eşleştirme için
        for i in range(len(words) - 1):
            tokens.append(f"{words[i]}_{words[i+1]}")
        return tokens

    def _tokens_to_tfidf_vector(self, tokens: list[str]) -> Any:
        """Token listesini TF-IDF vektörüne dönüştür."""
        if not NUMPY_AVAILABLE or self._tfidf_idf is None:
            return np.array([])

        vec = np.zeros(len(self._tfidf_vocab))
        # Term frequency
        tf_counts: dict[int, int] = {}
        for token in tokens:
            idx = self._tfidf_vocab.get(token)
            if idx is not None:
                tf_counts[idx] = tf_counts.get(idx, 0) + 1

        # TF-IDF = tf * idf, L2 normalize
        for idx, count in tf_counts.items():
            tf = 1.0 + np.log(count)  # log-normalized TF
            vec[idx] = tf * self._tfidf_idf[idx]

        # L2 normalize
        norm = np.linalg.norm(vec)
        if norm > 0:
            vec = vec / norm

        return vec

    def _text_to_tfidf(self, text: str) -> Any | None:
        """Metin → TF-IDF vektörü."""
        if not self._tfidf_loaded:
            return None
        tokens = self._tokenize_for_tfidf(text)
        return self._tokens_to_tfidf_vector(tokens)

    @staticmethod
    def _cosine_similarity(vec: Any, matrix: Any) -> Any:
        """Tek vektör ile matris arasındaki cosine similarity."""
        if not NUMPY_AVAILABLE:
            return np.array([])
        # vec: (D,), matrix: (N, D) → sonuç: (N,)
        dots = matrix @ vec
        vec_norm = np.linalg.norm(vec)
        matrix_norms = np.linalg.norm(matrix, axis=1)
        # Sıfır norm kontrolü
        denom = matrix_norms * vec_norm
        denom = np.where(denom == 0, 1e-10, denom)
        return dots / denom

    # ────────────────────────────────────────────────────────────────
    #  SEÇENEK 3: FastEmbed Semantic Intent Sınıflandırma
    # ────────────────────────────────────────────────────────────────

    def classify_semantic(self, query: str) -> QueryClassification:
        """Katman 3: FastEmbed embedding ile semantik intent tespiti (~50-150ms).

        SemanticIntentResolver'ı kullanır — GGUF yerine embedding tabanlı
        routing yapar. Model ~120MB RAM, inference ~50-150ms.

        Returns:
            {"intent": str, "task": str, "confidence": float, "source": "semantic"}
        """
        t0 = time.time()

        # Lazy-load semantic resolver
        if not self._semantic_attempted:
            self._semantic_attempted = True
            try:
                self._semantic_resolver = get_semantic_resolver()
            except (ValueError, TypeError, AttributeError) as e:
                log.warning("Cascade SemanticIntentResolver erişim hatası: %s", e)

        if self._semantic_resolver is None:
            return {"intent": "general_search", "task": "find", "confidence": 0.0, "source": "semantic"}

        # Semantic resolution
        try:
            results = self._semantic_resolver.resolve(query, top_k=1)
            if not results:
                return {"intent": "general_search", "task": "find", "confidence": 0.0, "source": "semantic"}

            best_intent, best_score = results[0]

            # Intent → task mapping
            intent_to_task = {
                "page_fetch": "find",
                "page_write": "write",
                "page_translate": "translate",
                "page_find_sentence": "find",
                "summarize": "summarize",
                "explain": "explain",
                "general_search": "find",
                "extract": "extract",
            }

            result = {
                "intent": best_intent,
                "task": intent_to_task.get(best_intent, "find"),
                "confidence": best_score,
                "source": "semantic",
            }

            # Sayfa tespiti ekle
            pages = self._detect_pages(query)
            result["pages"] = pages
            result["constraint"] = self._detect_constraint(query.lower())
            result["target_language"] = self._detect_language(query.lower())

            dt = (time.time() - t0) * 1000
            log.debug(
                "Cascade [semantic]: query=\"%s\" → intent=%s conf=%.2f (%.1fms)",
                query[:60], result["intent"], result["confidence"], dt
            )

            return result

        except Exception as e:
            log.warning("Cascade semantic sınıflandırma hatası: %s", e, exc_info=True)  # aday-66: traceback-koru
            return {"intent": "general_search", "task": "find", "confidence": 0.0, "source": "semantic"}

    # ────────────────────────────────────────────────────────────────
    #  CASCADE: Katmanlı Birleştirme
    # ────────────────────────────────────────────────────────────────

    def classify(self, query: str) -> QueryClassification:
        """Cascade sınıflandırma: Regex → TF-IDF → Semantic.

        Her katman sırayla denenir. Yeterli güven skoru elde edilince
        sonraki katmanlar atlanır (performans optimizasyonu).

        Cascade mantığı:
          1. Regex → confidence ≥ REGEX_CONFIDENCE_THRESHOLD → DÖNDÜR
          2. TF-IDF → confidence ≥ TFIDF_CONFIDENCE_THRESHOLD → DÖNDÜR
          3. Semantic → her durumda en iyi sonucu döndür (son çare)

        Eğer üst katmanlar düşük güvenliyse ama alt katmanlar yüksek güvenliyse,
        en yüksek güvenli olan sonuç seçilir.

        Returns:
            {"intent": str, "pages": list, "task": str, "confidence": float,
             "constraint": str, "target_language": str, "source": str,
             "cascade_log": str}
        """
        t0 = time.time()
        cascade_log_parts = []

        # ── Katman 1: Regex ──
        regex_result = self.classify_regex(query)
        cascade_log_parts.append(f"regex={regex_result['intent']}:{regex_result['confidence']:.2f}")

        if regex_result["confidence"] >= self.REGEX_CONFIDENCE_THRESHOLD:
            regex_result["cascade_log"] = " → ".join(cascade_log_parts) + " [ACCEPTED]"
            dt = (time.time() - t0) * 1000
            log.info(
                "Cascade [ACCEPT regex]: query=\"%s\" → %s conf=%.2f (%.1fms)",
                query[:60], regex_result["intent"], regex_result["confidence"], dt
            )
            return regex_result

        # ── Katman 2: TF-IDF ──
        tfidf_result = self.classify_tfidf(query)
        cascade_log_parts.append(f"tfidf={tfidf_result['intent']}:{tfidf_result['confidence']:.2f}")

        # TF-IDF güveni yeterliyse ve regex'ten daha iyiyse kullan
        if tfidf_result["confidence"] >= self.TFIDF_CONFIDENCE_THRESHOLD:
            # Sayfa bilgisi regex'ten geliyor olabilir — birleştir
            if not tfidf_result.get("pages") and regex_result.get("pages"):
                tfidf_result["pages"] = regex_result["pages"]
            if not tfidf_result.get("constraint") and regex_result.get("constraint"):
                tfidf_result["constraint"] = regex_result["constraint"]
            if not tfidf_result.get("target_language") and regex_result.get("target_language"):
                tfidf_result["target_language"] = regex_result["target_language"]

            # Regex page_fetch yakaladıysa TF-IDF'e miras bırak
            if regex_result["intent"] == "page_fetch" and regex_result.get("pages"):
                tfidf_result["intent"] = "page_fetch"
                tfidf_result["pages"] = regex_result["pages"]

            tfidf_result["cascade_log"] = " → ".join(cascade_log_parts) + " [ACCEPTED]"
            dt = (time.time() - t0) * 1000
            log.info(
                "Cascade [ACCEPT tfidf]: query=\"%s\" → %s conf=%.2f (%.1fms)",
                query[:60], tfidf_result["intent"], tfidf_result["confidence"], dt
            )
            return tfidf_result

        # ── Katman 3: FastEmbed Semantic ──
        semantic_result = self.classify_semantic(query)
        cascade_log_parts.append(f"semantic={semantic_result['intent']}:{semantic_result['confidence']:.2f}")

        # En iyi sonucu seç: 3 katman arasından en yüksek güvenli olanı
        candidates = [
            (regex_result["confidence"], regex_result),
            (tfidf_result["confidence"], tfidf_result),
            (semantic_result["confidence"], semantic_result),
        ]
        candidates.sort(key=lambda x: x[0], reverse=True)
        best_conf, best_result = candidates[0]

        # Sayfa bilgisi mirası — regex her zaman en iyi sayfa tespitçisidir
        if not best_result.get("pages") and regex_result.get("pages"):
            best_result["pages"] = regex_result["pages"]
        if regex_result["intent"] == "page_fetch" and regex_result.get("pages"):
            best_result["intent"] = "page_fetch"
            best_result["pages"] = regex_result["pages"]
        if not best_result.get("constraint") and regex_result.get("constraint"):
            best_result["constraint"] = regex_result["constraint"]
        if not best_result.get("target_language") and regex_result.get("target_language"):
            best_result["target_language"] = regex_result["target_language"]

        best_result["cascade_log"] = " → ".join(cascade_log_parts) + f" [BEST={best_result['source']}]"

        dt = (time.time() - t0) * 1000
        log.info(
            "Cascade [FINAL %s]: query=\"%s\" → %s task=%s conf=%.2f (%.1fms)",
            best_result["source"], query[:60], best_result["intent"],
            best_result.get("task", "?"), best_result["confidence"], dt
        )

        return best_result

    # ────────────────────────────────────────────────────────────────
    #  YARDIMCI METODLAR
    # ────────────────────────────────────────────────────────────────

    @staticmethod
    def _normalize_turkish(text: str) -> str:
        """Türkçe karakterleri ASCII'ye normalize et — keyword matching için."""
        return (
            text.replace('İ', 'i').replace('I', 'ı').lower().replace('i̇', 'i')
            .replace('ö', 'o').replace('ç', 'c').replace('ş', 's')
            .replace('ğ', 'g').replace('ü', 'u').replace('ı', 'i')
        )

    def _detect_pages(self, query: str) -> list[int]:
        """Sorgudan sayfa numaralarını tespit et — regex + sıra sayısı + aralık."""
        pages: list[int] = []
        seen: set[int] = set()
        query_lower = query.lower()

        # Türkçe sıra sayısı normalizasyonu
        query_for_page = query
        sorted_ordinals = sorted(self.TURKISH_ORDINALS.items(), key=lambda x: len(x[0]), reverse=True)
        for word, num in sorted_ordinals:
            if word in query_lower and num > 0:
                query_for_page = query_for_page.replace(word, str(num))

        # ── 1. Sayfa aralığı tespiti: "sayfa 3-7" veya "sayfa 10 ile 20 arası" ──
        # "3 ve 5 sayfalarını" → aralık DEĞİL, ayrı sayfalar
        range_match = re.search(
            r'(?:sayfa|page|sf\.?|p\.?)\s*(\d+)\s*(?:ile|-|–|—|arası)\s*(\d+)',
            query_for_page.lower()
        )
        if range_match:
            start, end = int(range_match.group(1)), int(range_match.group(2))
            if start <= end <= 5000:
                for p in range(start, end + 1):
                    if p not in seen:
                        seen.add(p)
                        pages.append(p)
                return pages

        # ── 1b. "X ve Y sayfalarını" — ayrı sayfalar, aralık değil ──
        multi_pages_match = re.search(
            r'(\d+)\s*ve\s*(\d+)\s*(?:sayfa|page)',
            query_for_page.lower()
        )
        if multi_pages_match:
            for g in [multi_pages_match.group(1), multi_pages_match.group(2)]:
                num = int(g)
                if 1 <= num <= 5000 and num not in seen:
                    seen.add(num)
                    pages.append(num)
            if pages:
                return pages

        # ── 2. Tek sayfa numarası: "sayfa 20" ──
        page_matches = re.findall(
            r'(?:sayfa|page|sf\.?|p\.?)\s*[:\-]?\s*(\d+)',
            query_for_page.lower()
        )
        if page_matches:
            for m in page_matches:
                num = int(m)
                if 1 <= num <= 5000 and num not in seen:
                    seen.add(num)
                    pages.append(num)

        # ── 3. "son sayfa" tespiti ──
        if not pages and re.search(r'(?:son|sonuncu)\s*sayfa', query_lower):
            pass  # total_pages bilinmediği için pages boş — downstream çözer

        # ── 4. Rakam + "sayfa" sonrası: "20. sayfa" ──
        if not pages:
            num_after = re.findall(r'(\d+)\.?\s*sayfa', query_lower)
            if num_after:
                for n in num_after:
                    num = int(n)
                    if 1 <= num <= 5000 and num not in seen:
                        seen.add(num)
                        pages.append(num)

        # ── 5. "3 ve 5 sayfalarını" — sayfa kelimesinden önceki rakamlar ──
        if not pages:
            multi_match = re.findall(r'(\d+)\s*(?:ve|,|,?\s*ve)\s*(\d+)\s*sayfa', query_for_page.lower())
            if multi_match:
                for a, b in multi_match:
                    for n in [int(a), int(b)]:
                        if 1 <= n <= 5000 and n not in seen:
                            seen.add(n)
                            pages.append(n)

        # ── 6. Tekil rakam sayfa referansı (1-3 basamak, 1-5000 arası) ──
        if not pages:
            standalone = re.findall(r'\b(\d{1,3})\b', query_for_page)
            for n in standalone:
                num = int(n)
                if 1 <= num <= 5000 and num not in seen:
                    seen.add(num)
                    pages.append(num)

        return pages

    @staticmethod
    def _detect_constraint(query_lower: str) -> str:
        """Kısıtlama tespiti."""
        if any(w in query_lower for w in ("önemli cümle", "önemli bir cümle", "tek cümle",
                                           "bir cümle", "cümle seç", "cümle yaz")):
            return "single_sentence"
        if any(w in query_lower for w in ("kısaca", "kısaca yaz", "özet geç", "brief")):
            return "brief"
        if any(w in query_lower for w in ("detaylı", "ayrıntılı", "detailed", "uzun")):
            return "detailed"
        if any(w in query_lower for w in ("madde madde", "listele", "bullet", "maddeler")):
            return "bullet_points"
        return ""

    @staticmethod
    def _detect_language(query_lower: str) -> str:
        """Hedef dil tespiti."""
        lang_map = {
            "türkçe": "tr", "turkce": "tr", "türkçeye": "tr", "turkceye": "tr",
            "ingilizce": "en", "ingilizceye": "en", "ingilizceyi": "en",
            "almanca": "de", "almancaya": "de", "almancayı": "de",
            "fransızca": "fr", "fransizca": "fr", "fransızcaya": "fr",
            "rusça": "ru", "rusca": "ru", "rusçaya": "ru",
            "arapça": "ar", "arapca": "ar", "arapçaya": "ar",
            "ispanyolca": "es", "ispanyolcaya": "es",
            "italyanca": "it", "italyancaya": "it",
            "japonca": "ja", "japoncaya": "ja",
            "korece": "ko", "koreceye": "ko",
            "çince": "zh", "cince": "zh", "çinceye": "zh",
        }
        for lang_name, lang_code in lang_map.items():
            if lang_name in query_lower:
                return lang_code
        return ""

    def _get_fuzzy_match(self, query: str) -> tuple[str, float] | None:
        """FuzzyKeywordMatcher ile task tespiti (lazy-init)."""
        if self._fuzzy_matcher is None:
            try:
                self._fuzzy_matcher = FuzzyKeywordMatcher()
            except (ValueError, TypeError, AttributeError):
                return None
        return self._fuzzy_matcher.match_task(query)


# Global cascade router instance (lazy-init)
_cascade_router_instance: CascadeIntentRouter | None = None
_cascade_router_lock = threading.Lock()


def get_cascade_router() -> CascadeIntentRouter:
    """Thread-safe global CascadeIntentRouter instance."""
    global _cascade_router_instance
    if _cascade_router_instance is not None:
        return _cascade_router_instance
    with _cascade_router_lock:
        if _cascade_router_instance is None:
            _cascade_router_instance = CascadeIntentRouter()
    return _cascade_router_instance


class PreprocessAnalysis(TypedDict, total=False):
    """LocalPreprocessor'ın analyze_query / _fallback_analysis /
    _simple_regex_fallback / _parse_analysis / _parse_llm_response /
    _llm_analyze_query metotlarının ortak dönüş şeması.

    QueryClassification ile benzer alanlar paylaşsa da farklı şema:
    - PreprocessAnalysis 'pages' her zaman list[int] (boş liste olabilir)
    - 'intent' değer kümesi daha dar: page_fetch | general_search | summarize
    - 'task' değer kümesi: find | summarize | explain | translate | write | extract | unknown
    - 'constraint' ve 'target_language' opsiyonel

    total=False: bazı metotlar (örn. _parse_analysis fallback) sadece
    intent/pages/task/confidence döndürür, constraint/target_language yok.
    """
    intent: str          # "page_fetch" | "general_search" | "summarize"
    pages: list[int]     # boş liste olabilir
    task: str            # "find" | "summarize" | "explain" | "translate" | "write" | "extract" | "unknown"
    confidence: float    # 0.0 - 1.0
    constraint: str      # "single_sentence" | "brief" | "detailed" | "bullet_points" | "n_points" | "main_idea"
    target_language: str  # "tr" | "en" | "de" | "fr" | "ru" | "ar"
    _analysis_source: str  # Gerçek analiz kaynağı; modelin yalnız yüklenmesi yeterli değil.


class LocalPreprocessor:
    """
    GGUF + Regex hibrit sorgu önişleme motoru.

    Intent tespiti, sayfa numarası çıkarma ve enhanced prompt oluşturma
    için GGUF model (n_ctx=128, CPU-only) kullanılır. Model yüklenemezse
    veya inference timeout olursa regex fallback çalışır.

    GGUF model lazy olarak yüklenir — ilk analyze_query çağrısında.
    n_ctx=128 ile sorgu çok kısa olduğu için inference ~1-5 saniye sürer.
    """

    # Class-level GGUF model cache — birden fazla instance olsa bile
    # model bellekte bir kere tutulur (~2.4 GB RAM)
    _cached_model: 'Llama' | None = None
    _cached_model_path: str | None = None
    _model_load_lock = threading.Lock()

    # LLM inference performans takibi — yavaşsa otomatik devre dışı
    _llm_disabled: bool = False          # True = LLM çok yavaş, regex-only mod
    _llm_last_inference_ms: float = 0.0  # Son başarılı inference süresi
    _llm_timeout_count: int = 0          # Kaç kere timeout oldu
    _llm_call_count: int = 0             # Toplam başarılı inference sayısı
    _llm_warmup_calls: int = 3           # Warmup: ilk N çağrıda disable yapma (soğuk başlangıç + 2 inference)
    _llm_model_preloaded: bool = False   # Model ön-yükleme yapıldı mı?
    _llm_inference_lock = threading.Lock()  # Aynı anda sadece 1 inference
    _llm_disable_time: float = 0.0        # Devre dışı bırakılma zamanı
    _llm_reenable_interval: float = 300.0  # 5 dakika sonra yeniden dene (adaptif)
    _llm_consecutive_success: int = 0     # Art arda başarılı inference sayısı

    def __init__(self, model_path: str | None = None, max_ctx: int = 128):
        """GGUF + Regex hibrit sorgu önişlem motoru başlatıcı.

        Args:
            model_path: GGUF model dosya yolu. None ise regex-only mod.
            max_ctx: Context boyutu (varsayılan 128 — küçük, hızlı inference).
                     Çevre değişkeni LOCAL_MAX_CTX ile override edilebilir.
                     Merkezi config.toml'de gguf.n_ctx ile de ayarlanabilir.
        """
        # Merkezi config.toml'den GGUF ayarlarını oku (varsa)
        self._gguf_config = self._load_gguf_config()

        # n_ctx öncelik sırası: çevre değişkeni > preprocess_n_ctx > n_ctx > parametre > varsayılan
        env_max_ctx = os.environ.get("LOCAL_MAX_CTX")
        if env_max_ctx:
            try:
                max_ctx = int(env_max_ctx)
                log.info("max_ctx environment variable ile override edildi: %s", max_ctx)
            except ValueError:
                log.warning("LOCAL_MAX_CTX gecersiz: %s, varsayilan kullaniliyor", env_max_ctx)
        elif self._gguf_config.get("preprocess_n_ctx"):
            max_ctx = int(self._gguf_config["preprocess_n_ctx"])
            log.info("preprocess_n_ctx config.toml'den okundu: %s", max_ctx)
        elif self._gguf_config.get("n_ctx"):
            max_ctx = int(self._gguf_config["n_ctx"])
            log.info("n_ctx config.toml'den okundu: %s", max_ctx)

        self._model_path = model_path  # GGUF model yolu (lazy yükleme)
        self._model: Llama | None = None
        self._model_loaded = False
        self._model_load_attempted = False
        self.max_ctx = max_ctx

        # Model yolu varsa lazy loading yapılacak
        if model_path and Path(model_path).is_file():
            log.info(
                f"Önişlem motoru başlatıldı (GGUF+Regex hibrit — model lazy yüklenecek: "
                f"{Path(model_path).name}, n_ctx={max_ctx}, CPU-only)"
            )
        else:
            log.info("Önişlem motoru başlatıldı (regex modu — GGUF model yolu bulunamadı)")

    @staticmethod
    def _load_gguf_config() -> dict:
        """Merkezi config.toml'den [gguf] bölümünü oku.

        Dosya yoksa veya okunamazsa boş dict döner.
        Okunan değerler LocalPreprocessor'ın GGUF ayarlarını override eder.
        """
        try:
            # ConfigManager'ı lazy import et (pdf_chat_app_v44'den)
            # NOT: Modül seviyesinde denendiğinde circular import oluşur,
            # bu yüzden _lazy_get_main_module() ile erteleniyor.
            mod = _lazy_get_main_module()
            if mod and hasattr(mod, "sys_cfg"):
                return mod.sys_cfg.get_section("gguf")
        except (ImportError, AttributeError):
            pass

        # Fallback: config.toml dosyasını doğrudan oku
        try:
            _system_data_dir = os.environ.get(
                "PDFCHAT_SYSTEM_DIR"
            ) or str(Path(DATA_DIR).parent / 'system')
            config_path = str(Path(_system_data_dir) / 'config' / 'config.toml')
            if Path(config_path).is_file():
                if _tomllib_mod:
                    with open(config_path, "rb") as f:
                        data = _tomllib_mod.load(f)
                    return data.get("gguf", {})
                return {}
        except Exception as e:
            log.warning("Config yüklenemedi (boş dict döndü): %s", e, exc_info=True)  # aday-66: traceback-koru
        return {}

    def _ensure_model_loaded(self) -> bool:
        """GGUF modelini lazy olarak yükle (ilk çağrıda). Thread-safe.

        Class-level cache kullanır — aynı model yolu için yeniden yükleme yapmaz.
        n_ctx=512, n_gpu_layers=0 (CPU-only) ile yükler.
        flash_attn, use_mmap optimizasyonları etkindir.

        Returns:
            True: model yüklü ve kullanıma hazır
            False: model yüklenemedi veya yol yok
        """
        if self._model_loaded and self._model is not None:
            return True

        if not self._model_path or not Path(self._model_path).is_file():
            return False

        # Class-level cache kontrolü
        if (LocalPreprocessor._cached_model is not None
                and LocalPreprocessor._cached_model_path == self._model_path):
            self._model = LocalPreprocessor._cached_model
            self._model_loaded = True
            log.info("GGUF model cache'den alındı (önişlem)")
            return True

        # Thread-safe yükleme
        with LocalPreprocessor._model_load_lock:
            # Double-check lock pattern
            if (LocalPreprocessor._cached_model is not None
                    and LocalPreprocessor._cached_model_path == self._model_path):
                self._model = LocalPreprocessor._cached_model
                self._model_loaded = True
                return True

            if self._model_load_attempted:
                return False

            self._model_load_attempted = True
            t0 = time.time()

            try:
                if not LLAMA_CPP_AVAILABLE:
                    log.warning("llama-cpp-python yüklü değil — regex fallback aktif")
                    return False

                log.info(
                    f"GGUF model yükleniyor (önişlem, n_ctx={self.max_ctx}, CPU-only): "
                    f"{Path(self._model_path).name}"
                )
                # GGUF ayarlarını config.toml'den oku (önişlem öncelikli, fallback ortak ayarlar)
                cfg = self._gguf_config
                # Thread sayısı ile n_batch farklı şeylerdir. Eski ayarlarda 512
                # thread yazılmış olabilir; container CPU affinity ve 4 ile sınırla.
                import multiprocessing
                try:
                    cpu_count = len(os.sched_getaffinity(0))
                except (AttributeError, OSError):
                    cpu_count = multiprocessing.cpu_count()
                thread_cap = max(1, min(cpu_count, 4))
                requested_threads = int(cfg.get("preprocess_n_threads", cfg.get("n_threads", 2)))
                n_threads = max(1, min(requested_threads if requested_threads > 0 else 2, thread_cap))
                requested_batch_threads = int(cfg.get("n_threads_batch", 2))
                batch_threads = max(1, min(requested_batch_threads if requested_batch_threads > 0 else n_threads, thread_cap))
                if batch_threads != requested_batch_threads:
                    log.info("GGUF batch thread sınırlandı: %s → %s", requested_batch_threads, batch_threads)

                # flash_attn: Q4_K_M modellerde %20-30 inference hızlanması
                _flash_attn = False
                try:
                    _flash_attn = bool(cfg.get("flash_attn", True))
                except (OSError, getattr(requests, "RequestException", Exception), ConnectionError, TimeoutError) as e:
                    log.warning("llama.cpp config okunamadı: %s", e)

                model = Llama(
                    model_path=self._model_path,
                    n_ctx=self.max_ctx,
                    n_gpu_layers=int(cfg.get("n_gpu_layers", 0)),    # config.toml → 0=CPU
                    n_threads=n_threads,
                    n_threads_batch=batch_threads,  # CPU iş parçacığı sayısı
                    n_batch=512,                 # Prompt batch size (performans için artırıldı)
                    flash_attn=_flash_attn,       # Flash attention: hızlı inference
                    verbose=False,
                    use_mmap=bool(cfg.get("use_mmap", True)),   # RAM dostu: parça parça diskten oku
                    use_mlock=bool(cfg.get("use_mlock", False)), # RAM yetersiz → kilitleme
                )
                dt = (time.time() - t0) * 1000
                log.info(
                    f"GGUF model yüklendi (önişlem): {dt:.0f}ms "
                    f"(n_ctx={self.max_ctx}, n_threads={n_threads}, batch_threads={batch_threads}, n_batch=512, "
                    f"flash_attn={_flash_attn}, use_mmap=True, CPU-only)"
                )

                # Class-level cache'e kaydet
                LocalPreprocessor._cached_model = model
                LocalPreprocessor._cached_model_path = self._model_path
                self._model = model
                self._model_loaded = True
                # NOT: _llm_model_preloaded burada True YAPILMIYOR!
                # Warmup inference yapılana kadar preloaded=False kalmalı,
                # yoksa warmup() zaten ısınılmış sanıp inference'ı atlar.
                return True

            except Exception as e:
                dt = (time.time() - t0) * 1000
                log.warning("GGUF model yüklenemedi (%.0fms): %s — regex fallback aktif", dt, e, exc_info=True)  # aday-66: traceback-koru
                return False

    def warmup(self, timeout: float = 60.0) -> bool:
        """Model ön-yükleme ve ısınma (warmup) — soğuk başlangıç gecikmesini önler.

        Uygulama başlatıldığında arka planda çağrılır. Modeli yükler ve
        bir kısa inference yaparak JIT derleme ve bellek eşlemesini tamamlar.
        Böylece kullanıcı ilk sorguyu yaptığında inference ~20ms sürer (25 saniye değil).

        Args:
            timeout: Maksimum bekleme süresi (saniye, varsayılan 60)

        Returns:
            True: ısınma başarılı, model hazır
            False: ısınma başarısız veya zaman aşımı
        """
        if LocalPreprocessor._llm_model_preloaded:
            log.debug("Önişlem modeli zaten ısınılmış, warmup atlanıyor")
            return True  # Zaten ısınılmış

        if not self._model_path or not Path(self._model_path).is_file():
            # aday-120: model-dosyası konumda yok — ısıtma gereksiz (kullanıcı-kuralı)
            log.debug("Önişlem modeli dosyası yok; warmup atlanıyor")
            return False

        log.info("⚡ Önişlem modeli ısınma (warmup) başlatılıyor...")
        t0 = time.time()

        # 1. Modeli yükle (zaten yüklenmişse atlar)
        if not self._ensure_model_loaded():
            log.warning("Önişlem modeli ısınma başarısız: model yüklenemedi")
            return False

        # 2. Kısa bir inference yap (JIT + mmap tam önbellek)
        # Bu adım KRİTİKTİR — model yüklü olsa bile ilk inference yavaştır
        # (mmap lazy loading + JIT derleme). Warmup olmadan kullanıcı 25s bekler.
        if self._model is not None:
            try:
                log.info("⚡ Önişlem warmup inference yapılıyor...")
                _ = self._model(
                    "Merhaba",
                    max_tokens=5,
                    temperature=0.1,
                )
                dt = (time.time() - t0) * 1000
                LocalPreprocessor._llm_model_preloaded = True
                LocalPreprocessor._llm_call_count = max(
                    LocalPreprocessor._llm_call_count,
                    LocalPreprocessor._llm_warmup_calls  # Warmup çağrılarını say
                )
                log.info("⚡ Önişlem modeli ısınma tamamlandı: %.0fms — artık hızlı inference hazır", dt)
                return True
            except Exception as e:
                log.warning("Önişlem modeli ısınma inference hatası: %s", e, exc_info=True)  # aday-66: traceback-koru
                return False

        return False

    @property
    def available(self) -> bool:
        """LLM inference kullanılabilir mi?"""
        return self._model_loaded and self._model is not None

    def get_optimal_ctx(self, pdf_pages: int) -> int:
        """Tum PDF'ler icin sabit context boyutu dondurur."""
        return self.max_ctx

    def _truncate_context(self, text: str, max_tokens: int, query: str = "") -> str:
        """Context'i token tahminine gore guvenli sekilde kisaltir.

        SpaCy yukluyse cumle bazli optimizasyon yapar (sayfa yapisini koruyarak),
        degilse klasik karakter kirpmaya doner.
        """
        if not text:
            return ""

        max_chars = int(max_tokens * 3.8)

        if len(text) <= max_chars:
            return text

        # SpaCy ile cumle bazli optimizasyon deneyelim
        if _SPACY_AVAILABLE and query:
            optimized = self._spacy_optimize_context(text, max_chars, query)
            if optimized and len(optimized) < len(text):
                log.info(
                    f"Context SpaCy ile optimize edildi: {len(text):,} -> {len(optimized):,} karakter"
                )
                return optimized

        # Fallback: klasik karakter kirpma
        truncated = text[:max_chars]
        last_period = truncated.rfind('.')
        if last_period > max_chars * 0.7:
            truncated = truncated[:last_period + 1]

        log.info("Context kisaltilti: %, -> %, karakter", len(text), len(truncated))
        return truncated

    @staticmethod
    def _normalize_turkish(text: str) -> str:
        """Turkce karakterleri ASCII'ye normalize eder — keyword matching icin."""
        return (
            text.replace('İ', 'i').replace('I', 'ı').lower().replace('i̇', 'i')
            .replace('ö', 'o').replace('ç', 'c').replace('ş', 's')
            .replace('ğ', 'g').replace('ü', 'u').replace('ı', 'i')
        )

    def _spacy_optimize_context(self, context: str, max_chars: int, query: str) -> str:
        """SpaCy ile cumle bazli context optimizasyonu (sayfa yapisini korur)."""
        global _SPACY_NLP, _SPACY_MODEL_LOADED

        if not _SPACY_AVAILABLE:
            return context

        # Lazy model yukleme — sistem dizinini de ara
        if not _SPACY_MODEL_LOADED or _SPACY_NLP is None:
            # Sistem dizini yolunu hesapla (DATA_DIR/../system/spacy/xx_sent_ud_sm)
            _sys_spacy_path = None
            try:
                _aux_data_dir = os.environ.get("PDFCHAT_DATA_DIR") or DATA_DIR
                _sys_spacy_path = str(
                    Path(os.environ.get("PDFCHAT_SYSTEM_DIR") or Path(_aux_data_dir).parent / "system")
                    / "spacy" / "xx_sent_ud_sm"
                )
            except Exception as e:
                log.warning("SpaCy sistem yolu hesaplama hatası: %s", e, exc_info=True)  # aday-66: traceback-koru

            loaded = False
            # Önce sistem dizininde ara
            # Fix 2: config.cfg varlığını da kontrol et —
            # dizin var ama config.cfg yoksa [E053] hatası gelir.
            # Bu durumda direkt site-packages fallback'e geç.
            _sys_config_path = (
                Path(_sys_spacy_path) / "config.cfg"
                if _sys_spacy_path else None
            )
            if (
                _sys_spacy_path
                and Path(_sys_spacy_path).is_dir()
                and _sys_config_path
                and _sys_config_path.is_file()
            ):
                try:
                    _SPACY_NLP = _spacy_mod.load(
                        _sys_spacy_path, disable=["parser", "ner", "lemmatizer"]
                    )
                    _SPACY_MODEL_LOADED = True
                    loaded = True
                    log.info("SpaCy model yuklendi (sistem dizini): %s", _sys_spacy_path)
                except (ImportError, OSError, ValueError) as e:
                    # Fix 1: Eski kod log.info çağrısının string halini warning olarak
                    # log'luyordu (kafa karıştırıcı). Doğru mesaj verilmeli.
                    # config.cfg eksikse [E053] hatası gelir — fallback'e düş.
                    log.warning(
                        "SpaCy model yüklenemedi (sistem dizini %s): %s — "
                        "site-packages fallback denenecek",
                        _sys_spacy_path, e
                    )
            # Fallback: SpaCy varsayılan (site-packages)
            if not loaded:
                try:
                    _SPACY_NLP = _spacy_mod.load(
                        "xx_sent_ud_sm", disable=["parser", "ner", "lemmatizer"]
                    )
                    _SPACY_MODEL_LOADED = True
                    loaded = True
                    log.info("SpaCy model yuklendi (site-packages): xx_sent_ud_sm")
                except (ImportError, OSError, ValueError) as e:
                    # Fix 2: Eski kod sadece tk.TclError yakalıyordu —
                    # ama SpaCy'nin kendisi ImportError/OSError/ValueError fırlatır.
                    # Bu yüzden _SPACY_MODEL_LOADED False kalıyordu ama exception görünmüyordu.
                    log.warning("SpaCy model yüklenemedi (site-packages): %s", e)
                    _SPACY_MODEL_LOADED = False
                    return context

        try:
            # Sayfa yapisini tespit et
            if "\f" in context:
                raw_pages = context.split("\f")
                sep = "\f"
            elif "--- Sayfa" in context:
                raw_pages = re.split(r"(--- Sayfa \d+ ---)", context)
                sep = "---"
            else:
                raw_pages = [context]
                sep = None

            query_norm = self._normalize_turkish(query)
            query_words = set(query_norm.split())

            optimized_parts = []
            total_chars = 0

            if sep == "\f":
                for page_text in raw_pages:
                    stripped = page_text.strip()
                    if not stripped:
                        continue
                    remaining = max_chars - total_chars
                    if remaining <= 0:
                        break
                    if len(stripped) <= remaining:
                        optimized_parts.append(stripped)
                        total_chars += len(stripped)
                    else:
                        opt = self._spacy_optimize_page(
                            _SPACY_NLP, stripped, remaining, query_words, query_norm
                        )
                        optimized_parts.append(opt)
                        total_chars += len(opt)
                return "\f".join(optimized_parts)

            elif sep == "---":
                i = 0
                while i < len(raw_pages):
                    part = raw_pages[i]
                    if re.match(r"--- Sayfa \d+ ---", part.strip()):
                        remaining = max_chars - total_chars
                        if remaining > 0:
                            optimized_parts.append(part)
                            if i + 1 < len(raw_pages):
                                page_content = raw_pages[i + 1].strip()
                                if page_content:
                                    budget = remaining - len(part)
                                    if len(page_content) <= budget:
                                        optimized_parts.append(page_content)
                                        total_chars += len(part) + len(page_content)
                                    else:
                                        opt = self._spacy_optimize_page(
                                            _SPACY_NLP, page_content, budget,
                                            query_words, query_norm
                                        )
                                        optimized_parts.append(opt)
                                        total_chars += len(part) + len(opt)
                                i += 2
                                continue
                        i += 1
                        continue
                    else:
                        stripped = part.strip()
                        if stripped:
                            remaining = max_chars - total_chars
                            if remaining <= 0:
                                break
                            if len(stripped) <= remaining:
                                optimized_parts.append(stripped)
                                total_chars += len(stripped)
                            else:
                                opt = self._spacy_optimize_page(
                                    _SPACY_NLP, stripped, remaining,
                                    query_words, query_norm
                                )
                                optimized_parts.append(opt)
                                total_chars += len(opt)
                        i += 1
                return "\n".join(optimized_parts)

            else:
                return self._spacy_optimize_page(
                    _SPACY_NLP, context, max_chars, query_words, query_norm
                )

        except Exception as e:
            log.warning("SpaCy context optimizasyonu hatasi: %s", e, exc_info=True)  # aday-66: traceback-koru
            return context

    @staticmethod
    def _spacy_optimize_page(
        nlp, page_text: str, max_chars: int, query_words: set, query_norm: str
    ) -> str:
        """Tek sayfa icindeki cumleleri sorguyla alakasina gore siralar."""
        try:
            doc = nlp(page_text)
            sentences = [sent.text.strip() for sent in doc.sents if sent.text.strip()]
            if not sentences:
                return page_text

            query_tokens = query_norm.split()
            query_bigram_set = set(
                f"{query_tokens[i]} {query_tokens[i + 1]}"
                for i in range(len(query_tokens) - 1)
            )

            scored = []
            for idx, sent in enumerate(sentences):
                sent_norm = LocalPreprocessor._normalize_turkish(sent)
                score = sum(1 for w in query_words if w in sent_norm)
                bigram_hits = sum(1 for bg in query_bigram_set if bg in sent_norm)
                score += bigram_hits * 2
                scored.append((score, idx, len(sent), sent))

            by_score = sorted(scored, key=lambda x: -x[0])
            threshold = by_score[len(by_score) // 2][0] if len(by_score) > 2 else 0

            result_parts = []
            total_chars = 0
            for score, idx, sent_len, sent in sorted(scored, key=lambda x: x[1]):
                if score >= threshold or total_chars + sent_len <= max_chars * 0.8:
                    if total_chars + sent_len > max_chars:
                        break
                    result_parts.append(sent)
                    total_chars += sent_len

            return " ".join(result_parts) if result_parts else page_text[:max_chars]

        except Exception as e:
            log.warning("SpaCy sayfa optimizasyonu hatasi: %s", e, exc_info=True)  # aday-66: traceback-koru
            return page_text[:max_chars]

    def analyze_query(self, query: str, timeout: float = 8.0) -> PreprocessAnalysis:
        """Sorguyu GGUF LLM ile analiz et; başarısız olursa regex fallback.

        GGUF model n_ctx=128 ile yüklenmişse, sorguyu LLM'e gönderir.
        LLM inference timeout olursa veya model yoksa regex'e döner.

        FIX: Artık "kalıcı disable" yerine adaptive reenable mekanizması:
        - İlk disable sonrası 5 dakika bekler ve tekrar dener
        - Başarısızlık sıklığına göre bekleme süresi artar (max 30dk)
        - Başarılı inference sonrası timeout sayacı sıfırlanır

        Args:
            query: Kullanıcı sorgusu
            timeout: Maksimum inference süresi (saniye, varsayılan 8)
        """
        # LLM geçici olarak devre dışı mı? — adaptive reenable kontrolü
        if LocalPreprocessor._llm_disabled:
            if LocalPreprocessor._llm_disable_time > 0:
                elapsed = time.time() - LocalPreprocessor._llm_disable_time
                if elapsed >= LocalPreprocessor._llm_reenable_interval:
                    # Reenable — tekrar deneme zamanı geldi
                    LocalPreprocessor._llm_disabled = False
                    LocalPreprocessor._llm_timeout_count = max(0, LocalPreprocessor._llm_timeout_count - 1)
                    log.info(
                        f"↻ LLM önişlem yeniden etkinleştirildi "
                        f"({elapsed:.0f}s sonra, kalan timeout sayısı={LocalPreprocessor._llm_timeout_count}). "
                        f"SemanticIntentResolver mevcut: {FASTEMBED_AVAILABLE}"
                    )
                else:
                    remaining = LocalPreprocessor._llm_reenable_interval - elapsed
                    log.debug(
                        f"LLM önişlem devre dışı (yeniden deneme {remaining:.0f}s sonra). "
                        f"SemanticIntentResolver + regex fallback aktif."
                    )
                    return self._tagged_fallback_analysis(query)
            else:
                return self._tagged_fallback_analysis(query)

        # Model yüklü mü dene — lazy loading
        if self._ensure_model_loaded() and self._model is not None:
            try:
                result = self._llm_analyze_query(query, timeout=timeout)
                if result and result.get("confidence", 0) > 0.3:
                    result = dict(result)
                    result["_analysis_source"] = "llm"
                    return result
                log.info("LLM analiz güveni düşük → regex fallback")
            except Exception as e:
                log.warning("LLM analiz hatası: %s → regex fallback", e, exc_info=True)  # aday-66: traceback-koru

        return self._tagged_fallback_analysis(query)

    def _tagged_fallback_analysis(self, query: str) -> PreprocessAnalysis:
        result = dict(self._fallback_analysis(query))
        result["_analysis_source"] = "fallback"
        return result

    def _llm_analyze_query(self, query: str, timeout: float = 8.0) -> PreprocessAnalysis:
        """GGUF model ile sorgu analizi yap.

        Zengin prompt ile LLM'den intent, sayfa, görev ve kısıt bilgisi al.
        Threading-based timeout ile SIGALRM sorunu çözülür.

        n_ctx=512 ile doğal dil anlama yeterli context sunulur.
        Modelden TOML-benzeri yapılandırılmış çıktı istenir — regex pattern'lere
        gerek kalmadan doğal dil sorgularını anlar.

        Warmup: İlk N çağrıda (_llm_warmup_calls) model yüklenme + JIT derleme
        nedeniyle yavaş olması normaldir. Warmup döneminde kalıcı disable yapılmaz.
        Warmup sonrası art arda 2 timeout olursa LLM kalıcı devre dışı kalır.

        Returns:
            {"intent": str, "pages": list[int], "task": str, "confidence": float,
             "constraint": str, "target_language": str}
        """
        if self._model is None:
            return {"intent": "general_search", "pages": [], "task": "find", "confidence": 0.0}

        t0 = time.time()

        # Zengin prompt — doğal dil becerisine sahip, pattern'siz intent analizi
        # n_ctx=512 ile bu prompt rahatça sığar
        prompt = (
            f"<|im_start|>system\n"
            f"Sen bir PDF asistanısın. Kullanıcı sorgusunu analiz et ve yapılandırılmış çıktı ver.\n"
            f"Intent tipleri: page_fetch (sayfa isteği), general_search (genel arama), summarize (özet)\n"
            f"Görevler: find (bul/getir), summarize (özetle), explain (açıkla), "
            f"translate (çevir), write (tam yaz), extract (çıkar/listele)\n"
            f"Kısıtlar: single_sentence (tek cümle), brief (kısa), detailed (detaylı), "
            f"bullet_points (madde listesi)\n"
            f"Sayfa: rakam yaz. Aralık: 3-7 gibi. Göreceli: ilk=1, son=toplam_sayfa. "
            f"Sıra sayıları: üçüncü=3, beşinci=5 vb.\n"
            f"Hedef dil: çeviri isteğinde hedef dili belirt (tr, en, de, fr, ru, ar, es, it, ja, ko, zh)\n"
            f"<|im_end|>\n"
            f"<|im_start|>user\n"
            f"Sorgu: {query[:200]}\n"
            f"<|im_end|>\n"
            f"<|im_start|>assistant\n"
            f"intent|sayfalar|görev|güven|kısıt|hedef_dil\n"
        )

        try:
            # ── Threading-based timeout ──
            # SIGALRM C-level kodda (llama-cpp-python) çalışmaz,
            # bu yüzden ayrı bir thread'de inference yapıp .join(timeout) kullanıyoruz.
            # _llm_inference_lock: aynı anda sadece 1 inference (önceki timeout'tan
            # daemon thread hâlâ çalışıyorsa, lock alamayız → regex fallback)
            if not LocalPreprocessor._llm_inference_lock.acquire(blocking=False):
                log.warning("LLM inference meşgul (önceki çağrı hâlâ çalışıyor) → regex fallback")
                return {}

            _result_container: list = []
            _error_container: list = []
            _lock_released = [False]
            _stop_event = threading.Event()

            def _inference_worker():
                try:
                    cfg = self._gguf_config
                    kwargs = dict(
                        max_tokens=int(cfg.get("preprocess_max_tokens", cfg.get("max_tokens", 60))),
                        temperature=float(cfg.get("preprocess_temperature", cfg.get("temperature", 0.1))),
                        top_p=0.9,
                        stop=["\n", "Sorgu:", "<|im_end|>"],
                    )
                    if StoppingCriteriaList is not None:
                        # Token üretiminde işbirlikçi iptal; uzun native prompt işleme
                        # sırasında anlık durdurma garantisi yoktur.
                        kwargs["stopping_criteria"] = StoppingCriteriaList(
                            [lambda _ids, _scores: _stop_event.is_set()]
                        )
                    resp = self._model(prompt, **kwargs)
                    _result_container.append(resp)
                except Exception as exc:
                    # aday-78: dar tuple'da olmayan istisnalar (RuntimeError vb.)
                    # eskiden işçiyi sessizce düşürüp çağıranın "sonuç yok"
                    # yanıltıcı loguna yol açıyordu; artık konteynere düşer
                    # ve gerçek neden çağıran tarafda görülür.
                    log.debug("LLM inference worker istisnası: %s", exc, exc_info=True)
                    _error_container.append(exc)
                finally:
                    if not _lock_released[0]:
                        LocalPreprocessor._llm_inference_lock.release()
                        _lock_released[0] = True

            worker = threading.Thread(target=_inference_worker, daemon=True)
            worker.start()
            worker.join(timeout=timeout)

            if worker.is_alive():
                _stop_event.set()
                # Thread hâlâ çalışıyor → timeout! İşbirlikçi durdurma istendi;
                # native prompt aşaması veya eski runtime bunu hemen durduramayabilir.
                # daemon thread olduğu için process bitince otomatik temizlenir,
                # ama model hâlâ meşgul olabilir — lock'u serbest bırakma,
                # çünkü daemon thread inference'i hâlâ yapıyor.
                # Bir sonraki çağrıda lock alamayacağız → regex fallback.
                dt = (time.time() - t0) * 1000
                LocalPreprocessor._llm_timeout_count += 1
                log.warning(
                    f"LLM analiz threading-timeout ({dt:.0f}ms, timeout={timeout}s) → regex fallback "
                    f"[timeout_sayısı={LocalPreprocessor._llm_timeout_count}]"
                )

                # Timeout sayısı kontrolü — warmup döneminde daha toleranslı
                is_warmup = LocalPreprocessor._llm_call_count < LocalPreprocessor._llm_warmup_calls
                max_timeouts = 4 if is_warmup else 2  # warmup: 4, normal: 2

                if LocalPreprocessor._llm_timeout_count >= max_timeouts:
                    LocalPreprocessor._llm_disabled = True
                    LocalPreprocessor._llm_disable_time = time.time()
                    # FIX: Artık "kalıcı" değil — adaptive reenable mekanizması
                    log.warning(
                        "⚠ LLM önişlem geçici olarak devre dışı bırakıldı "
                        f"({LocalPreprocessor._llm_timeout_count} timeout — model CPU'da çok yavaş). "
                        f"{LocalPreprocessor._llm_reenable_interval:.0f}s sonra yeniden denenecek. "
                        "SemanticIntentResolver + regex fallback aktif."
                    )
                return {}

            # Thread tamamlandı — lock worker'ın finally bloğunda serbest bırakıldı
            # Ama güvenlik için burada da kontrol et
            if not _lock_released[0]:
                LocalPreprocessor._llm_inference_lock.release()
                _lock_released[0] = True

            # Thread tamamlandı — sonucu al
            if _error_container:
                dt = (time.time() - t0) * 1000
                log.warning("LLM analiz hatası (%.0fms): %s → regex fallback", dt, _error_container[0])
                return {}

            if not _result_container:
                dt = (time.time() - t0) * 1000
                log.warning("LLM analiz: sonuç yok (%.0fms) → regex fallback", dt)
                return {}

            response = _result_container[0]
            dt = (time.time() - t0) * 1000

            # Inference süresini kaydet
            LocalPreprocessor._llm_last_inference_ms = dt
            LocalPreprocessor._llm_call_count += 1

            # Warmup dönemi: ilk N çağrıda model yüklenme + JIT derleme yavaştır,
            # kalıcı disable yapma — sadece bu seferlik regex fallback yap
            is_warmup = LocalPreprocessor._llm_call_count <= LocalPreprocessor._llm_warmup_calls
            # Model ön-yüklenmişse (warmup yapılmışsa) eşik çok daha düşük
            is_preloaded = LocalPreprocessor._llm_model_preloaded
            # FIX: Adaptive slow threshold — CPU yüküne göre esnek
            # Başarılı inference'lar sonrası eşik kademeli olarak düşer
            # FIX: GGUF soğuk başlangıç ~20s sürebilir, gradual threshold
            if is_warmup:
                slow_threshold = 30000  # İlk çağrılar: 30s tolerans
            elif LocalPreprocessor._llm_call_count <= LocalPreprocessor._llm_warmup_calls + 2:
                # Warmup sonrası ilk 2 çağrı: hâlâ ısınma olabilir
                slow_threshold = 25000
            elif not is_preloaded:
                slow_threshold = 15000  # Ön-yüklenmemiş: 15s
            elif LocalPreprocessor._llm_consecutive_success < 3:
                # Ön-yüklenmiş ama az başarılı çağrı: 10s
                slow_threshold = 10000
            else:
                # Tamamen ısınmış: 5s
                slow_threshold = 5000

            # Art arda başarılı inference = sistem ısınıyor, eşik düşürülebilir
            if LocalPreprocessor._llm_consecutive_success >= 5:
                slow_threshold = max(3000, slow_threshold // 2)  # En az 3s

            if dt > slow_threshold:
                LocalPreprocessor._llm_consecutive_success = 0  # Reset
                if is_warmup:
                    log.warning(
                        f"⚠ LLM önişlem yavaş ({dt:.0f}ms > {slow_threshold}ms) — "
                        f"WARMUP çağrısı {LocalPreprocessor._llm_call_count}/{LocalPreprocessor._llm_warmup_calls}, "
                        "devre dışı yapılmıyor. Sonraki çağrılar hızlanacaktır."
                    )
                    # Warmup'ta bile çok yavaşsa bu seferlik regex fallback yap
                    if dt > 60000:  # 60 saniyeyi geçerse bile regex'e düş
                        return {}
                    # Ama disable yapma — sonraki çağrı hızlanabilir
                elif not is_preloaded:
                    # Ön-yükleme yapılmamışsa ilk inference yavaş olabilir —
                    # hemen disable yapma, bir şans daha ver
                    log.warning(
                        f"⚠ LLM önişlem yavaş ({dt:.0f}ms > {slow_threshold}ms) — "
                        "ön-yükleme yapılmamış, bir sonraki çağrı hızlanabilir. "
                        "Devre dışı yapılmıyor."
                    )
                    # 3+ yavaş çağrı = geçici disable (kalıcı değil!)
                    if LocalPreprocessor._llm_timeout_count >= 3:
                        LocalPreprocessor._llm_disabled = True
                        LocalPreprocessor._llm_disable_time = time.time()
                        log.warning(
                            "⚠ LLM önişlem geçici devre dışı (3+ yavaş çağrı). "
                            f"{LocalPreprocessor._llm_reenable_interval:.0f}s sonra yeniden denenecek. "
                            "SemanticIntentResolver + regex fallback aktif."
                        )
                    return {}
                else:
                    # Ön-yükleme yapılmış + warmup sonrası hâlâ yavaş → geçici disable
                    LocalPreprocessor._llm_disabled = True
                    LocalPreprocessor._llm_disable_time = time.time()
                    # FIX: Başarısızlık sıklığına göre reenable süresini artır (adaptive)
                    LocalPreprocessor._llm_reenable_interval = min(1800, 300 * (1 + LocalPreprocessor._llm_timeout_count // 3))
                    log.warning(
                        f"⚠ LLM önişlem geçici devre dışı ({dt:.0f}ms > {slow_threshold}ms). "
                        f"{LocalPreprocessor._llm_reenable_interval:.0f}s sonra yeniden denenecek. "
                        "SemanticIntentResolver + regex fallback aktif."
                    )
                    return {}  # Bu seferlik de regex fallback
            else:
                # Başarılı inference!
                LocalPreprocessor._llm_consecutive_success += 1

            # Yanıtı parse et
            text = response.get("choices", [{}])[0].get("text", "").strip()
            if not text:
                log.info("LLM analiz: boş yanıt (%.0fms)", dt)
                return {}

            log.info("LLM analiz: raw yanıt=\"%s\" (%.0fms)", text, dt)
            result = self._parse_llm_response(text)
            if result:
                log.info(
                    f"⊙ Önişlem [LLM]: query=\"{query[:60]}\" → intent=%s task=%s "
                    f"pages=%s conf=%.1f (%.0fms)",
                    result.get("intent"), result.get("task"),
                    result.get("pages"), result.get("confidence", 0), dt
                )
            return result or {"intent": "general_search", "pages": [], "task": "find", "confidence": 0.0}

        except Exception as e:
            dt = (time.time() - t0) * 1000
            log.warning("LLM analiz genel hata (%.0fms): %s → regex fallback", dt, e, exc_info=True)  # aday-66: traceback-koru
            return {"intent": "general_search", "pages": [], "task": "find", "confidence": 0.0}

    def _parse_llm_response(self, text: str) -> PreprocessAnalysis:
        """LLM yanıtını parse et. Format: intent|sayfalar|görev|güven|kısıt|hedef_dil

        Örnek girdiler:
            "page_fetch|3,7|find|0.9|single_sentence|"
            "general_search||summarize|0.7|brief|"
            "page_fetch|5|translate|0.85||en"
            "page_fetch||write|0.9||"

        Eski format (4 alan) da desteklenir: intent|sayfalar|görev|güven
        """
        text = text.strip()

        # Pipe ile ayrılmış formatı dene
        if "|" in text:
            parts = text.split("|")
            intent = parts[0].strip().lower() if len(parts) > 0 else "general_search"
            pages_str = parts[1].strip() if len(parts) > 1 else ""
            task = parts[2].strip().lower() if len(parts) > 2 else "find"
            conf_str = parts[3].strip() if len(parts) > 3 else "0.5"
            constraint = parts[4].strip().lower() if len(parts) > 4 else ""
            target_language = parts[5].strip().lower() if len(parts) > 5 else ""

            # Intent normalize
            if intent not in ("page_fetch", "general_search", "summarize"):
                intent = "general_search"

            # Sayfaları parse et — aralık desteği (3-7 → [3,4,5,6,7])
            pages = []
            if pages_str:
                for part in pages_str.split(","):
                    part = part.strip()
                    range_match = re.match(r'^(\d+)\s*[-–]\s*(\d+)$', part)
                    if range_match:
                        start, end = int(range_match.group(1)), int(range_match.group(2))
                        if start <= end <= 5000:
                            pages.extend(range(start, end + 1))
                    else:
                        for p in re.findall(r'\d+', part):
                            n = int(p)
                            if 1 <= n <= 5000:
                                pages.append(n)

            # Güven skorunu parse et
            try:
                confidence = float(conf_str)
                confidence = max(0.0, min(1.0, confidence))
            except (ValueError, TypeError):
                confidence = 0.5

            # Task normalize — daha geniş task set
            valid_tasks = ("find", "summarize", "explain", "translate", "write", "extract")
            if task not in valid_tasks:
                task = "find"

            # Constraint normalize
            valid_constraints = ("single_sentence", "brief", "detailed", "bullet_points",
                                 "n_points", "main_idea")
            if constraint and constraint not in valid_constraints:
                constraint = ""

            result = {
                "intent": intent,
                "pages": pages,
                "task": task,
                "confidence": confidence,
            }
            if constraint:
                result["constraint"] = constraint
            if target_language:
                result["target_language"] = target_language

            return result

        # Pipe yoksa — serbest format parse dene
        pages = []
        intent = "general_search"
        constraint = ""
        target_language = ""

        # Sayfa numaralarını ara
        page_matches = re.findall(r'(?:sayfa|page|sf\.?|p\.?)\s*[:\-]?\s*(\d+)', text.lower())
        if page_matches:
            pages = [int(m) for m in page_matches]
            intent = "page_fetch"
        else:
            # Sadece rakamlar varsa da sayfa kabul et
            nums = re.findall(r'\b(\d{1,3})\b', text)
            if nums:
                pages = [int(n) for n in nums if 1 <= int(n) <= 5000]
                if pages:
                    intent = "page_fetch"

        # Intent tespiti
        if "page_fetch" in text.lower() or "sayfa" in text.lower():
            intent = "page_fetch"
        elif "summarize" in text.lower() or "özet" in text.lower():
            intent = "general_search"

        # Constraint tespiti
        if any(w in text.lower() for w in ("single_sentence", "tek cümle", "bir cümle")):
            constraint = "single_sentence"
        elif any(w in text.lower() for w in ("brief", "kısa", "kısaca")):
            constraint = "brief"

        # Hedef dil tespiti
        lang_map = {"türkçe": "tr", "ingilizce": "en", "almancaya": "de",
                    "fransızca": "fr", "rusça": "ru", "arapça": "ar"}
        for lang_name, lang_code in lang_map.items():
            if lang_name in text.lower():
                target_language = lang_code
                break

        result = {
            "intent": intent,
            "pages": pages,
            "task": "find",
            "confidence": 0.5
        }
        if constraint:
            result["constraint"] = constraint
        if target_language:
            result["target_language"] = target_language

        return result

    def _fallback_analysis(self, query: str) -> PreprocessAnalysis:
        """Fallback: CascadeIntentRouter ile katmanlı intent analizi.

        LLM kullanılamadığında bu fonksiyon çalışır. Eski basit regex yerine
        artık CascadeIntentRouter kullanır:

          Katman 1 — Gelişmiş Regex: Hızlı, kesin (~0.1ms)
          Katman 2 — TF-IDF Cosine Similarity: Nöanslı eşleştirme (~5-15ms)
          Katman 3 — FastEmbed Semantic: En güçlü semantik anlayış (~50-150ms)

        Her katman bir güven eşiğine sahiptir. Eşik altında kalırsa bir
        sonraki katmana geçilir. Basit sorgular Katman 1'de çözülür,
        karmaşık sorgular Katman 2 veya 3'e düşer.
        """
        t0 = time.time()

        # CascadeIntentRouter ile sınıflandırma
        try:
            router = get_cascade_router()
            cascade_result = router.classify(query)

            # Cascade sonuç → LocalPreprocessor formatına dönüştür
            result = {
                "intent": cascade_result.get("intent", "general_search"),
                "pages": cascade_result.get("pages", []),
                "task": cascade_result.get("task", "find"),
                "confidence": cascade_result.get("confidence", 0.5),
            }

            # Opsiyonel alanlar
            constraint = cascade_result.get("constraint", "")
            target_language = cascade_result.get("target_language", "")
            source = cascade_result.get("source", "cascade")
            cascade_log = cascade_result.get("cascade_log", "")

            if constraint:
                result["constraint"] = constraint
            if target_language:
                result["target_language"] = target_language

            dt = (time.time() - t0) * 1000
            log.info(
                "⊙ Önişlem [cascade/%s]: query=\"%s\" → intent=%s task=%s pages=%s "
                "conf=%.2f constraint=%s lang=%s (%.1fms) [%s]",
                source, query[:80], result["intent"], result["task"],
                result["pages"], result["confidence"],
                constraint or "—", target_language or "—",
                dt, cascade_log
            )
            return result

        except (ValueError, TypeError, AttributeError) as e:
            # Hata durumunda eski basit regex'e dön
            log.warning("CascadeIntentRouter hatası, basit regex fallback: %s", e)
            return self._simple_regex_fallback(query)

    def _simple_regex_fallback(self, query: str) -> PreprocessAnalysis:
        """Basit regex fallback — CascadeIntentRouter hata verirse.

        Minimum bağımlılık, her zaman çalışır.
        """
        t0 = time.time()
        query_lower = query.lower()
        pages = []
        intent = "general_search"
        task = "find"
        constraint = ""
        target_language = ""

        # Sayfa tespiti
        query_for_page = query
        sorted_ordinals = sorted(LibrarianMode.TURKISH_ORDINALS.items(), key=lambda x: len(x[0]), reverse=True)
        for word, num in sorted_ordinals:
            if word in query_lower and num > 0:
                query_for_page = query_for_page.replace(word, str(num))

        page_matches = re.findall(r'(?:sayfa|page|sf\.?|p\.?)\s*[:\-]?\s*(\d+)', query_for_page.lower())
        if page_matches:
            pages = [int(m) for m in page_matches]
            intent = "page_fetch"

        if not pages and re.search(r'(?:son|sonuncu)\s*sayfa', query_lower):
            intent = "page_fetch"

        # Task tespiti (basit)
        query_norm = query_lower.replace('ö', 'o').replace('ç', 'c').replace('ş', 's').replace('ğ', 'g').replace('ü', 'u').replace('ı', 'i')
        if any(w in query_lower or w in query_norm for w in ["çevir", "tercüme", "translate"]):
            task = "translate"
        elif any(w in query_lower or w in query_norm for w in ["özetle", "özet", "summary", "kısaca"]):
            task = "summarize"
        elif any(w in query_lower or w in query_norm for w in ["açıkla", "anlat", "explain"]):
            task = "explain"
        elif any(w in query_lower or w in query_norm for w in ["yaz", "write"]):
            task = "write"

        # Constraint tespiti
        if any(w in query_lower for w in ("tek cümle", "bir cümle")):
            constraint = "single_sentence"
        elif "kısaca" in query_lower:
            constraint = "brief"

        # Hedef dil
        lang_map = {"türkçe": "tr", "ingilizce": "en", "almanca": "de",
                    "fransızca": "fr", "rusça": "ru", "arapça": "ar"}
        for lang_name, lang_code in lang_map.items():
            if lang_name in query_lower:
                target_language = lang_code
                break

        result = {
            "intent": intent,
            "pages": pages,
            "task": task,
            "confidence": 0.8 if pages else 0.5
        }
        if constraint:
            result["constraint"] = constraint
        if target_language:
            result["target_language"] = target_language

        dt = (time.time() - t0) * 1000
        log.info(
            "⊙ Önişlem [simple_regex]: query=\"%s\" → intent=%s task=%s pages=%s conf=%.1f (%.1fms)",
            query[:80], intent, task, pages, result["confidence"], dt
        )
        return result

    def _parse_analysis(self, text: str) -> PreprocessAnalysis:
        """LLM yanıt parse wrapper — _parse_llm_response'e delege eder."""
        result = self._parse_llm_response(text)
        if result:
            return result
        return {
            "intent": "general_search",
            "pages": [],
            "task": "unknown",
            "confidence": 0.5
        }

    def create_enhanced_prompt(
        self,
        query: str,
        pdf_context: str,
        analysis: dict[str, Any]
    ) -> str:
        # Sayfa bazlı talepler: fetched_text zaten librarian_fetched_text olarak
        # _worker'a iletilecek. enhanced_prompt'u sadece orijinal sorguya indirgeyerek
        # çift bağlam sorununu önle.
        intent = (analysis or {}).get("intent", "general_search")
        if intent == "page_fetch":
            log.info(
                "⊙ Önişlem [prompt]: page_fetch → ham sorgu döndü (context=librarian_fetched_text'den gelecek)"
            )
            return query
        if pdf_context:
            enhanced = f"Context:\n{pdf_context}\n\nQuestion: {query}"
            log.info(
                "⊙ Önişlem [prompt]: %s → context+query birleştirildi (ctx=%d chars, query=%d chars)",
                intent, len(pdf_context), len(query)
            )
            return enhanced
        log.info("⊙ Önişlem [prompt]: %s → ham sorgu (context yok)", intent)
        return query

    @staticmethod
    def has_page_reference(query: str) -> bool:
        """Sorguda sayfa referansı var mı? Hızlı regex kontrolü (~0.1ms).

        Sayfa numarası, aralık, sıra sayısı veya göreceli referans
        (ilk/son/önceki/sonraki sayfa) arar.

        GGUF LLM çağrısının gerekip gerekmediğine karar vermek için kullanılır:
        - Sayfa var → tam önişlem (LLM + regex + TOML)
        - Sayfa yok → hafif önişlem (sadece regex task/constraint)
        """
        q = query.lower()
        # Rakam + sayfa anahtarı (sf. ve p. noktalarını yakala)
        if re.search(r'(?:sayfa|page|sf\.?|p\.?)\s*[:\-]?\s*\d+', q):
            return True
        # Rakam + sıra son eki
        if re.search(r'\d+\s*(?:\.|inci|nci|üncü|uncu|ıncı)', q):
            return True
        # Sıra sayısı kelimesi
        ordinal_words = (
            "birinci", "ikinci", "üçüncü", "dördüncü", "beşinci",
            "altıncı", "yedinci", "sekizinci", "dokuzuncu", "onuncu",
            "ucuncu", "dorduncu", "besinci", "altinci",
        )
        if any(w in q for w in ordinal_words):
            return True
        # Göreceli referanslar (sonuncu dahil)
        if re.search(r'(?:son|sonuncu|ilk|önceki|evvelki|sonraki|ardındaki)\s*sayfa', q):
            return True
        # Rakam + "sayfa" sonrası
        if re.search(r'\d+\.?\s*sayfa', q):
            return True
        return False

    def process_query(
        self,
        query: str,
        pdf_context: str = "",
        pdf_pages: int = 0,
        pdf_size_mb: float = 0.0,
        timeout: float = 10.0,
        librarian_intent: 'PageIntent' | None = None,
    ) -> PreprocessingResult:
        t0 = time.time()

        # ── HIZLI GATE: Sayfa referansı yoksa hafif önişlem yap ──
        # GGUF LLM çağrısı pahalıdır (1-8 saniye). Sayfa numarası olmayan
        # sorgularda ("bu belge ne hakkında?", "ana fikir nedir?") LLM'e
        # gerek yok — regex yeterli. Bu gate ortalama sorgu süresini
        # ~3-5 saniyeden ~0.5ms'ye düşürür.
        page_ref = self.has_page_reference(query)
        if not page_ref:
            log.info("⊙ Önişlem [gate]: sayfa referansı yok → hafif önişlem (regex-only)")
            analysis = self._fallback_analysis(query)
            enhanced_prompt = self.create_enhanced_prompt(query, pdf_context[:1000] if pdf_context else "", analysis)
            model_used = "regex_skip"

            # TOML yine oluştur (constraint, target_language downstream için lazım)
            intent_toml_result = None
            try:
                toml_parser = IntentTOMLParser()
                intent_toml_result = toml_parser.parse(
                    query=query,
                    librarian_intent=librarian_intent,
                    preprocessor_analysis=analysis,
                    source="regex_skip",
                )
            except (OSError, ValueError, tomllib.TOMLDecodeError) as e:
                log.warning("IntentTOMLParser hatası (hafif önişlem): %s", e)

            dt = (time.time() - t0) * 1000
            log.info(
                "⊙ Önişlem [hafif]: intent=%s task=%s conf=%.1f (%.1fms — GGUF atlandı)",
                analysis.get("intent", "?"), analysis.get("task", "?"),
                analysis.get("confidence", 0), dt
            )

            return PreprocessingResult(
                enhanced_prompt=enhanced_prompt,
                intent_type=analysis.get("intent", "general_search"),
                confidence=analysis.get("confidence", 0.5),
                metadata={
                    "pages": analysis.get("pages", []),
                    "task": analysis.get("task", "unknown"),
                    "model_used": model_used,
                    "pdf_pages": pdf_pages,
                    "pdf_size_mb": round(pdf_size_mb, 2),
                    "gate_skipped_llm": True,
                },
                intent_toml=intent_toml_result,
            )

        # ── TAM ÖNİŞLEM: Sayfa referansı var → GGUF LLM + regex + TOML ──
        optimal_ctx = self.get_optimal_ctx(pdf_pages)
        safe_context = self._truncate_context(pdf_context, optimal_ctx // 2, query=query)

        analysis = self.analyze_query(query, timeout=timeout)
        enhanced_prompt = self.create_enhanced_prompt(query, safe_context, analysis)

        # Modelin yüklenmiş olması inference'ın kullanıldığı anlamına gelmez;
        # timeout / düşük güven durumunda gerçek fallback kaynağını raporla.
        model_used = analysis.get("_analysis_source", "fallback")

        # ── IntentTOMLParser: Analiz sonucunu TOML ara formatına dönüştür ──
        intent_toml_result = None
        try:
            toml_parser = IntentTOMLParser()
            intent_toml_result = toml_parser.parse(
                query=query,
                librarian_intent=librarian_intent,
                preprocessor_analysis=analysis,
                source="regex" if model_used == "fallback" else model_used,
            )
            # TOML'i metadata'ya ekle (downstream işleyiciler erişebilir)
            log.info(
                "▣ Önişlem [TOML]: %s",
                intent_toml_result.toml_str.replace("\n", " | ")
            )
        except (OSError, ValueError, tomllib.TOMLDecodeError) as e:
            log.warning("IntentTOMLParser hatası (kiritik değil): %s", e)

        dt = (time.time() - t0) * 1000
        log.info(
            "⊙ Önişlem [sonuç]: intent=%s task=%s pages=%s conf=%.1f "
            "enhanced=%d chars ctx_used=%d/%d pdf=%d sayfa %.1fMB model=%s (%.1fms)",
            analysis.get("intent", "?"), analysis.get("task", "?"),
            analysis.get("pages", []), analysis.get("confidence", 0),
            len(enhanced_prompt), len(safe_context), optimal_ctx,
            pdf_pages, pdf_size_mb, model_used, dt
        )

        return PreprocessingResult(
            enhanced_prompt=enhanced_prompt,
            intent_type=analysis.get("intent", "general_search"),
            confidence=analysis.get("confidence", 0.5),
            metadata={
                "pages": analysis.get("pages", []),
                "task": analysis.get("task", "unknown"),
                "model_used": model_used,  # FIX: artık _llm_disabled durumunu yansıtıyor
                "optimal_ctx": optimal_ctx,
                "pdf_pages": pdf_pages,
                "pdf_size_mb": round(pdf_size_mb, 2)
            },
            intent_toml=intent_toml_result,  # TOML ara formatı
        )

    def process_query_async(
        self,
        query: str,
        pdf_context: str = "",
        pdf_pages: int = 0,
        pdf_size_mb: float = 0.0,
        timeout: float = 30.0
    ) -> tuple[PreprocessingResult | None, str | None]:
        """
        Sorguyu işle ve sonucu döndür (synchronous wrapper for compatibility).

        Returns:
            (result, error) - result başarılıysa, error hata varsa
        """
        try:
            result = self.process_query(query, pdf_context, pdf_pages, pdf_size_mb, timeout)
            return result, None
        except Exception as e:
            log.error("process_query_async hatası: %s", e, exc_info=True)  # aday-66: traceback-koru
            return None, str(e)

    def set_progress_callback(self, callback: Callable[[str], None]) -> None:
        """Progress callback fonksiyonu ayarla (no-op for LocalPreprocessor)."""
        pass


# ============================================================================
# FILE CONVERTER (from old merged - EPUB/DOCX -> PDF)
# ============================================================================

class FileConverter:
    """
    Pure Python only FileConverter (LibreOffice-free)

    Tüm dönüşümler sadece pip paketleriyle yapılır.
    Amaç: Her belgeyi PDF'e çevirip, uygulamada tek tip PDF olarak işlemek.
    """

    def __init__(self):
        # Saf Python bağımlılıkları (opsiyonel)
        try:
            from docx import Document as DocxDocument
            self.DOCX_OK = True
        except ImportError:
            self.DOCX_OK = False

        try:
            import ebooklib
            from ebooklib import epub as epub_lib
            self.EPUB_OK = True
        except ImportError:
            self.EPUB_OK = False

        try:
            from odf.opendocument import load as odf_load
            from odf import text as odf_text
            self.ODT_OK = True
        except ImportError:
            self.ODT_OK = False

        try:
            from striprtf.striprtf import rtf_to_text
            self.RTF_OK = True
        except ImportError:
            self.RTF_OK = False

        try:
            import olefile
            self.OLE_OK = True
        except ImportError:
            self.OLE_OK = False

        try:
            from fpdf import FPDF
            self.FPDF_OK = True
        except ImportError:
            self.FPDF_OK = False

        try:
            from weasyprint import HTML
            self.WEASY_OK = True
        except ImportError:
            self.WEASY_OK = False

        self.has_extractor = any([self.DOCX_OK, self.EPUB_OK, self.ODT_OK, self.RTF_OK, self.OLE_OK])
        self.has_pdf_maker = self.WEASY_OK or self.FPDF_OK
        self.available = self.has_extractor and self.has_pdf_maker

        log.info("FileConverter (pure-python) | extractors: docx=%s epub=%s odt=%s rtf=%s ole=%s | pdf: weasy=%s fpdf=%s", self.DOCX_OK, self.EPUB_OK, self.ODT_OK, self.RTF_OK, self.OLE_OK, self.WEASY_OK, self.FPDF_OK)

    def _get_text(self, path: str) -> str:
        ext = Path(path).suffix.lower()
        try:
            if ext == ".docx" and self.DOCX_OK:
                from docx import Document as DocxDocument
                return "\n".join(p.text for p in DocxDocument(path).paragraphs if p.text.strip())
            if ext == ".epub" and self.EPUB_OK:
                import ebooklib
                from ebooklib import epub as epub_lib
                book = epub_lib.read_epub(path)
                out = []
                for item in book.get_items():
                    if item.get_type() == ebooklib.ITEM_DOCUMENT:
                        c = item.get_content()
                        if isinstance(c, bytes): c = c.decode("utf-8", "ignore")
                        out.append(c)
                return "\n".join(out)
            if ext == ".odt" and self.ODT_OK:
                from odf.opendocument import load as odf_load
                from odf import text as odf_text
                doc = odf_load(path)
                paras = []
                for p in doc.getElementsByType(odf_text.P):
                    paras.append("".join(n.data for n in p.childNodes if hasattr(n, "data")))
                return "\n".join(paras)
            if ext == ".rtf" and self.RTF_OK:
                from striprtf.striprtf import rtf_to_text
                with open(path, "r", encoding="utf-8", errors="ignore") as f:
                    return rtf_to_text(f.read())
            if ext == ".doc" and self.OLE_OK:
                import olefile
                with olefile.OleFileIO(path) as ole:
                    if ole.exists("WordDocument"):
                        raw = ole.openstream("WordDocument").read()
                        txt = raw.decode("utf-16-le", "ignore")
                        return "".join(c for c in txt if c.isprintable() or c in "\n\r\t ")
            if ext in {".html", ".htm", ".md", ".markdown", ".txt"}:
                with open(path, "r", encoding="utf-8", errors="ignore") as f:
                    return f.read()
        except Exception as e:
            log.warning("Text extraction failed for %s: %s", ext, e, exc_info=True)  # aday-66: traceback-koru
        return ""

    def _text_to_pdf(self, text: str, out_path: str, title: str = "") -> bool:
        if not text.strip():
            return False

        # fpdf2 tercih et (daha hafif)
        if self.FPDF_OK:
            try:
                from fpdf import FPDF
                pdf = FPDF()
                pdf.add_page()
                pdf.set_auto_page_break(auto=True, margin=15)
                if title:
                    pdf.set_font("Helvetica", "B", 14)
                    pdf.cell(0, 10, title, ln=True)
                    pdf.ln(4)
                pdf.set_font("Helvetica", size=11)
                for line in text.split("\n"):
                    pdf.multi_cell(0, 6, line)
                pdf.output(out_path)
                return True
            except Exception as e:
                log.warning("fpdf2 failed: %s", e, exc_info=True)  # aday-66: traceback-koru

        if self.WEASY_OK:
            try:
                from weasyprint import HTML
                html = f"<html><body><h1>{title}</h1><pre>{text}</pre></body></html>"
                HTML(string=html).write_pdf(out_path)
                return True
            except Exception as e:
                log.warning("WeasyPrint failed: %s", e, exc_info=True)  # aday-66: traceback-koru

        return False

    def convert_to_pdf(self, src: str, dst: str) -> bool:
        """Ana giriş noktası. Her non-PDF belgeyi PDF'e çevirir."""
        text = self._get_text(src)
        if not text.strip():
            log.warning("No text extracted from %s", src)
            return False
        ok = self._text_to_pdf(text, dst, Path(src).stem)
        if ok:
            log.info("%s → PDF (pure-python)", Path(src).suffix)
        return ok

    def convert_doc_to_pdf(self, doc_path: str, output_pdf_path: str) -> bool:
        return self.convert_to_pdf(doc_path, output_pdf_path)

    def convert_docx_to_pdf(self, docx_path: str, output_pdf_path: str) -> bool:
        return self.convert_to_pdf(docx_path, output_pdf_path)

    def convert_epub_to_pdf(self, epub_path: str, output_pdf_path: str) -> bool:
        return self.convert_to_pdf(epub_path, output_pdf_path)

    def is_conversion_supported(self, path: str) -> bool:
        ext = Path(path).suffix.lower()
        supported = {".doc", ".docx", ".epub", ".odt", ".rtf", ".html", ".htm", ".md", ".markdown", ".txt"}
        if ext not in supported:
            return False
        return self.available


# ============================================================================
# BELGE YAPISAL MODEL (Hibrit Format — Saf Python)
# ============================================================================
# PDF/UA kaldırıldı, bunun yerine pymupdf4llm markdown çıktısı
# Pydantic Document modeline çevrilir. Bu internal repr:
#   - TOML olarak cache'lenir (hızlı yeniden yükleme)
#   - Yapısal sorgulama sağlar (heading/page/element tipi)
#   - LLM context için markdown'a çevrilir (düşük token)
#
# Akış:
#   PDF → pymupdf4llm → markdown → parse_markdown_to_document()
#       → Document modeli → save_document_cache() (TOML)
#       → load_document_cache() (TOML → Document)
#       → document_to_markdown() (LLM context için)

try:
    from pydantic import BaseModel, Field
    PYDANTIC_AVAILABLE = True
except ImportError:
    PYDANTIC_AVAILABLE = False
    log.warning("pydantic yok — Document modeli devre dışı (dataclass fallback)")

try:
    import rtoml
    RTOML_AVAILABLE = True
except ImportError:
    RTOML_AVAILABLE = False
    # Python 3.11+ tomllib ile yazma desteği yok (sadece okuma)
    # Bu durumda JSON fallback kullanılır

try:
    import tomllib  # Python 3.11+
    TOMLLIB_AVAILABLE = True
except ImportError:
    TOMLLIB_AVAILABLE = False


# ── Pydantic modelleri (pydantic yoksa dataclass fallback) ──

if PYDANTIC_AVAILABLE:
    class DocumentElement(BaseModel):
        """Belge öğesi: heading, paragraph, table, list, page_break."""
        type: str = Field(description="Öğe tipi: heading/paragraph/table/list/page_break")
        page: int = Field(default=0, description="Sayfa numarası (1-indexed)")
        level: int | None = Field(default=None, description="Heading seviyesi (1-6)")
        text: str | None = Field(default=None, description="Metin içeriği (heading/paragraph)")
        headers: list[str] | None = Field(default=None, description="Tablo başlıkları")
        rows: list[list[str]] | None = Field(default=None, description="Tablo satırları")
        items: list[str] | None = Field(default=None, description="Liste öğeleri")
        index: int = Field(default=0, description="Öğe sırası (0-indexed)")

        def to_markdown(self) -> str:
            """Bu öğeyi markdown'a çevir."""
            if self.type == "heading":
                prefix = "#" * (self.level or 1)
                return f"{prefix} {self.text or ''}"
            elif self.type == "paragraph":
                return self.text or ""
            elif self.type == "table" and self.headers and self.rows:
                header_line = "| " + " | ".join(self.headers) + " |"
                sep_line = "| " + " | ".join(["---"] * len(self.headers)) + " |"
                row_lines = ["| " + " | ".join(r) + " |" for r in self.rows]
                return "\n".join([header_line, sep_line] + row_lines)
            elif self.type == "list" and self.items:
                return "\n".join(f"- {item}" for item in self.items)
            elif self.type == "page_break":
                return f"--- Sayfa {self.page} ---"
            return ""

    class Document(BaseModel):
        """Yapısal belge modeli — PDF'in internal repr."""
        source_pdf: str = Field(description="Orijinal PDF dosya yolu")
        total_pages: int = Field(default=0, description="Toplam sayfa sayısı")
        pdf_hash: str = Field(default="", description="PDF önbellek kimliği")
        created_at: str = Field(default="", description="Oluşturulma tarihi (ISO)")
        elements: list[DocumentElement] = Field(default_factory=list, description="Belge öğeleri")

        def to_markdown(self) -> str:
            """Tüm belgeyi markdown'a çevir (LLM context için)."""
            parts = [elem.to_markdown() for elem in self.elements]
            return "\n\n".join(p for p in parts if p.strip())

        def get_elements_by_type(self, elem_type: str) -> list[DocumentElement]:
            """Tipe göre öğeleri filtrele."""
            return [e for e in self.elements if e.type == elem_type]

        def get_elements_by_page(self, page: int) -> list[DocumentElement]:
            """Sayfaya göre öğeleri filtrele."""
            return [e for e in self.elements if e.page == page]

        def get_headings(self) -> list[DocumentElement]:
            """Sadece heading'leri döndür."""
            return self.get_elements_by_type("heading")

        def get_tables(self) -> list[DocumentElement]:
            """Sadece tabloları döndür."""
            return self.get_elements_by_type("table")

else:
    # Dataclass fallback (pydantic yoksa)
    from dataclasses import dataclass, field as dc_field

    @dataclass
    class DocumentElement:
        type: str = "paragraph"
        page: int = 0
        level: int | None = None
        text: str | None = None
        headers: list[str] | None = None
        rows: list[list[str]] | None = None
        items: list[str] | None = None
        index: int = 0

        def to_markdown(self) -> str:
            if self.type == "heading":
                prefix = "#" * (self.level or 1)
                return f"{prefix} {self.text or ''}"
            elif self.type == "paragraph":
                return self.text or ""
            elif self.type == "table" and self.headers and self.rows:
                header_line = "| " + " | ".join(self.headers) + " |"
                sep_line = "| " + " | ".join(["---"] * len(self.headers)) + " |"
                row_lines = ["| " + " | ".join(r) + " |" for r in self.rows]
                return "\n".join([header_line, sep_line] + row_lines)
            elif self.type == "list" and self.items:
                return "\n".join(f"- {item}" for item in self.items)
            elif self.type == "page_break":
                return f"--- Sayfa {self.page} ---"
            return ""

    @dataclass
    class Document:
        source_pdf: str = ""
        total_pages: int = 0
        pdf_hash: str = ""
        created_at: str = ""
        elements: list = dc_field(default_factory=list)

        def to_markdown(self) -> str:
            parts = [elem.to_markdown() for elem in self.elements]
            return "\n\n".join(p for p in parts if p.strip())

        def get_elements_by_type(self, elem_type: str) -> list:
            return [e for e in self.elements if e.type == elem_type]

        def get_elements_by_page(self, page: int) -> list:
            return [e for e in self.elements if e.page == page]

        def get_headings(self) -> list:
            return self.get_elements_by_type("heading")

        def get_tables(self) -> list:
            return self.get_elements_by_type("table")


# ── Markdown → Document parser ──

# Heading regex: ## Başlık, ### Alt Başlık
_HEADING_RE = re.compile(r'^(#{1,6})\s+(.+)$')
# Tablo regex: | ... | ... |
_TABLE_ROW_RE = re.compile(r'^\s*\|.+\|\s*$')
# Tablo separator: |---|---|
_TABLE_SEP_RE = re.compile(r'^\s*\|[\s\-:|]+\|\s*$')
# Liste öğesi: - öğe, * öğe, + öğe
_LIST_ITEM_RE = re.compile(r'^\s*[-*+]\s+(.+)$')
# Sayfa ayracı: --- Sayfa N ---
_PAGE_MARKER_RE = re.compile(r'^---\s*Sayfa\s+(\d+)\s*---$')


# ── Font-aware PDF parser (PyMuPDF dict API) ──

def _dehyphenate(text: str) -> str:
    """Tire ile bölünmüş kelimeleri birleştir.
    
    "kulla- nılan" → "kullanılan"
    "kulla-\nnılan" → "kullanılan"
    
    Kural: tire'den önce en az 2 harf, tire'den sonra en az 2 harf olmalı.
    Sayısal/tireli ifadeler (telefon, tarih) korunur.
    Not: `\\s+` yerine `\\s*` kullanılmıştır — boşluksuz tireli birleşmeleri de yakalar.
    """
    # "kulla- nılan" pattern: kelime-tire-boşluk-kelime
    text = re.sub(r'(\w{2,})-\s+(\w{2,})', r'\1\2', text)
    # "kulla-\nnılan" pattern: kelime-tire-newline-kelime
    text = re.sub(r'(\w{2,})-\n(\w{2,})', r'\1\2', text)
    return text


def parse_pdf_with_font_info(
    pdf_path: str,
    source_pdf: str = "",
    pdf_hash: str = "",
) -> Document:
    """PyMuPDF dict API ile font bilgisini koruyarak PDF'i Document'a çevir.

    pymupdf4llm font bilgisini kaybeder (markdown'a çevirirken).
    Bu fonksiyon doğrudan PyMuPDF'in get_text("dict") API'sini kullanarak:
    1. Her text span'ın font boyutunu ve bold flag'ini alır
    2. Font boyutlarına göre heading seviyelerini otomatik belirler
    3. En sık kullanılan font = paragraf fontu (body text)
    4. Body'den büyük fontlar = heading (H1, H2, H3, ...)
    5. Bold-only başlıklar (aynı boyut) = H4 (bold kör noktası fix)
    6. Tire ile bölünmüş kelimeleri birleştirir (dehyphenation)
    7. Tablo hücrelerini heading olarak sınıflandırmaz (kısa bold metin filtresi)

    Args:
        pdf_path: PDF dosya yolu
        source_pdf: Orijinal PDF yolu (metadata için)
        pdf_hash: PDF önbellek kimliği

    Returns:
        Document modeli (font-aware heading tespiti ile)
    """
    from datetime import datetime
    import fitz as _fitz

    doc_pdf = _fitz.open(pdf_path)
    total_pages = len(doc_pdf)

    # ── Adım 1: Tüm font boyutlarını topla (heading tespiti için) ──
    font_size_counts: dict[float, int] = {}
    bold_size_counts: dict[float, int] = {}  # Fix 4: bold font boyutları ayrı say
    for page in doc_pdf:
        d = page.get_text("dict")
        for block in d.get("blocks", []):
            if block.get("type") != 0:  # text block
                continue
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    size = round(span.get("size", 0), 1)
                    text_len = len(span.get("text", "").strip())
                    if text_len > 0:
                        font_size_counts[size] = font_size_counts.get(size, 0) + text_len
                        # Fix 4: Bold fontları ayrı say
                        flags = span.get("flags", 0)
                        is_bold = bool(flags & 16) or "bold" in span.get("font", "").lower()
                        if is_bold:
                            bold_size_counts[size] = bold_size_counts.get(size, 0) + text_len

    doc_pdf.close()

    if not font_size_counts:
        return Document(
            source_pdf=source_pdf or pdf_path,
            total_pages=total_pages,
            pdf_hash=pdf_hash,
            created_at=datetime.now().isoformat(),
            elements=[],
        )

    # ── Adım 2: Heading seviyelerini belirle ──
    # En sık kullanılan font = body text (paragraf)
    body_size = max(font_size_counts, key=font_size_counts.get)

    # Body'den büyük fontları sırala (büyükten küçüğe)
    heading_sizes = sorted(
        [s for s in font_size_counts if s > body_size + 0.5],
        reverse=True
    )

    # Font boyutu → heading seviyesi mapping
    size_to_level: dict[float, int] = {}
    for i, size in enumerate(heading_sizes[:4]):  # En fazla H4
        size_to_level[size] = i + 1

    # Fix 4: Bold-only başlık desteği
    # Body ile aynı boyutta ama bold olan kısa metinler = H4
    # (sadece bold_size_counts'ta var ama font_size_counts'ta az olan)
    bold_heading_threshold = 30  # 30 karakterden kısa bold = başlık adayı
    bold_only_sizes = [
        s for s in bold_size_counts
        if s not in size_to_level
        and abs(s - body_size) <= 0.5  # body ile aynı boyut (±0.5pt)
        and bold_size_counts[s] < bold_heading_threshold * 20  # çok kullanılmıyor
    ]
    # Bold-only başlıklara H4 ver (eğer H4 boşsa)
    if bold_only_sizes and 4 not in size_to_level.values():
        for s in bold_only_sizes[:1]:  # sadece bir boyut
            size_to_level[s] = 4

    log.info("Font-aware heading tespiti: body=%.1fpt, headings=%s, bold-only=%s",
             body_size,
             {f"H{v}": f"{k:.1f}pt" for k, v in size_to_level.items() if v <= 3},
             [f"{s:.1f}pt" for s in bold_only_sizes])

    # ── Adım 3: PDF'i sayfa sayfa parse et ──
    elements: list[DocumentElement] = []
    doc_pdf = _fitz.open(pdf_path)

    for page_idx, page in enumerate(doc_pdf):
        page_num = page_idx + 1
        d = page.get_text("dict")

        for block in d.get("blocks", []):
            if block.get("type") != 0:
                continue

            # Block içindeki tüm span'leri topla
            block_text_parts: list[str] = []
            block_sizes: list[float] = []
            block_is_bold = False
            block_bbox = block.get("bbox", [0, 0, 0, 0])

            for line in block.get("lines", []):
                line_text_parts: list[str] = []
                for span in line.get("spans", []):
                    text = span.get("text", "").strip()
                    if not text:
                        continue
                    size = round(span.get("size", 0), 1)
                    flags = span.get("flags", 0)
                    # Bold flag: bit 4 (16)
                    is_bold = bool(flags & 16) or "bold" in span.get("font", "").lower()

                    line_text_parts.append(text)
                    block_sizes.append(size)
                    if is_bold:
                        block_is_bold = True

                if line_text_parts:
                    block_text_parts.append(" ".join(line_text_parts))

            if not block_text_parts:
                continue

            # Fix 5: Tire/dehyphenation birleştirme
            block_text = _dehyphenate(" ".join(block_text_parts).strip())
            if not block_text:
                continue

            # Fix 3: avg_size kullan (max_size yerine)
            # Bir blokta 3 span 11pt + 1 span 14pt varsa:
            # max_size=14 → heading (yanlış), avg_size=11.75 → paragraph (doğru)
            avg_size = sum(block_sizes) / len(block_sizes) if block_sizes else body_size
            max_size = max(block_sizes) if block_sizes else body_size

            # ── Element tipini belirle ──
            heading_level = None

            # Fix 6: Tablo hücresi filtresi — çok kısa bold metinler heading değil
            # Fix 6+4 çelişkisi düzeltmesi:
            #   word_count <= 4 → "Giriş", "Bölüm 1 Giriş" gibi başlıkları da öldürüyordu
            #   Çözüm: word_count <= 2'ye düşür + ALL CAPS istisnası + numaralı başlık istisnası
            word_count = len(block_text.split())

            # ALL CAPS kontrolü: "GİRİŞ", "SONUÇ" gibi tamamen büyük harfli = kesin heading
            is_all_caps = (
                len(block_text) > 1
                and block_text.replace(" ", "").replace(".", "").replace(",", "").isupper()
                and any(c.isalpha() for c in block_text)
            )

            # Numaralı başlık kontrolü: "1. Giriş", "2.3 Sonuç" = heading
            has_heading_number = bool(re.match(r'^\d+\.?\d*\.?\s+\S', block_text))

            is_short_bold = (
                block_is_bold
                and word_count <= 2          # sadece 1-2 kelimelik tablo hücreleri
                and not is_all_caps          # "GİRİŞ" istisnası — ALL CAPS = heading
                and not has_heading_number   # "1. Giriş" istisnası — numaralı = heading
                and abs(avg_size - body_size) <= 1.0
                and avg_size not in size_to_level
            )

            if is_short_bold:
                # Tablo hücresi adayı — heading değil, paragraf olarak işle
                heading_level = None
            elif max_size in size_to_level:
                # Fix 3: max_size yerine avg_size kontrol et
                # Eğer avg_size body'se ama max_size heading ise → karışık blok, paragraf
                if avg_size > body_size + 0.5:
                    heading_level = size_to_level[max_size]
                elif max_size > body_size + 2.0 and block_is_bold:
                    # Çok büyük + bold → heading (güvenli)
                    heading_level = size_to_level[max_size]
            elif avg_size in size_to_level:
                # avg_size mapping'te var
                heading_level = size_to_level[avg_size]
            elif avg_size > body_size + 0.5 and block_is_bold:
                # Fix 4: Bold + büyük (avg_size bazlı)
                for sz, lvl in size_to_level.items():
                    if abs(sz - avg_size) < 2:
                        heading_level = lvl
                        break
                if heading_level is None:
                    heading_level = min(len(heading_sizes) + 1, 4)
            elif block_is_bold and avg_size >= body_size - 0.5 and word_count <= 10:
                # Fix 4: Bold-only başlık (aynı boyut, kısa metin)
                # "BÖLÜM 1 GİRİŞ" 12pt bold, body 12pt → H4
                if 4 in size_to_level.values():
                    heading_level = 4
                else:
                    heading_level = min(len(heading_sizes) + 1, 4)

            if heading_level is not None:
                elements.append(DocumentElement(
                    type="heading",
                    page=page_num,
                    level=heading_level,
                    text=block_text,
                    index=len(elements),
                ))
            else:
                # Paragraf
                elements.append(DocumentElement(
                    type="paragraph",
                    page=page_num,
                    text=block_text,
                    index=len(elements),
                ))

    doc_pdf.close()

    log.info("Font-aware parse tamamlandı: %d element (%d sayfa, %d heading)",
             len(elements), total_pages, sum(1 for e in elements if e.type == "heading"))

    return Document(
        source_pdf=source_pdf or pdf_path,
        total_pages=total_pages,
        pdf_hash=pdf_hash,
        created_at=datetime.now().isoformat(),
        elements=elements,
    )


def parse_markdown_to_document(
    markdown_text: str,
    source_pdf: str = "",
    total_pages: int = 0,
    pdf_hash: str = "",
) -> Document:
    """pymupdf4llm markdown çıktısını Document modeline çevir.

    Desteklenen öğeler:
    - Heading: ## Başlık, ### Alt Başlık
    - Paragraph: düz metin
    - Table: | sütun1 | sütun2 | (header + separator + rows)
    - List: - öğe, * öğe, + öğe
    - Page break: --- Sayfa N ---

    Args:
        markdown_text: pymupdf4llm çıktısı (markdown formatında)
        source_pdf: Orijinal PDF yolu
        total_pages: Toplam sayfa sayısı
        pdf_hash: PDF önbellek kimliği

    Returns:
        Document modeli
    """
    from datetime import datetime

    elements: list[DocumentElement] = []
    current_page = 1
    current_list_items: list[str] = []
    current_table_lines: list[str] = []

    def _flush_list():
        nonlocal current_list_items
        if current_list_items:
            elements.append(DocumentElement(
                type="list",
                page=current_page,
                items=list(current_list_items),
                index=len(elements),
            ))
            current_list_items = []

    def _flush_table():
        nonlocal current_table_lines
        if len(current_table_lines) >= 2:
            # Header + separator + rows
            headers = _parse_table_row(current_table_lines[0])
            rows = [_parse_table_row(line) for line in current_table_lines[2:]]
            if headers and rows:
                elements.append(DocumentElement(
                    type="table",
                    page=current_page,
                    headers=headers,
                    rows=rows,
                    index=len(elements),
                ))
        elif len(current_table_lines) == 1:
            # Tek satır tablo — düz metin olarak ekle
            elements.append(DocumentElement(
                type="paragraph",
                page=current_page,
                text=current_table_lines[0],
                index=len(elements),
            ))
        current_table_lines = []

    def _parse_table_row(line: str) -> list[str]:
        """| a | b | c | → ['a', 'b', 'c']"""
        line = line.strip()
        if line.startswith('|'):
            line = line[1:]
        if line.endswith('|'):
            line = line[:-1]
        return [cell.strip() for cell in line.split('|')]

    lines = markdown_text.split('\n')
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # Boş satır — biriktirilen öğeleri flush et
        if not stripped:
            _flush_list()
            _flush_table()
            i += 1
            continue

        # Sayfa ayracı
        page_match = _PAGE_MARKER_RE.match(stripped)
        if page_match:
            _flush_list()
            _flush_table()
            current_page = int(page_match.group(1))
            elements.append(DocumentElement(
                type="page_break",
                page=current_page,
                index=len(elements),
            ))
            i += 1
            continue

        # Heading
        heading_match = _HEADING_RE.match(stripped)
        if heading_match:
            _flush_list()
            _flush_table()
            level = len(heading_match.group(1))
            text = heading_match.group(2).strip()
            elements.append(DocumentElement(
                type="heading",
                page=current_page,
                level=level,
                text=text,
                index=len(elements),
            ))
            i += 1
            continue

        # Tablo satırı
        if _TABLE_ROW_RE.match(line):
            _flush_list()
            # Separator satırı mı kontrol et
            if _TABLE_SEP_RE.match(line):
                current_table_lines.append(line)
            else:
                current_table_lines.append(line)
            i += 1
            continue
        else:
            # Tablo bittiyse flush et
            if current_table_lines:
                _flush_table()

        # Liste öğesi
        list_match = _LIST_ITEM_RE.match(stripped)
        if list_match:
            item_text = list_match.group(1).strip()
            current_list_items.append(item_text)
            i += 1
            continue
        else:
            _flush_list()

        # Paragraf (düz metin)
        # Çok satırlı paragrafları birleştir
        para_lines = [stripped]
        j = i + 1
        while j < len(lines):
            next_line = lines[j].strip()
            if (not next_line
                or _HEADING_RE.match(next_line)
                or _TABLE_ROW_RE.match(lines[j])
                or _LIST_ITEM_RE.match(next_line)
                or _PAGE_MARKER_RE.match(next_line)):
                break
            para_lines.append(next_line)
            j += 1
        if para_lines:
            elements.append(DocumentElement(
                type="paragraph",
                page=current_page,
                text=" ".join(para_lines),
                index=len(elements),
            ))
        i = j

    # Son biriktirilen öğeleri flush et
    _flush_list()
    _flush_table()

    return Document(
        source_pdf=source_pdf,
        total_pages=total_pages,
        pdf_hash=pdf_hash,
        created_at=datetime.now().isoformat(),
        elements=elements,
    )


# ── TOML cache ──

def _document_cache_data(doc: Document) -> dict:
    """Document içeriğini TOML'nin temsil edemediği None alanlar olmadan al."""
    if PYDANTIC_AVAILABLE:
        return doc.model_dump(exclude_none=True)
    from dataclasses import asdict
    return _strip_none_recursive(asdict(doc))


def document_to_toml(doc: Document) -> str:
    """Tüm belge alanlarını standart TOML yazarlarıyla, içerik kaybı olmadan yaz."""
    data = _document_cache_data(doc)
    if TOML_AVAILABLE:
        return tomli_w.dumps(data)
    if RTOML_AVAILABLE:
        return rtoml.dumps(data)
    # Elle karakter kaçırmak, PDF metnindeki ters eğik çizgi ve kontrol
    # karakterlerinde bozuk TOML üretebilir. Önbellek yazmamak daha güvenlidir.
    raise RuntimeError("TOML yazıcısı bulunamadı; tomli-w kurulmalı")


def _strip_none_recursive(obj: Any) -> Any:
    """Dict/list yapısından None değerleri recursive olarak temizle (dataclass fallback için).

    A5 fix: rtoml None → "null" string yapmasın diye, dataclass asdict()
    çıktısındaki None değerleri yapıdan kaldırır. Pydantic için model_dump(exclude_none=True)
    zaten aynı şeyi yapıyor.
    """
    if isinstance(obj, dict):
        return {k: _strip_none_recursive(v) for k, v in obj.items() if v is not None}
    if isinstance(obj, list):
        return [_strip_none_recursive(item) for item in obj if item is not None]
    return obj




def save_document_cache(doc: Document, cache_dir: str) -> str | None:
    """Document modelini TOML olarak cache'le.

    Args:
        doc: Document modeli
        cache_dir: Cache dizini

    Returns:
        Başarılı: TOML dosya yolu
        Başarısız: None
    """
    if not doc.pdf_hash:
        log.warning("Document cache atlandı: pdf_hash boş")
        return None

    try:
        cache_path = Path(cache_dir)
        cache_path.mkdir(parents=True, exist_ok=True)

        toml_file = cache_path / f"{doc.pdf_hash}.toml"
        toml_content = document_to_toml(doc)
        # Geçerli TOML tek başına yeterli değildir: tüm alanlar birebir
        # geri okunabilmeli. Eski cache, kontrol veya yazma başarısızsa korunur.
        if not TOMLLIB_AVAILABLE:
            raise RuntimeError("Güvenilir TOML okuyucu bulunamadı")
        if tomllib.loads(toml_content) != _document_cache_data(doc):
            raise ValueError("Document TOML gidiş-dönüş doğrulaması başarısız")

        import tempfile
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode='w', encoding='utf-8', newline='\n', dir=cache_path,
                prefix=f'.{doc.pdf_hash}.', suffix='.tmp', delete=False,
            ) as f:
                temp_path = Path(f.name)
                f.write(toml_content)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp_path, toml_file)
            temp_path = None
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

        log.info("Document cache kaydedildi: %s (%d element)",
                 toml_file.name, len(doc.elements))
        return str(toml_file)
    except Exception as e:
        log.warning("Document cache kaydetme hatası: %s", e, exc_info=True)  # aday-66: traceback-koru
        return None


def load_document_cache(pdf_hash: str, cache_dir: str) -> Document | None:
    """TOML cache'den Document modeli yükle.

    Args:
        pdf_hash: PDF önbellek kimliği
        cache_dir: Cache dizini

    Returns:
        Document modeli veya None (cache yoksa)
    """
    if not pdf_hash:
        return None

    toml_file = Path(cache_dir) / f"{pdf_hash}.toml"
    if not toml_file.exists():
        return None

    try:
        if not TOMLLIB_AVAILABLE:
            raise RuntimeError("Güvenilir TOML okuyucu bulunamadı")
        with open(toml_file, 'rb') as f:
            data = tomllib.load(f)
        if data.get("pdf_hash") != pdf_hash:
            raise ValueError("Document cache kimliği beklenen PDF ile uyuşmuyor")

        # Dict → Document modeli
        # A5 fix: Eski cache'lerde rtoml None → "null" string yapmış olabilir.
        # Bu durumda headers/rows/items/level = "null" string gelir, Pydantic
        # validation error verir. Önce bu string'leri None'a normalize et.
        data = _normalize_null_strings(data)

        if PYDANTIC_AVAILABLE:
            doc = Document(**data)
        else:
            # Dataclass
            elements_data = data.pop('elements', [])
            elements = [DocumentElement(**e) for e in elements_data]
            doc = Document(elements=elements, **data)

        log.info("Document cache yüklendi: %s.toml (%d element)",
                 pdf_hash, len(doc.elements))
        return doc
    except Exception as e:
        log.warning("Document cache yükleme hatası: %s", e, exc_info=True)  # aday-66: traceback-koru
        return None


def _normalize_null_strings(data: Any) -> Any:
    """Eski cache'deki türü geçersiz null sentinel'lerini yalnız alan düzeyinde düzelt.

    Metin ve liste/hücre içindeki gerçek "null" sözcüğü asla dönüştürülmez.
    """
    if not isinstance(data, dict):
        return data
    result = dict(data)
    elements = result.get("elements")
    if isinstance(elements, list):
        result["elements"] = []
        for elem in elements:
            if isinstance(elem, dict):
                elem = dict(elem)
                for key in ("level", "headers", "rows", "items"):
                    if elem.get(key) == "null":
                        elem[key] = None
            result["elements"].append(elem)
    return result




def _parse_nested_list(s: str) -> list:
    """[[a, b], [c, d]] formatını parse et."""
    # Basit implementation
    result = []
    s = s.strip()
    if s.startswith('[') and s.endswith(']'):
        s = s[1:-1]
    # ]*[ ile böl
    import re as _re
    parts = _re.split(r'\],\s*\[', s)
    for part in parts:
        part = part.strip('[] ')
        cells = [c.strip().strip('"') for c in part.split(',') if c.strip()]
        result.append(cells)
    return result


# ============================================================================
# PYMUPDF4LLM PATCH (from old merged)
# ============================================================================

class Pymupdf4llmPatch:
    def __init__(self):
        self.available = PYMUPDF4LLM_AVAILABLE and PYMUPDF_AVAILABLE

    def to_markdown(self, pdf_path: str) -> str:
        if not self.available:
            raise ImportError("pymupdf4llm required")
        try:
            return pymupdf4llm.to_markdown(pdf_path)
        except (OSError, RuntimeError, ValueError) as e:
            log.warning("pymupdf4llm failed: %s", e)
            return self._fallback(pdf_path)

    def _fallback(self, pdf_path: str) -> str:
        if not PYMUPDF_AVAILABLE:
            raise ImportError("PyMuPDF required")
        doc = fitz.open(pdf_path)
        text_flags = fitz.TEXT_PRESERVE_WHITESPACE | fitz.TEXT_DEHYPHENATE
        pages = [page.get_text("text", flags=text_flags) for page in doc]
        doc.close()
        result = ""
        for i, p in enumerate(pages, 1):
            result += f"\n--- Sayfa {i} ---\n{p}"
        return result

    def read_pdf_enhanced(self, pdf_path: str) -> tuple[str, int]:
        """Gelişmiş PDF okuma — pymupdf4llm veya fallback."""
        if self.available:
            try:
                md = self.to_markdown(pdf_path)
                doc = fitz.open(pdf_path)
                page_count = len(doc)
                doc.close()
                return md, page_count
            except (OSError, RuntimeError, ValueError) as e:
                log.warning("Markdown parse başarısız: %s", e)
        # Fallback: doğrudan PyMuPDF
        if not PYMUPDF_AVAILABLE:
            raise ImportError("PyMuPDF required")
        doc = fitz.open(pdf_path)
        text_flags = fitz.TEXT_PRESERVE_WHITESPACE | fitz.TEXT_DEHYPHENATE
        pages = [f"\n--- Sayfa {i + 1} ---\n{p.get_text('text', flags=text_flags)}" for i, p in enumerate(doc)]
        doc.close()
        return "\n".join(pages), len(pages)


# ============================================================================
# TABLE SUPPORT (from old merged)
# ============================================================================

# ============================================================================
# RUNTIME PROTECTION LINUX (from old merged)
# ============================================================================

# ============================================================================
# PDF CACHE (from old merged / pdf_chat_cache_patch.py)
# ============================================================================

try:
    import diskcache as _diskcache_patch
    DISKCACHE_PATCH_AVAILABLE = True
except ImportError:
    DISKCACHE_PATCH_AVAILABLE = False

# DATA_DIR'e göre cache dizini — hardcoded göreceli yol kullanma
_cache_dir = Path(str(Path(DATA_DIR) / 'cache'))
_cache_dir.mkdir(exist_ok=True, parents=True)
try:
    _cache_dir.chmod(0o700)  # aday-64 (A1): önbellek yalnız kullanıcının
except OSError as e:
    log.warning("Cache dizin izni ayarlanamadı: %s", e)

if DISKCACHE_PATCH_AVAILABLE:
    _pdf_cache = _diskcache_patch.Cache(str(_cache_dir), size_limit=2 ** 30, eviction_policy='least-recently-used')
else:
    _pdf_cache = {}

_path_cache_lock = threading.Lock()


def _get_cache_key(path: str) -> str:
    path = str(Path(path))
    try:
        stat = os.stat(path)
        return hashlib.md5(f"{path}:{stat.st_mtime}:{stat.st_size}".encode(), usedforsecurity=False).hexdigest()
    except OSError:
        return hashlib.md5(path.encode(), usedforsecurity=False).hexdigest()


def _pdf_text_cache_identity(path: str):
    """Content-address the page cache without exposing the document/path."""
    from pdfchat_extraction_audit import _hash_pdf
    try:
        stat, digest = _hash_pdf(path, lambda: False)
    except RuntimeError as exc:
        raise RuntimeError('PDF okuma sırasında değişti; belgeyi yeniden açın.') from exc
    identity = hashlib.sha256(os.fsencode(path) + b"\0" + digest).hexdigest()
    return stat, digest, "pdf-pages-v4:json:" + identity


def read_pdf_cached(path: str) -> tuple[str, int]:
    """Read pages using a path-and-content key, rejecting changes while reading."""
    from pdfchat_extraction_audit import _hash_pdf
    path = str(Path(path))
    before, digest, cache_key = _pdf_text_cache_identity(path)
    try:
        with _path_cache_lock:
            ham = _pdf_cache.get(cache_key)
    except Exception:
        log.warning("PDF sayfa önbelleği okunamadı; PDF yeniden okunacak", exc_info=True)  # aday-66: traceback-koru
        ham = None
    # aday-64 (A1): değerler JSON-string — disk-cache'te pickle yok. Eski
    # v3/dict girdileri okunmaz (anahtar değişti; üzerine yazılır).
    cached_data = None
    if isinstance(ham, str):
        try:
            cached_data = json.loads(ham)
        except ValueError:
            cached_data = None
    if isinstance(cached_data, dict):
        candidate = (cached_data.get("text"), cached_data.get("pages"))
    else:
        candidate = None
    if (candidate and isinstance(candidate[0], str) and isinstance(candidate[1], int)
            and not isinstance(candidate[1], bool) and candidate[1] >= 0):
        try:
            _, final_digest = _hash_pdf(path, lambda: False, before)
        except RuntimeError as exc:
            raise RuntimeError('PDF okuma sırasında değişti; belgeyi yeniden açın.') from exc
        if final_digest != digest:
            raise RuntimeError('PDF okuma sırasında değişti; belgeyi yeniden açın.')
        return candidate

    if not PYMUPDF_AVAILABLE:
        raise RuntimeError("PDF motoru yok!")
    # Never cache failures as empty documents; preserve blank page boundaries.
    try:
        with fitz.open(path) as doc:
            if doc.is_encrypted:
                raise ValueError("PDF şifreli; şifresiz bir PDF kullanın")
            text_parts = [f"--- Sayfa {i + 1} ---\n{page.get_text()}"
                          for i, page in enumerate(doc)]
            text, pages = "\f".join(text_parts), len(doc)
        try:
            _, after_digest = _hash_pdf(path, lambda: False, before)
        except RuntimeError as exc:
            raise RuntimeError('PDF okuma sırasında değişti; belgeyi yeniden açın.') from exc
        if digest != after_digest:
            raise RuntimeError('PDF okuma sırasında değişti; belgeyi yeniden açın.')
    except (OSError, RuntimeError, ValueError) as e:
        log.error("PDF okuma hatasi: %s", e, exc_info=True)  # aday-66: traceback-koru
        raise

    with _path_cache_lock:
        kayit = json.dumps({"text": text, "pages": pages})
        if DISKCACHE_PATCH_AVAILABLE:
            try:
                _pdf_cache.set(cache_key, kayit, expire=86400 * 7)
            except Exception:
                log.warning("PDF sayfa önbelleği kaydedilemedi", exc_info=True)  # aday-66: traceback-koru
        else:
            _pdf_cache[cache_key] = kayit
    return text, pages


def invalidate_pdf_cache(path: str) -> None:
    """Invalidate the current content version; retain older user cache entries."""
    try:
        _, _, cache_key = _pdf_text_cache_identity(str(Path(path)))
    except (OSError, RuntimeError):
        return
    with _path_cache_lock:
        if DISKCACHE_PATCH_AVAILABLE:
            _pdf_cache.delete(cache_key)
        else:
            _pdf_cache.pop(cache_key, None)


def clear_pdf_cache() -> None:
    """Clear entire PDF cache."""
    with _path_cache_lock:
        _pdf_cache.clear()


# VNLP PATCH (from old merged)
# ============================================================================

class BaytLRU:
    """Bayt-bütçeli LRU önbellek (aday-36).

    Değerlerin toplam uzunluğu bütçeyi aşınca en eski kullanılmayan giriş
    düşer; get() erişim-yeniliğini tazeler. Render önbelleği için eski
    sınıf-düzeyi sayı-sınırlı dict'in yerine geçer (örnek-düzeyi + bayt-ölçekli).
    """

    def __init__(self, butce_bayt: int) -> None:
        from collections import OrderedDict
        self._butce = max(0, int(butce_bayt))
        self._kullanim = 0
        self._d: dict = OrderedDict()

    def get(self, key):
        v = self._d.get(key)
        if v is not None:
            self._d.move_to_end(key)
        return v

    def put(self, key, value) -> None:
        eski = self._d.pop(key, None)
        if eski is not None:
            self._kullanim -= len(eski)
        self._d[key] = value
        self._kullanim += len(value)
        # Tek giriş bütçeyi aşsa bile tutulur (en az bir öğe kalır); böylece
        # aşırı zoom'daki dev bir sayfa da cache-hit alır, tekrar render edilmez.
        while self._kullanim > self._butce and len(self._d) > 1:
            _, dusen = self._d.popitem(last=False)
            self._kullanim -= len(dusen)

    def temizle(self) -> None:
        self._d.clear()
        self._kullanim = 0

    def __len__(self) -> int:
        return len(self._d)

    def __contains__(self, key) -> bool:
        return key in self._d


class VNLPActivationResult:
    def __init__(self):
        self.should_activate = False
        self.reasons: list[str] = []
        self.use_deasciifier = False
        self.use_normalizer = False
        self.use_ner = True

    def __bool__(self):
        return self.should_activate


# ============================================================================
# MAC DETECTOR (from old merged)
# ============================================================================

# ============================================================================
# JSON TO TOML CONVERTER (from old merged - BUG FIXED: TOML_AVAILABLE defined)
# ============================================================================

class JsonToTomlConverter:
    @staticmethod
    def convert(json_path: str) -> bool:
        if not TOML_AVAILABLE:
            log.error("tomli_w not available for TOML conversion")
            return False
        try:
            with open(json_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            toml_path = json_path.rsplit('.', 1)[0] + '.toml'
            JsonToTomlConverter._clean_none(data)
            with open(toml_path, 'wb') as f:
                tomli_w.dump(data, f)
            os.remove(json_path)
            return True
        except Exception as e:
            log.error("Conversion error: %s", e, exc_info=True)  # aday-66: traceback-koru
            return False

    @staticmethod
    def _clean_none(d: Dict):
        for key, value in list(d.items()):
            if value is None:
                del d[key]
            elif isinstance(value, dict):
                JsonToTomlConverter._clean_none(value)


# ============================================================================
# PDF VISUAL VIEWER (Full version — PDF sayfalarını PNG olarak render eder)
# ============================================================================
if GUI_AVAILABLE:
    import base64

    def _ui_font(size: int = 11, weight: str = "normal") -> tuple[str, int, str]:
        if sys.platform == "win32":
            family = "Segoe UI"
        elif sys.platform == "darwin":
            family = "Helvetica Neue"
        else:
            family = "DejaVu Sans"
        return (family, size, weight)

    class PdfVisualViewer(ctk.CTkToplevel):
        """
        PDF'i gerçek görsel olarak render eden pencere.

        Mod A (tkinterweb kurulu): HTML içinde base64 PNG — kaydırma smooth.
        Mod B (fallback):          tk.Canvas üzerinde PhotoImage.

        Her iki modda:
          - Zoom  : kaydırıcı + Ctrl+Scroll
          - Sayfa : ◀ ▶, Page Up/Down, Ctrl+Sol/Sağ
          - Kapat : Escape
        """

        # Render önbelleği örnek-düzeyinde BaytLRU (aday-36); __init__'te kurulur.
        # Eski sınıf-düzeyi dict pencere kapanınca taşınıyor ve base64'ü bayt-
        # bütçesiz tutuyordu.

        def __init__(
            self,
            parent: tk.Misc,
            pdf_path: str,
            C: dict[str, str],
            start_page: int = 0,
        ) -> None:
            super().__init__(parent)

            if not PYMUPDF_AVAILABLE:
                from tkinter import messagebox
                messagebox.showerror(
                    "Hata",
                    "PDF motoru bulunamadı.\npip install pypdfium2",
                    parent=parent,
                )
                self.destroy()
                return

            self._pdf_path = pdf_path
            self._C = C
            self._current_page = start_page
            self._zoom = 1.5
            self._doc: Any = None
            self._total_pages = 0
            self._render_thread: threading.Thread | None = None
            # aday-90p: worker→ana-thread köprüsü — işçi-THREAD'DEN
            # self.after çağrısı Tkinter-tek-thread varsayımını çiğnerdi;
            # sonuç artık kuyruğa yazılır, poller ana-thread'de dağıtır
            self._render_sonuc: queue.SimpleQueue = queue.SimpleQueue()
            self._pending_render = False  # zoom/sayfa hızlı değişimde debounce
            self._shutting_down = False
            # aday-36: örnek-düzeyi + 64 MB bayt-bütçeli LRU.
            self._render_cache = BaytLRU(64 * 2**20)
            self._cache_lock = threading.Lock()
            self._doc_lock = threading.Lock()  # aday-53 (G6): render/kapanış yarışı
            # aday-88a: görsel-arama durumu (sarı-kutular iki-modda-da)
            self._arama_kilit = threading.Lock()
            self._arama_sonuclar: list[Any] = []
            self._arama_sayfa = -1
            self._arama_index = -1
            # aday-88b: seçim-durumu (Canvas-görüntüsünde sürükle→kelime)
            self._secim_modu = False
            self._secim_bas: tuple[int, int] | None = None
            self._secim_rect_id: int | None = None
            self._canvas_goruntu: tuple[int, int] = (40, 20)

            fname = Path(pdf_path).name
            self.title(f"PDF Görüntüleyici — {fname}")
            self.geometry("960x780")
            self.configure(fg_color=C["bg"])
            self.minsize(640, 480)

            # PDF aç
            try:
                self._doc = fitz.open(pdf_path)
                self._total_pages = len(self._doc)
            except (OSError, RuntimeError, ValueError) as e:
                from tkinter import messagebox
                messagebox.showerror("PDF Açılamadı", str(e), parent=parent)
                self.destroy()
                return

            # Sayfa sınırı kontrolü
            if start_page >= self._total_pages:
                self._current_page = 0

            self._build_ui()
            self._bind_keys()
            self.protocol("WM_DELETE_WINDOW", self._on_close)

            # İlk sayfayı render et
            self.after(50, self._schedule_render)
            # aday-90p: kuyruk-polleri ANA-thread'de (60ms; uygulama-deseni
            # _start_provider_key_check ile-aynı: SimpleQueue+after-zinciri)
            self.after(60, self._render_sonuc_pompala)

        def _build_ui(self) -> None:
            C = self._C

            # ── Toolbar ──
            toolbar = ctk.CTkFrame(self, fg_color=C["surface"], corner_radius=0, height=52)
            toolbar.pack(fill="x", side="top")
            toolbar.pack_propagate(False)

            left = ctk.CTkFrame(toolbar, fg_color="transparent")
            left.pack(side="left", padx=12, pady=8)

            # Sayfa navigasyon butonları
            ctk.CTkButton(
                left, text="◀", width=36, height=32,
                fg_color=C["surface2"], hover_color=C["surface3"],
                font=ctk.CTkFont(size=13, weight="bold"),
                command=lambda: self._change_page(-1),
            ).pack(side="left", padx=2)

            self._page_lbl = ctk.CTkLabel(
                left, text=f"1 / {self._total_pages}",
                font=ctk.CTkFont(size=11), text_color=C["text"], width=80,
            )
            self._page_lbl.pack(side="left", padx=6)

            ctk.CTkButton(
                left, text="▶", width=36, height=32,
                fg_color=C["surface2"], hover_color=C["surface3"],
                font=ctk.CTkFont(size=13, weight="bold"),
                command=lambda: self._change_page(1),
            ).pack(side="left", padx=2)

            # Sayfa numarası giriş
            ctk.CTkLabel(
                left, text="Git:", font=ctk.CTkFont(size=10),
                text_color=C["dim"],
            ).pack(side="left", padx=(16, 4))

            self._page_var = tk.StringVar(value="1")
            page_entry = ctk.CTkEntry(
                left, width=48, height=28, justify="center",
                font=ctk.CTkFont(size=11), textvariable=self._page_var,
            )
            page_entry.pack(side="left", padx=2)
            page_entry.bind("<Return>", self._go_to_page)

            # aday-88a: görsel-arama (sarı-kutular render'e baked — iki-modda-da)
            ctk.CTkLabel(
                left, text="Ara:", font=ctk.CTkFont(size=10), text_color=C["dim"],
            ).pack(side="left", padx=(16, 4))
            self._arama_var = tk.StringVar()
            self._arama_entry = ctk.CTkEntry(
                left, width=110, height=28, font=ctk.CTkFont(size=11),
                textvariable=self._arama_var, placeholder_text="kelime…",
            )
            self._arama_entry.pack(side="left", padx=2)
            self._arama_entry.bind("<Return>", self._pdf_ara)
            ctk.CTkButton(
                left, text="‹", width=26, height=28,
                fg_color=C["surface2"], hover_color=C["surface3"],
                font=ctk.CTkFont(size=12), command=lambda: self._arama_gecer(-1),
            ).pack(side="left", padx=(2, 0))
            self._arama_lbl = ctk.CTkLabel(
                left, text="0/0", font=ctk.CTkFont(size=10),
                text_color=C["dim"], width=44,
            )
            self._arama_lbl.pack(side="left", padx=2)
            ctk.CTkButton(
                left, text="›", width=26, height=28,
                fg_color=C["surface2"], hover_color=C["surface3"],
                font=ctk.CTkFont(size=12), command=lambda: self._arama_gecer(1),
            ).pack(side="left")

            # Zoom kontrolü
            zoom_sep = ctk.CTkFrame(toolbar, fg_color="transparent")
            zoom_sep.pack(side="left", padx=(20, 0))

            ctk.CTkLabel(
                zoom_sep, text="Zoom:", font=ctk.CTkFont(size=10),
                text_color=C["dim"],
            ).pack(side="left", padx=4)

            self._zoom_var = tk.DoubleVar(value=self._zoom)
            ctk.CTkSlider(
                zoom_sep,
                from_=0.5, to=3.5,
                variable=self._zoom_var,
                width=120,
                command=self._on_zoom_slide,
                button_color=C["accent"],
                progress_color=C["accent"],
            ).pack(side="left", padx=4)

            self._zoom_lbl = ctk.CTkLabel(
                zoom_sep, text="150%", font=ctk.CTkFont(size=10),
                text_color=C["dim"], width=40,
            )
            self._zoom_lbl.pack(side="left")

            # Sağ: durum ve kapat
            right = ctk.CTkFrame(toolbar, fg_color="transparent")
            right.pack(side="right", padx=12)

            self._status_lbl = ctk.CTkLabel(
                right, text="", font=ctk.CTkFont(size=10),
                text_color=C["dim"],
            )
            self._status_lbl.pack(side="left", padx=8)

            ctk.CTkButton(
                right, text="✕ Kapat", width=80, height=32,
                fg_color="transparent",
                hover_color=C["err"],
                border_color=C["border"],
                border_width=1,
                font=ctk.CTkFont(size=10),
                command=self._on_close,
            ).pack(side="left", padx=4)

            # aday-88b: web-modunda da kelime-seçimi — Seçim modu düğmesi
            # (canvas-görüntüsüne geçiş; html↔canvas aynı render-üstünden)
            if TKWEB_AVAILABLE:
                self._secim_btn = ctk.CTkButton(
                    right, text="✎ Seçim modu", width=104, height=32,
                    fg_color=C["surface2"], hover_color=C["surface3"],
                    border_color=C["border"], border_width=1,
                    font=ctk.CTkFont(size=10), command=self._secim_modu_degistir,
                )
                self._secim_btn.pack(side="left", padx=4)

            # ── İçerik alanı ──
            self._content_frame = ctk.CTkFrame(self, fg_color="#2b2b2b", corner_radius=0)
            self._content_frame.pack(fill="both", expand=True)

            self._web_viewer = False
            if TKWEB_AVAILABLE:
                try:
                    self._build_web_viewer()
                    self._web_viewer = True
                except (tk.TclError, ImportError, OSError, RuntimeError) as exc:
                    log.warning("tkinterweb başlatılamadı, canvas yedeği kullanılıyor: %s", exc)
                    for child in self._content_frame.winfo_children():
                        child.destroy()
                    self._build_canvas_viewer()
            else:
                self._build_canvas_viewer()
            # aday-88b: web-modunda da Seçim modu için gizli-canvas hazır
            if self._web_viewer:
                self._build_canvas_viewer(gizli=True)

        def _build_web_viewer(self) -> None:
            """tkinterweb HtmlFrame ile görüntüleyici."""
            self._html_frame = HtmlFrame(
                self._content_frame,
                messages_enabled=False,
                vertical_scrollbar=True,
                horizontal_scrollbar=True,
            )
            self._html_frame.pack(fill="both", expand=True)

        def _build_canvas_viewer(self, gizli: bool = False) -> None:
            """tk.Canvas tabanlı görüntüleyici (aday-88b: web-modunda gizli de kurulur)."""
            canvas_bg = "#2b2b2b"

            scroll_frame = tk.Frame(self._content_frame, bg=canvas_bg)
            if not gizli:
                scroll_frame.pack(fill="both", expand=True)
            self._canvas_container = scroll_frame

            self._canvas = tk.Canvas(
                scroll_frame,
                bg=canvas_bg,
                highlightthickness=0,
                cursor="crosshair",
            )
            vbar = tk.Scrollbar(scroll_frame, orient="vertical", command=self._canvas.yview)
            hbar = tk.Scrollbar(
                self._content_frame, orient="horizontal", command=self._canvas.xview
            )

            self._canvas.configure(
                yscrollcommand=vbar.set,
                xscrollcommand=hbar.set,
            )

            if not gizli:
                hbar.pack(side="bottom", fill="x")
                vbar.pack(side="right", fill="y")
                self._canvas.pack(side="left", fill="both", expand=True)
            else:
                # aday-89a: gizli-konteynerin İÇİNE de kur — mod-geçişi yalnız
                # konteyner-düzeyinde pack_forget/pack yapar; görüntü-unsurları
                # (canvas+çubuklar) buradan-maplanmadan konteyner-görünse bile
                # içi-boş-kalır (eski-dal pack-etmiyordu → sayfa-görünmüyordu).
                self._canvas.configure(width=10, height=10)
                hbar.pack(side="bottom", fill="x")
                vbar.pack(side="right", fill="y")
                self._canvas.pack(side="left", fill="both", expand=True)

            # aday-88b: kelime-seçim olayları (yalnız canvas-görünürken etkin)
            self._canvas.bind("<Button-1>", self._secim_basla)
            self._canvas.bind("<B1-Motion>", self._secim_surukle)
            self._canvas.bind("<ButtonRelease-1>", self._secim_bitir)

            # Canvas scroll (fare tekerleği)
            self._canvas.bind(
                "<MouseWheel>",
                lambda e: self._canvas.yview_scroll(int(-1 * (e.delta / 120)), "units"),
            )
            self._canvas.bind(
                "<Button-4>",
                lambda e: self._canvas.yview_scroll(-1, "units"),
            )
            self._canvas.bind(
                "<Button-5>",
                lambda e: self._canvas.yview_scroll(1, "units"),
            )

            self._canvas_image_ref: Any = None  # GC koruması

        def _bind_keys(self) -> None:
            self.bind("<Prior>", lambda _: self._change_page(-1))
            self.bind("<Next>", lambda _: self._change_page(1))
            self.bind("<Control-Left>", lambda _: self._change_page(-1))
            self.bind("<Control-Right>", lambda _: self._change_page(1))
            self.bind("<Escape>", lambda _: self._on_close())
            self.bind("<Control-plus>", lambda _: self._zoom_step(0.25))
            self.bind("<Control-equal>", lambda _: self._zoom_step(0.25))
            self.bind("<Control-minus>", lambda _: self._zoom_step(-0.25))

            # Ctrl + fare tekerleği → zoom
            self.bind("<Control-MouseWheel>", self._on_ctrl_scroll)
            self.bind("<Control-Button-4>", lambda _: self._zoom_step(0.15))
            self.bind("<Control-Button-5>", lambda _: self._zoom_step(-0.15))

        def _schedule_render(self, delay_ms: int = 0) -> None:
            """Render isteği planla — hızlı değişimlerde debounce uygular."""
            self._pending_render = True
            self.after(delay_ms, self._do_render_if_pending)

        def _do_render_if_pending(self) -> None:
            if not self._pending_render or self._shutting_down:
                return
            self._pending_render = False
            self._render_async()

        def _render_sonuc_pompala(self) -> None:
            """aday-90p: render-sonuç kuyruğunu ANA thread'de drenajlar.

            Worker thread'den self.after ÇAĞRILMAZ (Tkinter tek-thread
            varsayımı); uygulama-deseni (_start_provider_key_check):
            SimpleQueue + after-zinciri + kapanış-güvenliği.
            """
            try:
                if not bool(self.winfo_exists()):
                    return  # widget-ölü — zincir-susar
            except (RuntimeError, tk.TclError):
                log.debug("aday-90p: pompala-zinciri kapanışta bitti",
                          exc_info=True)
                return
            while True:
                try:
                    tur, yuk, sayfa = self._render_sonuc.get_nowait()
                except queue.Empty:
                    break
                try:
                    # aday-90p: dağıtım-istisnası zinciri-ÖLDÜRMESİN (kapanış-
                    # yarışı: kapatılmış-doc üzerinden okuma normaldir)
                    if tur == "ok":
                        self._display_b64(yuk, sayfa)
                    else:
                        self._set_status(f"✕ Hata: {yuk}")
                except (RuntimeError, tk.TclError, ValueError) as e:
                    log.debug("aday-90p: dağıtım kapanış-yarışı: %s", e)
            if self._shutting_down:
                return
            try:
                self.after(60, self._render_sonuc_pompala)
            except (RuntimeError, tk.TclError):
                log.debug("aday-90p: after-replan kapanış-yarışı",
                          exc_info=True)

        def _render_async(self) -> None:
            """Render'ı arka thread'de yap; sonuç KUYRUĞA yazılır.

            aday-90p: eskiden worker doğrudan Tk-after sıçraması yapıyordu
            (thread-güvensiz); dağıtım artık _render_sonuc_pompala'da
            (ana-thread).
            """
            page_num = self._current_page
            zoom = round(self._zoom, 2)
            pdf_path = self._pdf_path

            self._set_status("◔ Render ediliyor…")

            def worker() -> None:
                try:
                    b64 = self._render_page_to_b64(pdf_path, page_num, zoom)
                    if not self._shutting_down:
                        self._render_sonuc.put(("ok", b64, page_num))
                except (OSError, RuntimeError, ValueError) as exc:
                    log.exception("Render hatası: %s", exc)
                    if not self._shutting_down:
                        self._render_sonuc.put(("hata", exc, None))

            self._render_thread = threading.Thread(target=worker, daemon=True)
            self._render_thread.start()

        def _render_page_to_b64(self, pdf_path: str, page_num: int, zoom: float) -> str:
            """Sayfayı PNG olarak render et, base64 döndür (cache'li).

            aday-88a: arama-vurgusu render'e baked — cache-anahtarı vurgu-sayısını
            içerir (arama-değişimi-eski-önbellek-döndürmez; gezinme-re-render-
            gerektirmez).
            """
            with self._arama_kilit:
                _vurgu = (list(self._arama_sonuclar)
                          if self._arama_sayfa == page_num else [])
            cache_key = (pdf_path, page_num, zoom, len(_vurgu))

            with self._cache_lock:
                cached = self._render_cache.get(cache_key)
            if cached is not None:
                return cached

            # Render
            # aday-53 (G6): doc-erişimi doc-kilidiyle — kapanış yarışı yok
            with self._doc_lock:
                if self._doc is None:
                    raise RuntimeError("PDF dokümanı kapatıldı")
                mat = fitz.Matrix(zoom, zoom)
                page = self._doc[page_num]
                pix = page.get_pixmap(matrix=mat, alpha=False)
            png_bytes = pix.tobytes("png")
            if _vurgu:
                png_bytes = self._vurgula_png(png_bytes, _vurgu, zoom)
            b64 = base64.b64encode(png_bytes).decode("ascii")

            # Cache'e ekle — bayt bütçesi aşılırsa en eski kullanılmayan düşer
            with self._cache_lock:
                self._render_cache.put(cache_key, b64)

            log.debug(
                "Render: sayfa=%d zoom=%.2f boyut=%dx%d",
                page_num + 1, zoom, pix.width, pix.height,
            )
            return b64

        def _display_b64(self, b64: str, page_num: int) -> None:
            """Render sonucunu ekranda göster (aday-88b: Seçim modunda canvas)."""
            if self._shutting_down:
                return
            if self._web_viewer and not self._secim_modu:
                self._display_html(b64)
            else:
                self._display_canvas(b64)
            self._update_toolbar(page_num)
            self._set_status("")

        def _display_html(self, b64: str) -> None:
            """tkinterweb modunda göster.

            aday-89b: max-width kaldırıldı — tkinterweb max-width'i gerçekten
            uygulayıp görüntüyü pencere-genişliğine küçültüyordu: zoom arttıkça
            PNG daha-büyük-render-edilip daha-sert-küçülüyordu → görüntülenen
            satır-yüksekliği ~%130'da tavan yapıyor, okunaklık-iyileşmiyordu.
            Doğal-boyut gösterimi: zoom artışı gerçek büyüme + yatay-kaydırma
            (canvas-dalı-zaten-doğal-boyut). Probe: zoom2-1190px → xview(0,1)
            sıkışma; width-attrib-durulma-kanıtlı.
            """
            C = self._C
            html = (
                f'<html><body style="margin:0;padding:20px;'
                f'background:{C["bg"]};">'
                f'<img src="data:image/png;base64,{b64}">'
                f"</body></html>"
            )
            self._html_frame.load_html(html)

        def _display_canvas(self, b64: str) -> None:
            """Canvas fallback modunda göster."""
            photo = tk.PhotoImage(data=b64)

            canvas = self._canvas
            canvas.delete("all")

            # Pencere genişliğine göre ortalama (aday-89c: nw-çapası — eski
            # "n"-çapası görüntüyü (x,20)'nin ÜST-ORTASINA koyuyordu ama
            # _canvas_goruntu (x,20)'yi SOL-ÜST sanıyordu → seçim-formülü
            # ~sayfa-genişliği/2 kadar kaymış bölgeyi okuyordu → seçim-boş-
            # dönüyordu; probe-kanıtı 2026-11-16). nw-çapasıyla görüntü-sol-
            # kenarı == _canvas_goruntu[0] birebir.
            canvas.update_idletasks()
            cw = canvas.winfo_width()
            iw = photo.width()
            x = max(cw // 2 - iw // 2, 20)

            canvas.create_image(x, 20, anchor="nw", image=photo)
            canvas.configure(scrollregion=canvas.bbox("all"))
            self._canvas_goruntu = (x, 20)  # aday-88b: seçim-pdf-koordinat eşlemesi

            # GC koruması — referansı tut
            self._canvas_image_ref = photo

        def _change_page(self, delta: int) -> None:
            new = self._current_page + delta
            if 0 <= new < self._total_pages:
                self._current_page = new
                self._page_var.set(str(new + 1))
                self._schedule_render()
                self._arama_tazele()

        def _go_to_page(self, event: Any = None) -> None:
            try:
                num = int(self._page_var.get()) - 1
                if 0 <= num < self._total_pages:
                    self._current_page = num
                    self._schedule_render()
                    self._arama_tazele()
                else:
                    self._page_var.set(str(self._current_page + 1))
            except ValueError:
                self._page_var.set(str(self._current_page + 1))

        # ═════════ aday-88a: görsel-arama (sarı-kutular + gezinme) ═════════

        def _arama_tazele(self) -> None:
            """Sayfa-değişiminde aktif-aramayı yeni-sayfada yeniden dener."""
            if self._arama_var.get().strip():
                self.after(80, self._pdf_ara)

        def _pdf_ara(self, event: Any = None) -> None:
            """Görüntülenen-sayfada arama; sonuç-sarı-kutularla bake edilir."""
            if self._shutting_down:
                return
            metin = self._arama_var.get().strip()
            with self._arama_kilit:
                self._arama_sonuclar = []
                self._arama_sayfa = -1
                self._arama_index = -1
            if not metin:
                self._arama_lbl.configure(text="0/0")
                self._schedule_render()
                return
            try:
                with self._doc_lock:
                    if self._doc is None:
                        return
                    sonuc = list(self._doc[self._current_page].search_for(metin))[:500]
                with self._arama_kilit:
                    self._arama_sonuclar = sonuc
                    self._arama_sayfa = self._current_page
                    self._arama_index = 0 if sonuc else -1
                n = len(sonuc)
                self._arama_lbl.configure(text=f"1/{n}" if n else "0/0")
                if n:
                    self._set_status(f"» {n} eşleşme (sayfa {self._current_page + 1})")
                else:
                    self._set_status("» eşleşme yok")
                self._schedule_render()
            except Exception as exc:
                log.warning("Görsel-arama hatası: %s", exc)
                self._set_status("» arama yapılamadı")

        def _arama_gecer(self, yon: int) -> None:
            """Eşleşmeler arasında ilerler; canvas-görünümünde kaydırır."""
            with self._arama_kilit:
                n = len(self._arama_sonuclar)
                if not n:
                    self._set_status("» önce arama yapın (Enter)")
                    return
                self._arama_index = (self._arama_index + yon) % n
                idx = self._arama_index
                rect = self._arama_sonuclar[idx]
                sayfa = self._arama_sayfa
            self._arama_lbl.configure(text=f"{idx + 1}/{n}")
            self._set_status(f"» eşleşme {idx + 1}/{n} (sayfa {sayfa + 1})")
            try:
                if (not self._web_viewer or self._secim_modu) and rect is not None:
                    y = self._canvas_goruntu[1] + rect.y0 * self._zoom
                    bolge = self._canvas.bbox("all")
                    if bolge and bolge[3] > bolge[1]:
                        self._canvas.yview_moveto(max(0.0, y / (bolge[3] - bolge[1])))
            except Exception:
                # aday-88a: kaydırma best-effort — eşleşme-sayacı yine günceldir.
                log.debug("aday-88a arama-kaydırma yapılamadı", exc_info=True)

        def _vurgula_png(self, png_bytes: bytes, rects: list[Any], zoom: float) -> bytes:
            """PNG üzerine sarı-vurgu-kutuları çizer (PIL-yoksa-saf-sayfayı-döner)."""
            try:
                import io
                from PIL import Image, ImageDraw
            except Exception:
                return png_bytes  # Pillow-yok: kutusuz-görüntü (arama-yine-sayılır)
            try:
                temel = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
                katman = Image.new("RGBA", temel.size, (0, 0, 0, 0))
                ciz = ImageDraw.Draw(katman)
                for r in rects:
                    ciz.rectangle(
                        [r.x0 * zoom, r.y0 * zoom, r.x1 * zoom, r.y1 * zoom],
                        fill=(255, 200, 0, 80), outline=(255, 150, 0, 255), width=2,
                    )
                Image.alpha_composite(temel, katman).save(_bio := io.BytesIO(), "PNG")
                return _bio.getvalue()
            except Exception:
                return png_bytes  # vurgu best-effort — görüntü-asla-bozulmaz

        # ═════════ aday-88b: Canvas-seçim (sürükle→kelime→kopyala) ═════════

        def _secim_modu_degistir(self) -> None:
            """web↔canvas görüntü-geçişi; seçim yalnız canvas-görüntüsünde."""
            self._secim_modu = not self._secim_modu
            try:
                if self._secim_modu:
                    self._html_frame.pack_forget()
                    self._canvas_container.pack(fill="both", expand=True)
                    self._secim_btn.configure(text="▢ Görüntü modu")
                    self._set_status("✎ Seçim modu: sayfa üzerinde sürükleyin")
                else:
                    self._canvas_container.pack_forget()
                    self._html_frame.pack(fill="both", expand=True)
                    self._secim_btn.configure(text="✎ Seçim modu")
                    self._set_status("")
            except Exception as exc:
                log.warning("Seçim-modu geçişi başarısız: %s", exc)
            self._schedule_render()

        def _secim_basla(self, event: Any) -> None:
            if self._web_viewer and not self._secim_modu:
                return  # html-görünümü-görünür; canvas-gizli
            x = self._canvas.canvasx(event.x)
            y = self._canvas.canvasy(event.y)
            self._secim_bas = (x, y)
            if self._secim_rect_id is not None:
                self._canvas.delete(self._secim_rect_id)
            self._secim_rect_id = self._canvas.create_rectangle(
                x, y, x, y, outline="#f0a500", dash=(4, 3), width=2,
            )

        def _secim_surukle(self, event: Any) -> None:
            if self._secim_bas is None:
                return
            x = self._canvas.canvasx(event.x)
            y = self._canvas.canvasy(event.y)
            if self._secim_rect_id is not None:
                self._canvas.coords(self._secim_rect_id,
                                    self._secim_bas[0], self._secim_bas[1], x, y)

        def _secim_bitir(self, event: Any) -> None:
            bas = self._secim_bas
            self._secim_bas = None
            if bas is None:
                return
            if self._web_viewer and not self._secim_modu:
                return
            if self._secim_rect_id is not None:
                self._canvas.delete(self._secim_rect_id)
                self._secim_rect_id = None
            x = self._canvas.canvasx(event.x)
            y = self._canvas.canvasy(event.y)
            x0, x1 = sorted((bas[0], x))
            y0, y1 = sorted((bas[1], y))
            if x1 - x0 < 3 or y1 - y0 < 3:
                return
            ix, iy = self._canvas_goruntu
            zoom = self._zoom
            rect = fitz.Rect((x0 - ix) / zoom, (y0 - iy) / zoom,
                             (x1 - ix) / zoom, (y1 - iy) / zoom)
            metin = self._secim_metni(rect)
            if metin:
                self._secim_popup(metin, event)
            else:
                self._set_status("✎ seçimde metin bulunamadı")

        def _secim_metni(self, rect: fitz.Rect) -> str:
            """Seçim-dikdörtgeni ile kesişen kelimeleri okuma-sırasında döner."""
            try:
                with self._doc_lock:
                    if self._doc is None:
                        return ""
                    kelimeler = self._doc[self._current_page].get_text("words")
            except Exception:
                return ""
            secilen = []
            alan = max(0.01, rect.get_area())
            for w in kelimeler:
                wx0, wy0, wx1, wy1, kelime = w[0], w[1], w[2], w[3], w[4]
                kalan = fitz.Rect(wx0, wy0, wx1, wy1)
                kesis = rect & kalan
                if kesis.is_empty:
                    continue
                if kesis.get_area() >= 0.4 * max(0.01, kalan.get_area()):
                    secilen.append(((round(wy0, 1), wx0), kelime))
            secilen.sort()
            return " ".join(k for _, k in secilen).strip()

        def _secim_popup(self, metin: str, event: Any) -> None:
            """Seçim-pop: kopyala (aday-88b; çevir-entegrasyonu ayrı-aday)."""
            C = self._C
            pop = ctk.CTkToplevel(self)
            pop.title("Seçilen metin")
            pop.geometry("420x180")
            pop.configure(fg_color=C["surface"])
            pop.transient(self)
            try:
                pop.geometry(f"+{self.winfo_rootx() + event.x + 20}+"
                             f"{self.winfo_rooty() + event.y + 20}")
            except Exception:
                # aday-88b: konumlandırma best-effort — pop yine açılır.
                log.debug("aday-88b seçim-pop konumlandırması yapılamadı", exc_info=True)

            onizleme = metin[:300] + ("…" if len(metin) > 300 else "")
            ctk.CTkLabel(
                pop, text=onizleme, wraplength=380, justify="left",
                font=ctk.CTkFont(size=11), text_color=C["text"],
            ).pack(padx=14, pady=(14, 8), fill="x")

            def kopyala() -> None:
                self.clipboard_clear()
                self.clipboard_append(metin)
                self._set_status("» seçim panoya kopyalandı")
                pop.destroy()

            ctk.CTkButton(
                pop, text="Kopyala", width=140, height=30,
                fg_color=C["accent"], hover_color=C["accent_h"], command=kopyala,
            ).pack(pady=(0, 12))

        def _on_zoom_slide(self, value: float) -> None:
            self._zoom = round(float(value), 2)
            self._zoom_lbl.configure(text=f"{int(self._zoom * 100)}%")
            self._schedule_render(delay_ms=120)  # Kaydırma biterken bekle

        def _on_ctrl_scroll(self, event: Any) -> None:
            step = 0.15 if event.delta > 0 else -0.15
            self._zoom_step(step)

        def _zoom_step(self, step: float) -> None:
            new_zoom = round(max(0.5, min(3.5, self._zoom + step)), 2)
            if new_zoom != self._zoom:
                self._zoom = new_zoom
                self._zoom_var.set(new_zoom)
                self._zoom_lbl.configure(text=f"{int(new_zoom * 100)}%")
                self._schedule_render(delay_ms=80)

        def _update_toolbar(self, page_num: int) -> None:
            self._page_lbl.configure(text=f"{page_num + 1} / {self._total_pages}")
            self._page_var.set(str(page_num + 1))

        def _set_status(self, msg: str) -> None:
            if not self._shutting_down:
                self._status_lbl.configure(text=msg)

        def _on_close(self) -> None:
            self._shutting_down = True
            # aday-53 (G6): aktif render thread'i bitmeden doküman kapanmaz.
            _rt = getattr(self, "_render_thread", None)
            if _rt is not None and _rt.is_alive():
                _rt.join(timeout=5.0)
            # aday-36: pencere kapanınca render önbelleği serbest kalır.
            with self._cache_lock:
                self._render_cache.temizle()
            _kilit = getattr(self, "_doc_lock", None)
            if self._doc:
                try:
                    if _kilit is not None:
                        with _kilit:
                            self._doc.close()
                    else:
                        self._doc.close()
                except (OSError, RuntimeError, ValueError) as e:
                    log.warning("PDF dokümanı kapatılamadı: %s", e)
            self.destroy()

    def open_pdf_visual(
        parent: tk.Misc,
        pdf_path: str,
        C: dict[str, str],
        start_page: int = 0,
    ) -> PdfVisualViewer | None:
        """
        PDF görsel görüntüleyici penceresini aç.

        Parametreler
        -----------
        parent     : Tkinter üst pencere (App instance)
        pdf_path   : PDF dosyasının tam yolu
        C          : Renk paleti sözlüğü (C_DARK veya C_LIGHT)
        start_page : Açılışta gösterilecek sayfa (0-tabanlı)

        Dönüş
        -----
        PdfVisualViewer instance ya da None (hata durumunda)
        """
        if not PYMUPDF_AVAILABLE:
            from tkinter import messagebox
            messagebox.showerror(
                "Bağımlılık Eksik",
                "PDF motoru bulunamadı.\n\npip install pypdfium2",
                parent=parent,
            )
            return None

        if not Path(pdf_path).exists():
            from tkinter import messagebox
            messagebox.showerror(
                "Dosya Bulunamadı",
                f"PDF dosyası mevcut değil:\n{pdf_path}",
                parent=parent,
            )
            return None

        if not TKWEB_AVAILABLE:
            log.info(
                "tkinterweb bulunamadı — canvas fallback kullanılıyor. "
                "'pip install tkinterweb' ile daha iyi görüntü elde edilebilir."
            )

        try:
            viewer = PdfVisualViewer(parent, pdf_path, C, start_page=start_page)
            return viewer
        except Exception as exc:
            from tkinter import messagebox
            log.exception("PdfVisualViewer açılamadı: %s", exc)
            messagebox.showerror("Hata", f"Görüntüleyici açılamadı:\n{exc}", parent=parent)
            return None



# ============================================================================
# RICH RENDERER (Advanced Markdown Rendering for Chat Bubbles)
# ============================================================================
# Merged from rich_renderer.py
# Provides rich formatting: bold, italic, inline code, headings, code blocks (pygments),
# blockquotes, lists, horizontal rules + reuses existing table_support for tables.
#
# Main exported function: render_rich_bubble(bubble, markdown_text, colors, wrap, is_dark)
# Falls back gracefully if mistune or pygments are missing.
#
# This replaces/enhances the older render_blocks_in_bubble + plain CTkLabel path for AI messages.
# ============================================================================

"""
rich_renderer.py — PDF Chat için Gelişmiş Yanıt Render Motoru
═══════════════════════════════════════════════════════════════

Mevcut durum:
  • render_blocks_in_bubble → CTkLabel (düz metin, inline bold/italic yok)
  • Tablolar: table_support.py grid widget (iyi ama izole)
  • Kod bloğu: yok

Bu modül sonrasında:
  • **bold** / *italic* / `inline_code`  → Text tag'li CTkTextbox segmentleri
  • # Başlık (H1–H3)                     → Büyük renkli CTkLabel
  • ```kod```                            → Pygments renkli sözdizimi, kopyala düğmesi
  • > Alıntı                            → Sol çizgili renkli frame
  • - / 1. Madde listesi                → Nokta/numara prefixli satırlar
  • | Tablo |                           → table_support.build_table_widget (mevcut)
  • ---                                 → İnce yatay çizgi (ayraç)
  • Token sayıcı footer                  → Doğruluk badge + kaynak pinleri

KURULUM:
  pip install mistune pygments   (zaten kurulu)

ENTEGRASYON (pdf_chat_app_v44.py):
  from rich_renderer import render_rich_bubble

  # _render_msg_widget içinde:
  # ESKİ:
  if TABLE_SUPPORT_AVAILABLE and ui_role == "ai":
      render_blocks_in_bubble(bubble, content, _UI.chat_label, colors=C)
  else:
      _UI.chat_label(bubble, clean).pack(...)

  # YENİ:
  render_rich_bubble(bubble, content, colors=C, wrap=CONFIG.BUBBLE_WRAP_LENGTH)
"""


import re
import logging

log = logging.getLogger("pdfchat.rich_renderer")  # A17: pdfchat hiyerarşisine bağla

# A17 guard: Logger isimlendirme + propagation regression koruması
assert log.name.startswith("pdfchat."), \
    f"Logger 'pdfchat.' ile başlamalı, gerçek: {log.name!r}"
assert log.propagate is True, \
    f"Logger.propagate True olmalı (pdfchat handler'ına mesaj akışı için): {log.name}"

# ── Bağımlılık kontrolleri ────────────────────────────────────────

try:
    import customtkinter as ctk
    CTK_AVAILABLE = True
except ImportError:
    CTK_AVAILABLE = False
    log.warning("customtkinter yok — rich_renderer pasif")

try:
    import mistune
    # Table plugin: "| A | B |" syntax'ini AST table node'larına dönüştürür
    _md_parser = mistune.create_markdown(renderer="ast", plugins=["table"])
    MISTUNE_AVAILABLE = True
except ImportError:
    MISTUNE_AVAILABLE = False
    log.warning("mistune yok — _RichRenderer fallback pasif (tek textbox hâlâ çalışır)")
except Exception as e:
    # A13 fix: Sadece ImportError değil, tüm hataları yakala.
    # mistune 3.x'te "table" plugin adı değişebilir, KeyError/AttributeError fırlatabilir.
    # Bu durumda ImportError yakalamaz, modül import'u çöker.
    # Ama _render_all_in_single_textbox mistune KULLANMIYOR — regex tabanlı.
    # Bu yüzden MISTUNE_AVAILABLE=False yapıp devam et, uygulama çökmesin.
    MISTUNE_AVAILABLE = False
    _md_parser = None
    log.warning("mistune import hatası (%s: %s) — _RichRenderer pasif, tek textbox hâlâ çalışır", type(e).__name__, e, exc_info=True)  # aday-66: traceback-koru

try:
    from pygments import lex
    from pygments.lexers import get_lexer_by_name, TextLexer
    from pygments.token import Token, Comment, Keyword, Name, String, Number, Operator, Generic
    PYGMENTS_AVAILABLE = True
except ImportError:
    PYGMENTS_AVAILABLE = False
    log.warning("pygments yok — kod renklendirme pasif")

# table_support — konsolide tablo widget builder
# (Ayrı table_support.py dosyasına bağımlılık kaldırıldı — tüm işlevsellik aşağıda tanımlı)

@dataclass
class TextBlock:
    """Düz metin bloğu."""
    content: str


@dataclass
class TableBlock:
    """Markdown tablo bloğu."""
    header: list[str]
    rows: list[list[str]]
    raw_markdown: str = ""


# type alias
MessageBlock = TextBlock | TableBlock


def _is_table_row(line: str) -> bool:
    """Satır bir markdown tablo satırı mı?

    A16 fix: Eski kod `pipe_count < 2` ile reddediyordu — bu da 2 kolonlu
    loose tabloları (örn. 'Kolon1 | Kolon2') tanımıyordu. mistune 3.x
    table plugin bu formatı tanıyor ama A11 v3 regex tabanlı olduğu için
    kaçırıyordu.

    Fix: `pipe_count < 1` yap (en az 1 pipe yeter). Standart tablolar
    (| ... |) zaten 2+ pipe içerir, loose tablolar (Kolon1 | Kolon2)
    ise 1 pipe içerir — ikisi de artık tanınıyor.

    Risk: "Seçenek A | Seçenek B" gibi tek satırlık metinler de tablo
    satırı sayılır. Ama bu kozmetik — _render_table_aligned tek satırlık
    tabloyu düz metin gibi render eder, çökme yok.
    """
    stripped = line.strip()
    if not stripped:
        return False
    pipe_count = stripped.count("|")
    # A16: pipe_count < 2 yerine < 1 — 2 kolonlu loose tablolar için
    if pipe_count < 1:
        return False
    if re.match(r"^[\s|:\-]+$", stripped):
        return True
    if stripped.startswith("|") or stripped.endswith("|"):
        return True
    # A16: pipe_count >= 1 kontrolü (eskiden >= 2 idi)
    if pipe_count >= 1 and "|" in stripped:
        return True
    return False


def _is_separator_row(row: list[str]) -> bool:
    """Gerçek Markdown ayraç satırı; boş hücre veya düz metin ayraç değildir."""
    return bool(row) and all(re.fullmatch(r":?-{3,}:?", cell.strip()) for cell in row)


def _split_row(line: str) -> list[str]:
    """Tablo hücreleri; kaçırılmış dik çizgileri (\\|) hücre içinde koru."""
    stripped = line.strip()
    if stripped.startswith('|'):
        stripped = stripped[1:]
    if stripped.endswith('|') and not stripped.endswith(r'\|'):
        stripped = stripped[:-1]
    cells, chars, i = [], [], 0
    while i < len(stripped):
        if stripped[i] == '\\' and i + 1 < len(stripped) and stripped[i + 1] == '|':
            chars.append('|')
            i += 2
        elif stripped[i] == '|':
            cells.append(''.join(chars).strip())
            chars = []
            i += 1
        else:
            chars.append(stripped[i])
            i += 1
    cells.append(''.join(chars).strip())
    return cells


def _parse_table_lines(table_lines: list[str]) -> TableBlock | None:
    """Tabloyu satır kaybetmeden çöz; yalnız ikinci satırdaki ayraç atlanır."""
    if not table_lines:
        return None
    parsed_rows = []
    for idx, line in enumerate(table_lines):
        cells = _split_row(line)
        if idx == 1 and _is_separator_row(cells):
            continue
        parsed_rows.append(cells)
    if not parsed_rows:
        return None
    header = parsed_rows[0]
    rows = parsed_rows[1:]
    max_cols = max(len(header), max((len(r) for r in rows), default=0))
    header = header + [''] * (max_cols - len(header))
    rows = [r + [''] * (max_cols - len(r)) for r in rows]
    return TableBlock(header=header, rows=rows, raw_markdown='\n'.join(table_lines))


def parse_message_blocks(text: str) -> list[MessageBlock]:
    """Metin ve gerçek tabloları sırayla ayır; belirsiz satırları metin bırak.

    Markdown başlığı ve ayraç satırı veya iki açık | ... | satırı gerekir.
    Kod blokları içindeki dik çizgiler ve geçersiz tablo satırları aynen korunur.
    """
    if not text or not text.strip():
        return [TextBlock(content=text or '')]
    lines = text.split('\n')
    blocks: list[MessageBlock] = []
    pending: list[str] = []
    fence: str | None = None

    def flush_text() -> None:
        if pending:
            value = '\n'.join(pending)
            if value.strip():
                blocks.append(TextBlock(content=value))
            pending.clear()

    def outer_pipes(line: str) -> bool:
        line = line.strip()
        return line.startswith('|') and line.endswith('|') and len(_split_row(line)) >= 2

    i = 0
    while i < len(lines):
        line = lines[i]
        fence_match = re.match(r'^\s*(`{3,}|~{3,})', line)
        if fence_match:
            marker = fence_match.group(1)
            if fence is None:
                fence = marker
            elif marker[0] == fence[0] and len(marker) >= len(fence):
                fence = None
            pending.append(line)
            i += 1
            continue
        if fence is not None:
            pending.append(line)
            i += 1
            continue

        if i + 1 < len(lines) and _is_table_row(line) and _is_table_row(lines[i + 1]):
            header = _split_row(line)
            second = _split_row(lines[i + 1])
            standard = (not _is_separator_row(header) and _is_separator_row(second)
                        and len(header) == len(second))
            explicit_rows = (outer_pipes(line) and outer_pipes(lines[i + 1])
                             and not _is_separator_row(header) and not _is_separator_row(second))
            if standard or explicit_rows:
                table_lines = [line, lines[i + 1]]
                i += 2
                while i < len(lines) and _is_table_row(lines[i]):
                    table_lines.append(lines[i])
                    i += 1
                parsed = _parse_table_lines(table_lines)
                if parsed is not None:
                    flush_text()
                    blocks.append(parsed)
                else:
                    pending.extend(table_lines)
                continue
        pending.append(line)
        i += 1

    flush_text()
    return blocks or [TextBlock(content=text)]


_GRID_LINE_COLOR = "#2A2A40"
_GRID_LINE_WIDTH = 1


def _compute_column_widths(table: TableBlock, max_width: int = 80) -> list[int]:
    """Her sütun için minimum genişliği hesaplar."""
    num_cols = len(table.header)
    if num_cols == 0:
        return []
    max_lens = [0] * num_cols
    for c in range(num_cols):
        h_text = (table.header[c] or "").strip()
        max_lens[c] = max(max_lens[c], len(h_text))
    for row in table.rows:
        for c in range(min(num_cols, len(row))):
            cell_text = (row[c] or "").strip()
            max_lens[c] = max(max_lens[c], len(cell_text))
    min_col = 6
    clamped = [max(min_col, min(ml, max_width)) for ml in max_lens]
    total = sum(clamped)
    if total == 0:
        return [max_width // max(num_cols, 1)] * num_cols
    if total > max_width:
        scale = max_width / total
        clamped = [max(min_col, int(v * scale)) for v in clamped]
        diff = max_width - sum(clamped)
        for i in range(abs(diff)):
            idx = i % num_cols
            if diff > 0:
                clamped[idx] += 1
            elif clamped[idx] > min_col:
                clamped[idx] -= 1
    return clamped


def build_table_widget(
    parent,
    table: TableBlock,
    colors: dict[str, str],
    font_family: str | None = None,
) -> Any:
    """Parse edilmiş tabloyu CTkinter grid frame olarak oluşturur."""
    if not CTK_AVAILABLE:
        return None
    num_cols = len(table.header)
    if num_cols == 0:
        return None
    total_cells = num_cols * (len(table.rows) + 1)
    # X kaynakları: her CTk hücresi birden çok pixmap ayırır; 2 saatlik gerçek
    # oturumda 500 hücreye kadar grid'ler X_CreatePixmap BadAlloc ile çöktü.
    if total_cells > 150 or num_cols > 6:
        log.warning(
            "Tablo çok büyük/geniş (%d hücre, %d sütun). Kaydırılabilir metin görünümü kullanılıyor (X kaynak koruması).",
            total_cells, num_cols,
        )
        if font_family:
            fallback_font = ctk.CTkFont(family=font_family, size=11)
        else:
            fallback_font = ctk.CTkFont(family="Courier New", size=11)
        textbox = ctk.CTkTextbox(
            parent,
            height=min(400, max(120, total_cells * 2)),
            width=580,  # Eski hata: width verilmiyordu → CTkTextbox varsayılanı ~200px
            font=fallback_font,
            fg_color=colors.get("surface2", "#18182A"),
            text_color=colors.get("text", "#E8E8F2"),
            border_color=colors.get("border", "#2C2C40"),
            border_width=1,
            corner_radius=6,
        )
        textbox.insert("1.0", table.raw_markdown)
        textbox.configure(state="disabled")
        textbox.pack(fill="both", expand=True, padx=14, pady=4)
        return textbox
    grid_line_color = colors.get("border", _GRID_LINE_COLOR)
    header_bg = colors.get("surface3", "#1F1F35")
    row_even_bg = colors.get("surface3", "#1F1F35")
    row_odd_bg = colors.get("surface2", "#18182A")
    accent_color = colors.get("accent", "#7C6AF7")
    text_color = colors.get("text", "#E8E8F2")
    table_bg = colors.get("surface2", "#18182A")
    base_font_size = 11
    header_font_size = 12
    if font_family:
        header_font = ctk.CTkFont(family=font_family, size=header_font_size, weight="bold")
        cell_font = ctk.CTkFont(family=font_family, size=base_font_size)
    else:
        header_font = ctk.CTkFont(size=header_font_size, weight="bold")
        cell_font = ctk.CTkFont(size=base_font_size)
    col_widths = _compute_column_widths(table)
    _CHAR_PX = 7.5
    table_frame = ctk.CTkFrame(
        parent,
        fg_color=grid_line_color,
        corner_radius=6,
        border_width=1,
        border_color=grid_line_color,
    )
    grid_frame = ctk.CTkFrame(table_frame, fg_color=table_bg, corner_radius=0)
    grid_frame.pack(fill="both", expand=True, padx=1, pady=1)
    total_weight = sum(col_widths)
    column_labels = [[] for _ in range(num_cols)]
    for c in range(num_cols):
        # Sabit minimum genişlik dar pencerede son sütunları kesiyordu.
        grid_frame.grid_columnconfigure(c, weight=col_widths[c], uniform="col")
    current_row = 0
    for c, cell_text in enumerate(table.header):
        cell_text = cell_text.strip() if cell_text else ""
        cell_frame = ctk.CTkFrame(grid_frame, fg_color=header_bg, corner_radius=0)
        cell_frame.grid(row=current_row, column=c, padx=(0, _GRID_LINE_WIDTH),
                        pady=(0, _GRID_LINE_WIDTH), sticky="nsew")
        lbl = ctk.CTkLabel(
            cell_frame, text=cell_text, font=header_font, width=1,
            text_color=accent_color, anchor="w", justify="left",
            wraplength=max(int(col_widths[c] * _CHAR_PX) - 16, 30),
        )
        lbl.pack(padx=(8, 6), pady=(6, 5), anchor="w", fill="x")
        column_labels[c].append(lbl)
    current_row += 1
    for c in range(num_cols):
        sep = ctk.CTkFrame(grid_frame, fg_color=accent_color, height=2, corner_radius=0)
        sep.grid(row=current_row, column=c, padx=(0, _GRID_LINE_WIDTH), pady=0, sticky="ew")
    current_row += 1
    for r, row in enumerate(table.rows):
        row_bg = row_even_bg if r % 2 == 0 else row_odd_bg
        for c in range(num_cols):
            cell_text = row[c].strip() if c < len(row) and row[c] else ""
            cell_frame = ctk.CTkFrame(grid_frame, fg_color=row_bg, corner_radius=0)
            cell_frame.grid(row=current_row, column=c,
                            padx=(0, _GRID_LINE_WIDTH), pady=(0, _GRID_LINE_WIDTH),
                            sticky="nsew")
            lbl = ctk.CTkLabel(
                cell_frame, text=cell_text, font=cell_font, width=1,
                text_color=text_color, anchor="w", justify="left",
                wraplength=max(int(col_widths[c] * _CHAR_PX) - 16, 30),
            )
            lbl.pack(padx=(8, 6), pady=(4, 4), anchor="w", fill="x")
            column_labels[c].append(lbl)
        current_row += 1

    def reflow_columns(_event=None):
        try:
            # Pack kenar boşlukları ve hücrelerin yatay padding'i hesaba katılır.
            scale = parent._get_widget_scaling() if hasattr(parent, "_get_widget_scaling") else 1.0
            available = max(1, int(parent.winfo_width() / scale) - 34)
            for c, labels in enumerate(column_labels):
                wrap_px = max(1, int(available * col_widths[c] / total_weight) - 18)
                for label in labels:
                    if label.cget("wraplength") != wrap_px:
                        label.configure(wraplength=wrap_px)
        except tk.TclError:
            pass

    # parent başka resize dinleyicileri de taşıyabilir; onları değiştirme.
    parent.bind("<Configure>", reflow_columns, add="+")
    table_frame.after_idle(reflow_columns)
    return table_frame


def _strip_inline_markdown(text: str) -> str:
    """TextBlock metninden inline markdown işaretlerini temizle.
    (Sadece fallback yolu — mistune yoksa kullanılır.)
    """
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"\*(.*?)\*", r"\1", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"#{1,6}\s*", "", text)
    return text.strip()


def _fit_textbox_to_content(textbox, internal) -> None:
    """Resize a CTkTextbox after it is mapped and on actual width changes.

    Tk reports wrapped text dimensions incorrectly before its parent is mapped.
    ``ypixels`` includes wrapped lines, heading fonts and tag spacing. Tk uses
    device pixels while CTk's height is in logical pixels, so account for scaling.
    """
    import math
    state = {"job": None}

    def reflow():
        state["job"] = None
        try:
            if not textbox.winfo_exists() or not internal.winfo_ismapped() or internal.winfo_width() < 20:
                return
            internal.update_idletasks()
            # -update forces Tk to lay out even off-screen wrapped lines;
            # without it Tk may return a temporary underestimated pixel count.
            pixels = internal.count("1.0", "end", "update", "ypixels")
            pixels = pixels[0] if isinstance(pixels, (tuple, list)) else pixels
            if pixels is None or pixels <= 0:
                return
            scale = float(textbox._get_widget_scaling())
            if scale <= 0:
                scale = 1.0
            # Include CTk's border, text padding and a little breathing room.
            height = max(30, math.ceil(pixels / scale) + 14)
            # Extremely large messages remain scrollable instead of being cut off.
            cap = 30000
            overflow = height > cap
            height = min(height, cap)
            if overflow and not textbox._scrollbars_activated:
                textbox._scrollbars_activated = True
                textbox.after_idle(textbox._check_if_scrollbars_needed)
            if int(textbox.cget("height")) != height:
                textbox.configure(height=height)
        except (tk.TclError, AttributeError, ValueError, TypeError) as exc:
            log.debug("Metin yüksekliği hesaplanamadı: %s", exc)

    def schedule(_event=None):
        try:
            if state["job"] is not None:
                textbox.after_cancel(state["job"])
            state["job"] = textbox.after_idle(reflow)
        except tk.TclError:
            pass  # widget destroyed while a message was being removed

    def cancel_pending(_event=None):
        if state["job"] is not None:
            try:
                textbox.after_cancel(state["job"])
            except tk.TclError:
                pass
            state["job"] = None

    internal.bind("<Map>", schedule, add="+")
    internal.bind("<Configure>", schedule, add="+")
    internal.bind("<Destroy>", cancel_pending, add="+")
    schedule()


def _render_inline_markdown_label(
    parent,
    text: str,
    colors: dict[str, str],
    font_family: str | None = None,
    wrap: int = 580,
) -> Any:
    """Inline markdown'ı (bold/italic/code) parse edip tek bir CTkLabel'da gösterir.

    Tkinter Text widget tabanlı, böylece tag'lerle bold/italic/code renklendirme
    yapılabilir. Heading (#, ##) içeriyorsa boyut büyütülür.

    Liste öğeleri (- , *, • , 1.) için prefix korunur ve içerik indent edilir.

    **Önemli**: CTkTextbox.tag_configure YOK — içteki _textbox kullanılmalı.
    """
    if not CTK_AVAILABLE:
        return None

    # Liste öğesi tespiti — baştaki işaret
    # - , * , + , • , 1. , 2. gibi
    list_prefix = ""
    list_match = re.match(r'^(\s*)([-*+]|\•|\d+\.)\s+', text)
    if list_match:
        list_prefix = list_match.group(2) + " "
        text = text[list_match.end():]
        # İndent için prefix'i 2 boşlukla değiştir (görsel hizalama)
        indent = "  "  # 2 boşluk
    else:
        indent = ""

    # Heading tespiti — baştaki # işaretleri
    heading_level = 0
    stripped = text.lstrip()
    for i, c in enumerate(stripped):
        if c == "#" and i < 6:
            heading_level += 1
        elif c == " ":
            break
        else:
            heading_level = 0
            break
    if heading_level > 0:
        text = stripped[heading_level:].lstrip()

    # CTkTextbox kullan — Text widget tag'leri ile inline formatlama yapabilir
    text_widget = ctk.CTkTextbox(
        parent,
        fg_color="transparent",
        font=ctk.CTkFont(family=font_family, size=13) if font_family else ctk.CTkFont(size=13),
        text_color=colors.get("text", "#E8E8F2"),
        wrap="word",
        height=1,  # içeriğe göre büyüsün
        width=580,  # Eski hata: width verilmiyordu → CTkTextbox varsayılanı ~200px
        activate_scrollbars=False,  # kendi scroll'u yok — parent canvas scroll kullanır
    )

    # Tag'leri tanımla — CTkTextbox.tag_configure YOK!
    # Doğru erişim: text_widget._textbox.tag_configure(...)
    try:
        internal = text_widget._textbox  # gerçek tk.Text widget
    except AttributeError:
        # CTkTextbox yapısı değişmiş — render yapamayız, None döndür
        log.warning("CTkTextbox._textbox erişilemedi — inline render atlanıyor")
        text_widget.destroy()
        return None

    try:
        internal.configure(cursor="arrow")
        internal.tag_configure("bold", font=ctk.CTkFont(
            family=font_family or "default", size=13, weight="bold"
        ))
        internal.tag_configure("italic", font=ctk.CTkFont(
            family=font_family or "default", size=13, slant="italic"
        ))
        internal.tag_configure("code", font=ctk.CTkFont(
            family="Courier" if not font_family else font_family, size=12
        ), foreground=colors.get("accent", "#7c5cff"))
        if heading_level > 0:
            heading_size = max(11, 18 - heading_level * 2)
            internal.tag_configure("heading", font=ctk.CTkFont(
                family=font_family or "default", size=heading_size, weight="bold"
            ), foreground=colors.get("accent", "#7c5cff"))
        # Liste prefix'i için accent renkli bold
        if list_prefix:
            internal.tag_configure("list_prefix", font=ctk.CTkFont(
                family=font_family or "default", size=13, weight="bold"
            ), foreground=colors.get("accent", "#7c5cff"))
    except tk.TclError as e:
        log.warning("Tag configure hatası: %s", e)
        text_widget.destroy()
        return None

    text_widget.configure(state="normal")
    text_widget.delete("1.0", "end")

    # Liste prefix'i ekle (indent + prefix)
    if list_prefix:
        text_widget.insert("end", indent, ())
        text_widget.insert("end", list_prefix, ("list_prefix",))

    # Inline markdown parse — regex tabanlı, mistune'e bağımlılık yok
    # Sıra: bold (**) → italic (*) → inline code (`) → link [text](url)
    _INLINE_PATTERN = re.compile(
        r'(\*\*(.+?)\*\*)'         # group 1-2: bold
        r'|(\*(.+?)\*)'            # group 3-4: italic
        r'|(`([^`]+?)`)'           # group 5-6: code
        r'|(\[([^\]]+)\]\([^)]+\))'  # group 7-8: link
    )

    pos = 0
    for m in _INLINE_PATTERN.finditer(text):
        # Eşleşmeden önceki normal metni ekle
        if m.start() > pos:
            normal_text = text[pos:m.start()]
            tags = ("heading",) if heading_level > 0 else ()
            text_widget.insert("end", normal_text, tags)

        if m.group(1):  # bold
            tags = ("bold",)
            if heading_level > 0:
                tags = ("heading", "bold")
            text_widget.insert("end", m.group(2), tags)
        elif m.group(3):  # italic
            tags = ("italic",)
            if heading_level > 0:
                tags = ("heading", "italic")
            text_widget.insert("end", m.group(4), tags)
        elif m.group(5):  # code
            tags = ("code",)
            text_widget.insert("end", m.group(6), tags)
        elif m.group(7):  # link — sadece text göster
            tags = ("heading",) if heading_level > 0 else ()
            text_widget.insert("end", m.group(8), tags)
        pos = m.end()

    # Kalan normal metin
    if pos < len(text):
        tags = ("heading",) if heading_level > 0 else ()
        text_widget.insert("end", text[pos:], tags)

    text_widget.configure(state="disabled")

    # Widget henüz parent'a eklenmemiş olabilir; yükseklik görünür olunca ölçülür.
    _fit_textbox_to_content(text_widget, internal)

    return text_widget


def _render_table_aligned(internal, table_lines: list[str]) -> None:
    """Tablo satırlarını hizalı şekilde textbox'a ekle (A11 v3).

    Sütun genişliklerini hesaplar, her hücreyi pad'ler, monospace font
    ile hizalı görüntü sağlar. Header (separator'dan önceki satır) ve
    data satırları farklı tag'ler ile işaretlenir.

    Args:
        internal: tk.Text widget (textbox._textbox)
        table_lines: Tablo satırları listesi (| ... | formatı)
    """
    if not table_lines:
        return

    # Satırları hücrelere böl
    parsed_rows = []
    for line in table_lines:
        cells = _split_row(line)
        parsed_rows.append(cells)

    # Separator satırını tespit et (|---|---| formatı)
    sep_idx = -1
    for i, row in enumerate(parsed_rows):
        if _is_separator_row(row):
            sep_idx = i
            break

    # Sütun genişliklerini hesapla (separator hariç, en uzun hücre)
    if not parsed_rows:
        return
    max_cols = max(len(row) for row in parsed_rows)
    col_widths = [0] * max_cols
    for i, row in enumerate(parsed_rows):
        if i == sep_idx:
            continue  # separator genişlik hesabına girmez
        for j, cell in enumerate(row):
            if j < max_cols:
                col_widths[j] = max(col_widths[j], len(cell))

    # Hizalı satırları oluştur ve textbox'a ekle
    for i, row in enumerate(parsed_rows):
        # Hücreleri pad'le (sol hizalı)
        padded_cells = []
        for j in range(max_cols):
            cell = row[j] if j < len(row) else ""
            padded_cells.append(cell.ljust(col_widths[j]))

        # Satırı birleştir: | cell | cell | cell |
        aligned_line = "| " + " | ".join(padded_cells) + " |"

        if i == sep_idx:
            # Separator satırı — table_sep tag
            internal.insert("end", aligned_line + "\n", ("table_sep",))
        elif sep_idx >= 0 and i < sep_idx:
            # Header satırı (separator'dan önce)
            internal.insert("end", aligned_line + "\n", ("table_header",))
        else:
            # Data satırı
            internal.insert("end", aligned_line + "\n", ("table_row",))


def _render_all_in_single_textbox(
    bubble,
    markdown_text: str,
    colors: dict[str, str],
    wrap: int = 580,
    font_family: str | None = None,
) -> bool:
    """Tüm markdown içeriği TEK CTkTextbox'a render et — widget-per-block yok.

    A11 fix: _RichRenderer'ın widget-per-block pattern'i scroll zıplamasına
    neden oluyordu (her paragraf/liste öğesi için ayrı CTkLabel pack → her
    pack <Configure> tetikler → scroll hoplar).

    Bu fonksiyon tüm içeriği (heading, paragraph, list, code block, inline
    bold/italic/code) TEK bir CTkTextbox içine tag_configure ile render eder.
    Sadece TEK widget → scroll hesaplama bir kez → zıplama yok.

    Args:
        bubble: Parent bubble widget
        markdown_text: Markdown formatında AI yanıtı (tablo içerebilir)
        colors: Renk paleti dict
        wrap: Wrap genişliği (kullanılmıyor — CTkTextbox word-wrap kullanır)
        font_family: Font ailesi (None ise default)

    Returns:
        True: Başarılı render, False: Hata (çağıran fallback'e düşmeli)

    Note:
        A11 v2: Artık tabloları da destekler. Markdown tabloları (| ... | formatı)
        textbox içinde monospace font ile render edilir. Tablo widget'ı
        (build_table_widget) yerine textbox içine gömme — tek widget korunur.
    """
    if not CTK_AVAILABLE:
        log.warning("_render_all_in_single_textbox: CTK_AVAILABLE=False, fallback'e düşülüyor")
        return False

    # Tek CTkTextbox oluştur — tüm içerik buraya gider
    textbox = ctk.CTkTextbox(
        bubble,
        fg_color="transparent",
        font=ctk.CTkFont(family=font_family, size=13) if font_family else ctk.CTkFont(size=13),
        text_color=colors.get("text", "#E8E8F2"),
        wrap="word",
        height=1,  # içeriğe göre büyüsün
        width=580,  # Eski hata: width hiç verilmiyordu → CTkTextbox varsayılanı ~200px.
                    # Bu fonksiyon bubble'ın ASIL render yolu — önceki fix'ler
                    # yalnızca fallback/ikincil textbox'lara uygulanmıştı.
        activate_scrollbars=False,  # kendi scroll'u yok — parent canvas scroll kullanır
    )
    log.debug("_render_all_in_single_textbox: CTkTextbox oluşturuldu")

    # CTkTextbox.tag_configure YOK — içteki _textbox kullanılmalı
    try:
        internal = textbox._textbox  # gerçek tk.Text widget
    except AttributeError:
        log.warning("_render_all_in_single_textbox: CTkTextbox._textbox erişilemedi (AttributeError), fallback")
        textbox.destroy()
        return False
    log.debug("_render_all_in_single_textbox: internal _textbox erişildi")

    try:
        internal.configure(cursor="arrow")

        # Heading tag'leri (level 1-6)
        for level in range(1, 7):
            heading_size = max(11, 18 - (level - 1) * 2)
            internal.tag_configure(
                f"heading{level}",
                font=ctk.CTkFont(
                    family=font_family or "default", size=heading_size, weight="bold"
                ),
                foreground=colors.get("accent", "#7c5cff"),
                spacing3=6,  # heading sonrası boşluk
            )

        # Inline format tag'leri
        internal.tag_configure("bold", font=ctk.CTkFont(
            family=font_family or "default", size=13, weight="bold"
        ))
        internal.tag_configure("italic", font=ctk.CTkFont(
            family=font_family or "default", size=13, slant="italic"
        ))
        internal.tag_configure("code", font=ctk.CTkFont(
            family="Courier" if not font_family else font_family, size=12
        ), foreground=colors.get("accent", "#7c5cff"))
        internal.tag_configure("list_prefix", font=ctk.CTkFont(
            family=font_family or "default", size=13, weight="bold"
        ), foreground=colors.get("accent", "#7c5cff"))

        # Code block tag (``` ile çevrili)
        internal.tag_configure("code_block", font=ctk.CTkFont(
            family="Courier", size=12
        ), foreground=colors.get("text_dim", "#A0A0B0"),
            background=colors.get("code_bg", "#1E1E2E"),
            lmargin1=10, lmargin2=10, rmargin=10)

        # A11 v2: Tablo tag'leri — markdown tabloları textbox içinde render
        # Daha belirgin renkler — table_row default'tan farklı olmalı
        internal.tag_configure("table_header", font=ctk.CTkFont(
            family="Courier" if not font_family else font_family, size=12, weight="bold"
        ), foreground=colors.get("accent", "#7c5cff"),
            background=colors.get("surface", "#2A2A3E"),
            lmargin1=12, lmargin2=12, spacing1=2, spacing3=2)
        internal.tag_configure("table_row", font=ctk.CTkFont(
            family="Courier" if not font_family else font_family, size=12
        ), foreground=colors.get("text_dim", "#B0B0C0"),
            lmargin1=12, lmargin2=12)
        internal.tag_configure("table_sep", font=ctk.CTkFont(
            family="Courier" if not font_family else font_family, size=12
        ), foreground=colors.get("text_dimmer", "#606070"),
            lmargin1=12, lmargin2=12)

    except tk.TclError as e:
        log.warning("Tag configure hatası: %s", e)
        textbox.destroy()
        return False

    textbox.configure(state="normal")
    textbox.delete("1.0", "end")

    # Inline markdown parse pattern (mevcut _render_inline_markdown_label'dan)
    _INLINE_PATTERN = re.compile(
        r'(\*\*(.+?)\*\*)'         # group 1-2: bold
        r'|(\*(.+?)\*)'            # group 3-4: italic
        r'|(`([^`]+?)`)'           # group 5-6: code
        r'|(\[([^\]]+)\]\([^)]+\))'  # group 7-8: link
    )

    def _insert_inline(text_widget, text: str, extra_tags: tuple = ()):
        """Inline markdown'ı parse edip tag'lerle text_widget'a ekle."""
        pos = 0
        for m in _INLINE_PATTERN.finditer(text):
            if m.start() > pos:
                text_widget.insert("end", text[pos:m.start()], extra_tags)
            if m.group(1):  # bold
                text_widget.insert("end", m.group(2), extra_tags + ("bold",))
            elif m.group(3):  # italic
                text_widget.insert("end", m.group(4), extra_tags + ("italic",))
            elif m.group(5):  # code
                text_widget.insert("end", m.group(6), extra_tags + ("code",))
            elif m.group(7):  # link — sadece text göster
                text_widget.insert("end", m.group(8), extra_tags)
            pos = m.end()
        if pos < len(text):
            text_widget.insert("end", text[pos:], extra_tags)

    # Markdown satır satır işle — tek textbox'a topla
    lines = markdown_text.split("\n")
    in_code_block = False
    first_content = True
    pending_blank = False  # A21 fix: bkz. blank-line handling notu aşağıda
    # A11 v3: Tablo bloklarını grupla — hizalı render için sütun genişliklerini hesapla
    # Önce tablo bloklarını tespit et, her blok için sütun genişliklerini bul,
    # sonra hizalı string olarak textbox'a ekle.
    line_idx = 0
    while line_idx < len(lines):
        line = lines[line_idx]
        stripped = line.strip()

        # Code block başlangıcı/bitişi (```)
        if stripped.startswith("```"):
            if in_code_block:
                in_code_block = False
                if not first_content:
                    internal.insert("end", "\n")
            else:
                in_code_block = True
                if not first_content:
                    internal.insert("end", "\n")
                first_content = False
            line_idx += 1
            continue

        if in_code_block:
            # Code block içeriği — code_block tag ile
            internal.insert("end", line + "\n", ("code_block",))
            first_content = False
            line_idx += 1
            continue

        # Boş satır — paragraf arası boşluk
        # Eski hata: ardışık her boş satır ayrı ayrı "\n" olarak ekleniyordu —
        # kaynak metinde 3-10 ardışık boş satır varsa (LLM çıktısının sonuna
        # doğru sık görülür), hepsi tek tek render edilip "çok sayıda boş
        # satır" görünümüne yol açıyordu.
        #
        # A21 fix (2026-08-10): Yukarıdaki "fix" aslında SIFIR'a indiriyordu,
        # BİR'e değil. `internal.get("end-1c","end")` her zaman "\n" dönüyordu
        # (her paragraf satırı kendi sonuna zaten "\n" ekliyor — satır 9335),
        # yani koşul HİÇBİR ZAMAN True olmuyor, blank-line hiç render edilmiyordu.
        # Kanıt (gerçek CTk widget ile test): "Birinci paragraf.\n\n\n\n\nİkinci
        # paragraf." → çıktı "Birinci paragraf.\nİkinci paragraf." (paragraf
        # arası boşluk TAMAMEN kayboluyordu, çoğalmıyordu).
        # Fix: `pending_blank` flag ile — boş satır görülünce sadece işaretle,
        # bir SONRAKİ gerçek içerikten HEMEN ÖNCE (ve sadece bir kez) ekstra
        # "\n" ekle. Böylece ardışık N boş satır → tam olarak 1 paragraf
        # boşluğu (çoğalma yok, kaybolma yok).
        if not stripped:
            pending_blank = True
            line_idx += 1
            continue

        if first_content:
            first_content = False
        elif pending_blank:
            internal.insert("end", "\n")
        pending_blank = False

        # Heading tespiti: # ## ### ...
        heading_match = re.match(r'^(#{1,6})\s+(.+)$', stripped)
        if heading_match:
            level = len(heading_match.group(1))
            text = heading_match.group(2)
            tag = f"heading{min(level, 6)}"
            _insert_inline(internal, text, (tag,))
            internal.insert("end", "\n")
            line_idx += 1
            continue

        # Liste öğesi tespiti: - * + • 1. 2.
        list_match = re.match(r'^(\s*)([-*+]|\•|\d+\.)\s+(.+)$', line)
        if list_match:
            indent = list_match.group(1)
            prefix = list_match.group(2) + " "
            content = list_match.group(3)
            internal.insert("end", indent, ())
            internal.insert("end", prefix, ("list_prefix",))
            _insert_inline(internal, content)
            internal.insert("end", "\n")
            line_idx += 1
            continue

        # Normal paragraf — inline formatlama
        _insert_inline(internal, stripped)
        internal.insert("end", "\n")
        line_idx += 1

    # Yalnızca gösterilen metnin sonundaki boşlukları temizle. Ham yanıt,
    # geçmiş ve gerçek içerik değiştirilmez; kod/tablo içi boşluklar korunur.
    try:
        rendered = internal.get("1.0", "end-1c")
        trailing = len(rendered) - len(rendered.rstrip(" \t\r\n"))
        if trailing:
            internal.delete(f"end-1c-{trailing}c", "end-1c")
    except tk.TclError as exc:
        log.debug("Son boşluklar temizlenemedi: %s", exc)

    textbox.configure(state="disabled")
    textbox.pack(fill="x", padx=14, pady=4)
    _fit_textbox_to_content(textbox, internal)
    log.debug("Single textbox render: %d karakter (yükseklik görünürken ölçülür)", len(markdown_text))

    return True


def render_blocks_in_bubble(
    bubble,
    text: str,
    chat_label_fn: Callable,
    colors: dict[str, str],
    font_family: str | None = None,
) -> None:
    """AI yanıt metnini parse eder ve bubble içine text + table blokları olarak render eder.

    Fix 1b: Artık inline markdown (bold/italic/code) korunuyor —
    `_strip_inline_markdown` yerine `_render_inline_markdown_label` kullanılıyor.
    """
    blocks = parse_message_blocks(text)
    has_table = any(isinstance(b, TableBlock) for b in blocks)
    if not has_table:
        # Tablo yoksa — inline markdown'ı koruyarak render et
        if CTK_AVAILABLE:
            try:
                # Heading'leri satır satır işle — her heading ayrı label
                lines = text.split("\n")
                for line in lines:
                    if not line.strip():
                        continue
                    label = _render_inline_markdown_label(
                        bubble, line, colors, font_family=font_family
                    )
                    if label is not None:
                        label.pack(padx=14, pady=(6, 2), anchor="w", fill="x")
                    else:
                        # Fallback: düz metin
                        clean = _strip_inline_markdown(line)
                        lbl = chat_label_fn(bubble, clean)
                        if font_family:
                            try:
                                lbl.configure(font=ctk.CTkFont(family=font_family, size=12))
                            except tk.TclError:
                                pass
                        lbl.pack(padx=14, pady=(6, 2), anchor="w")
                return
            except (tk.TclError, RuntimeError) as e:
                log.warning("Inline render hatası, fallback: %s", e)
                # Hata durumunda düz metin fallback
                clean = _strip_inline_markdown(text)
                label = chat_label_fn(bubble, clean)
                if font_family and CTK_AVAILABLE:
                    try:
                        label.configure(font=ctk.CTkFont(family=font_family, size=12))
                    except tk.TclError as e2:
                        log.warning("label.configure hatası: %s", e2)
                label.pack(padx=14, pady=(10, 4), anchor="w")
                return
        # CTK yok — eski davranış
        clean = _strip_inline_markdown(text)
        label = chat_label_fn(bubble, clean)
        if font_family and CTK_AVAILABLE:
            try:
                label.configure(font=ctk.CTkFont(family=font_family, size=12))
            except tk.TclError as e:
                log.warning("label.configure hatası: %s", e)
        label.pack(padx=14, pady=(10, 4), anchor="w")
        return

    # Tablo varsa — her TextBlock için inline render, TableBlock için tablo widget
    for block in blocks:
        if isinstance(block, TextBlock):
            content = block.content.strip("\n")
            if not content.strip():
                continue
            # Tablo öncesi/sonrası metni tek parça göster: satır, kod ve
            # paragraflar korunur; yükseklik gerçek genişlikte hesaplanır.
            if CTK_AVAILABLE:
                try:
                    if _render_all_in_single_textbox(bubble, content, colors, font_family=font_family):
                        continue
                except (tk.TclError, RuntimeError) as e:
                    log.warning("Metin bloğu render hatası, düz metin gösteriliyor: %s", e)
            label = chat_label_fn(bubble, _strip_inline_markdown(content))
            label.pack(padx=14, pady=(4, 2), anchor="w", fill="x")
        elif isinstance(block, TableBlock):
            table_widget = build_table_widget(bubble, block, colors, font_family=font_family)
            if table_widget:
                table_widget.pack(padx=14, pady=(4, 4), anchor="w", fill="x")
            else:
                label = chat_label_fn(bubble, block.raw_markdown)
                label.pack(padx=14, pady=(4, 4), anchor="w")
    log.debug("Tablo render: %d tablo gösterildi",
              sum(1 for b in blocks if isinstance(b, TableBlock)))




# table_support konsolide — artık ayrı dosyaya gerek yok
TABLE_SUPPORT_AVAILABLE = True


# ── Renk ve font sabitleri ────────────────────────────────────────

# Pygments → CTk renk eşlemesi (dark theme, uygulamanın paleti ile uyumlu)
PYGMENTS_DARK: dict[Any, str] = {}  # Token türü → hex renk
PYGMENTS_LIGHT: dict[Any, str] = {}

def _build_pygments_palette() -> None:
    """Token türlerini uygulama renk paletine bağla."""
    global PYGMENTS_DARK, PYGMENTS_LIGHT
    if not PYGMENTS_AVAILABLE:
        return

    # Dark theme
    PYGMENTS_DARK = {
        Token:              "#E8E8F2",   # varsayılan metin
        Comment:            "#6B7280",   # gri yorum
        Keyword:            "#C792EA",   # mor keyword
        Keyword.Declaration: "#82AAFF",  # mavi def/class
        Keyword.Namespace:  "#F07178",   # kırmızı import
        Name.Builtin:       "#FFCB6B",   # sarı builtin
        Name.Function:      "#82AAFF",   # mavi fonksiyon
        Name.Class:         "#FFCB6B",   # sarı sınıf
        Name.Decorator:     "#F78C6C",   # turuncu dekoratör
        String:             "#C3E88D",   # yeşil string
        Number:             "#F78C6C",   # turuncu sayı
        Operator:           "#89DDFF",   # açık mavi operator
        Generic.Error:      "#F07178",   # kırmızı hata
    }
    # Light theme
    PYGMENTS_LIGHT = {
        Token:              "#1E1E3F",
        Comment:            "#7C8799",
        Keyword:            "#7B00D4",
        Keyword.Declaration: "#2060D0",
        Keyword.Namespace:  "#C00020",
        Name.Builtin:       "#B07800",
        Name.Function:      "#2060D0",
        Name.Class:         "#B07800",
        Name.Decorator:     "#C06000",
        String:             "#3A8A00",
        Number:             "#C06000",
        Operator:           "#0080A0",
        Generic.Error:      "#C00020",
    }

_build_pygments_palette()


# ── Yardımcı: render_blocks_in_bubble için label fabrikası ──────

def _fallback_label_fn(colors: dict):
    """render_blocks_in_bubble'a verilmek üzere basit label fabrikası.

    render_rich_bubble tablo fallback'inde kullanılır — _UI.chat_label
    bağımlılığını ortadan kaldırır.
    """
    def _make_label(parent, text: str):
        if not CTK_AVAILABLE:
            return None
        lbl = ctk.CTkLabel(
            parent, text=text,
            font=ctk.CTkFont(size=13),
            text_color=colors.get("text", "#E8E8F2"),
            justify="left", anchor="w", wraplength=560,
        )
        return lbl
    return _make_label


# ── Ana render fonksiyonu ─────────────────────────────────────────

def render_rich_bubble(
    bubble,
    markdown_text: str,
    colors: dict[str, str],
    wrap: int = 580,
    is_dark: bool = True,
) -> None:
    """
    Markdown metni CTk widget ağacı olarak bubble içine render eder.

    Desteklenen elementler:
      • H1 / H2 / H3 başlıklar
      • **bold**, *italic*, `inline code`
      • ```dil ... ``` kod blokları (Pygments sözdizim renklendirmesi)
      • > alıntı blokları
      • - / * / + noktalı liste, 1. 2. numaralı liste
      • | tablo | (mistune table plugin + build_table_widget)
      • --- yatay çizgi
      • Normal paragraflar

    Hibrit render stratejisi:
      1. Metin çok uzunsa (>2000 karakter) ve parse_message_blocks tablo içeriyorsa
         → render_blocks_in_bubble ile tam tablo desteği (scroll-stabil)
      2. Aksi halde → mistune AST + _RichRenderer (zengin formatlama)

    Args:
        bubble:        CTkFrame (mesaj balonu)
        markdown_text: AI yanıt metni (ham markdown)
        colors:        Uygulama renk paleti (C dict)
        wrap:          Metin sarma genişliği (piksel)
        is_dark:       True → dark theme renkleri
    """
    if not CTK_AVAILABLE or not bubble:
        return

    if not markdown_text or not markdown_text.strip():
        return

    # ── A11 v3 fix: Tek CTkTextbox render — mistune GEREKMEZ ──
    # _render_all_in_single_textbox regex tabanlıdır, mistune bağımlılığı yoktur.
    # Eski kod: MISTUNE_AVAILABLE kontrolü yapıp _render_plain'e düşüyordu.
    # Bu, mistune import hatası durumunda tabloların markdown olarak görünmesine sebep oluyordu.
    # Fix: mistune kontrolünü kaldır — tek textbox regex ile çalışır.
    # Mistune sadece _RichRenderer fallback için gerekir (o da zaten A11 ile deprece edildi).

    # Fix: _render_all_in_single_textbox tabloyu Courier monospace TEXT olarak
    # basıyor — gerçek hücre/border'lı tablo widget'ı değil. Bu, "tablolar
    # render edilmiyor" şikayetinin asıl sebebiydi: gerçek tablo widget yolu
    # (render_blocks_in_bubble/build_table_widget) hemen hiç tetiklenmiyordu
    # çünkü single-textbox neredeyse hiç False dönmüyordu.
    # Fix: Mesaj gerçek bir markdown tablosu içeriyorsa VE table_support
    # mevcutsa, önce gerçek grid widget'ı dene. Tablo yoksa (veya
    # table_support yoksa) eski scroll-stabil tek-textbox yoluna devam et.
    _has_real_table = False
    if TABLE_SUPPORT_AVAILABLE:
        try:
            _blocks = parse_message_blocks(markdown_text)
            _has_real_table = any(isinstance(b, TableBlock) for b in _blocks)
        except Exception as e:
            log.warning("Tablo ön-kontrolü başarısız, single-textbox yoluna devam: %s", e, exc_info=True)  # aday-66: traceback-koru

    if _has_real_table:
        existing_children = set(bubble.winfo_children())
        try:
            render_blocks_in_bubble(bubble, markdown_text, _fallback_label_fn(colors), colors=colors)
            log.info("Tablo tespit edildi → gerçek grid widget render edildi (%d char)", len(markdown_text))
            return
        except Exception as e:
            log.warning("render_blocks_in_bubble hatası, single-textbox'a düşülüyor: %s", e, exc_info=True)  # aday-66: traceback-koru
            for child in bubble.winfo_children():
                if child not in existing_children:
                    child.destroy()

    # A11 v3: Tek textbox dene — tablosuz içerik için scroll-stabil hızlı yol
    if _render_all_in_single_textbox(bubble, markdown_text, colors, wrap):
        log.info("Single textbox render: %d char → 1 widget (scroll-stable)", len(markdown_text))
        return

    # Fallback: single textbox başarısız olduysa eski yola düş
    log.warning("Single textbox render başarısız, fallback'e düşülüyor")

    # Eğer mistune varsa _RichRenderer dene
    if MISTUNE_AVAILABLE:
        try:
            ast_nodes = _md_parser(markdown_text)
            renderer = _RichRenderer(bubble, colors, wrap, is_dark)
            renderer.render_nodes(ast_nodes)
            log.debug("Rich render: _RichRenderer fallback kullanıldı")
            return
        except Exception as e:
            log.warning("RichRenderer hatası: %s", e, exc_info=True)  # aday-66: traceback-koru

    # Son çare: tablo kontrolü — tablo varsa render_blocks_in_bubble
    if TABLE_SUPPORT_AVAILABLE:
        try:
            blocks = parse_message_blocks(markdown_text)
            has_table = any(isinstance(b, TableBlock) for b in blocks)
            if has_table:
                render_blocks_in_bubble(bubble, markdown_text, _fallback_label_fn(colors), colors=colors)
                log.debug("Tablo tespit edildi → render_blocks_in_bubble (fallback mod)")
                return
        except Exception as e:
            log.warning("Tablo kontrol hatası, _RichRenderer'e devam: %s", e, exc_info=True)  # aday-66: traceback-koru

    # Normal rich render (mistune AST + _RichRenderer)
    # Fix: Render sırasında geometry propagation'ı durdur
    # Her pack()/grid() çağrısı parent canvas'ın <Configure> tetikler ve
    # scroll hoplamasına neden olur. pack_propagate(False) ile render sırasında
    # bubble büyümez, render bitince tek update_idletasks() ile gerçek boyut.
    try:
        bubble.pack_propagate(False)
        bubble.grid_propagate(False)
    except (tk.TclError, AttributeError):
        pass  # CTkFrame değilse veya widget yok edilmişse atla

    try:
        ast_nodes = _md_parser(markdown_text)
        renderer = _RichRenderer(bubble, colors, wrap, is_dark)

        # Render süresi ölç
        import time as _render_time
        _render_t0 = _render_time.perf_counter()
        renderer.render_nodes(ast_nodes)
        _render_elapsed = (_render_time.perf_counter() - _render_t0) * 1000

        # Log: render istatistikleri (node sayısı, widget sayısı, süre)
        elem_count = len(ast_nodes) if isinstance(ast_nodes, list) else 0
        widget_count = len(bubble.winfo_children()) if bubble.winfo_exists() else 0
        log.info("Rich render: %d AST node, %d char → %d widget, %.0fms",
                 elem_count, len(markdown_text), widget_count, _render_elapsed)

    except tk.TclError as e:
        log.warning("Rich render hata, fallback: %s", e)
        _render_plain(bubble, markdown_text, colors, wrap)
    except Exception as e:
        log.error("Rich render beklenmedik hata: %s", e, exc_info=True)  # aday-66: traceback-koru
        _render_plain(bubble, markdown_text, colors, wrap)
    finally:
        # Her durumda propagation'ı geri aç
        try:
            bubble.pack_propagate(True)
            bubble.grid_propagate(True)
            bubble.update_idletasks()  # tek seferde gerçek boyutu hesapla
        except (tk.TclError, AttributeError):
            pass


# ── Render sınıfı ─────────────────────────────────────────────────

class _RichRenderer:
    """
    mistune AST → CTk widget ağacı dönüştürücü.
    Her blok tipi için ayrı _render_X metodu.
    """

    def __init__(self, parent, colors: dict, wrap: int, is_dark: bool):
        self._parent = parent
        self._c = colors
        self._wrap = wrap
        self._dark = is_dark
        self._pygments_colors = PYGMENTS_DARK if is_dark else PYGMENTS_LIGHT
        self._list_depth = 0

    # ── Giriş noktası ──────────────────────────────────────────

    def render_nodes(self, nodes: list) -> None:
        for node in nodes:
            if not isinstance(node, dict):
                continue
            t = node.get("type", "")
            if t == "blank_line":
                self._spacer(4)
            elif t == "heading":
                self._render_heading(node)
            elif t == "paragraph":
                self._render_paragraph(node)
            elif t == "block_code":
                self._render_code_block(node)
            elif t == "block_quote":
                self._render_blockquote(node)
            elif t == "list":
                self._render_list(node)
            elif t == "table":
                self._render_table(node)
            elif t == "thematic_break":
                self._render_hr()
            elif t in ("html", "raw_html"):
                pass  # HTML güvenlik gereği atla
            else:
                # Bilinmeyen blok — paragraph gibi davran
                raw = node.get("raw", "")
                if raw.strip():
                    self._render_text_label(raw, colors_override=None)

    # ── Heading ───────────────────────────────────────────────

    def _render_heading(self, node: dict) -> None:
        level = node.get("attrs", {}).get("level", 1)
        text = self._collect_text(node.get("children", []))

        size_map = {1: 18, 2: 15, 3: 13}
        size = size_map.get(level, 13)

        accent = self._c.get("accent", "#7C6AF7")
        green  = self._c.get("green",  "#38D9A9")
        text_c = self._c.get("text",   "#E8E8F2")
        color_map = {1: accent, 2: green, 3: text_c}
        color = color_map.get(level, text_c)

        # H1: accent renk çizgisi altında
        if level == 1:
            frame = ctk.CTkFrame(self._parent, fg_color="transparent")
            frame.pack(fill="x", padx=14, pady=(10, 2))
            ctk.CTkLabel(
                frame, text=text,
                font=ctk.CTkFont(size=size, weight="bold"),
                text_color=color, anchor="w", justify="left",
            ).pack(fill="x")
            ctk.CTkFrame(frame, height=2, fg_color=accent, corner_radius=1).pack(
                fill="x", pady=(3, 0)
            )
        else:
            prefix = "▌ " if level == 2 else "• "
            ctk.CTkLabel(
                self._parent,
                text=prefix + text,
                font=ctk.CTkFont(size=size, weight="bold"),
                text_color=color,
                anchor="w", justify="left",
                wraplength=self._wrap,
            ).pack(fill="x", padx=14, pady=(8, 2))

    # ── Paragraph ─────────────────────────────────────────────

    def _render_paragraph(self, node: dict) -> None:
        children = node.get("children", [])
        if not children:
            return

        # Paragraf içinde inline varyasyon var mı?
        has_inline = any(
            c.get("type") in ("strong", "emphasis", "codespan", "link")
            for c in children
        )

        if has_inline:
            self._render_inline_textbox(children)
        else:
            text = self._collect_text(children)
            if text.strip():
                self._render_text_label(text)

    def _render_inline_textbox(self, children: list) -> None:
        """
        Bold/italic/code span içeren paragrafı CTkTextbox + tag sistemi ile render et.
        CTkTextbox, Tkinter tag'leri destekler → renk + font değişimi mümkün.
        """
        text_c  = self._c.get("text",    "#E8E8F2")
        accent  = self._c.get("accent",  "#7C6AF7")
        code_bg = self._c.get("surface2","#18182A")

        # Eski hata: height, karakter sayısından tahmin ediliyordu
        # (len(total_text)//70) ve 300px'te sabitleniyordu — gerçek word-wrap
        # genişliğini hesaba katmadığı ve uzun paragrafları kestiği için iç
        # scrollbar'a yol açıyordu. Fix: _render_all_in_single_textbox ile
        # aynı yöntem — widget pack edildikten SONRA update_idletasks +
        # displaylines sayımı + font metrics ile piksel yükseklik hesabı.
        tb = ctk.CTkTextbox(
            self._parent,
            height=1,  # içeriğe göre büyüsün
            width=580,  # Eski hata: width verilmiyordu → CTkTextbox varsayılanı ~200px
            font=ctk.CTkFont(size=13),
            fg_color="transparent",
            text_color=text_c,
            border_width=0,
            wrap="word",
            activate_scrollbars=False,  # kendi scroll'u yok — parent canvas scroll kullanır
        )
        tb.pack(fill="x", padx=14, pady=(4, 2))

        # Tkinter tag tanımları
        internal = tb._textbox  # gerçek tk.Text widget
        internal.configure(cursor="arrow")
        internal.tag_configure("bold",    font=("", 13, "bold"))
        internal.tag_configure("italic",  font=("", 13, "italic"))
        internal.tag_configure("bold_italic", font=("", 13, "bold italic"))
        internal.tag_configure(
            "code",
            font=("Courier New", 12),
            foreground=accent,
            background=code_bg,
        )
        internal.tag_configure("normal",  font=("", 13))

        def insert(text: str, *tags):
            tb.insert("end", text)
            if tags:
                # Tag'i son eklenen metne uygula
                end_idx = internal.index("end-1c")
                start_idx = f"end-{len(text)+1}c"
                try:
                    internal.tag_add(tags[0], start_idx, end_idx)
                except Exception as e:
                    log.warning("internal.tag_add(tags[0], start_idx, end_idx): %s", e, exc_info=True)  # aday-66: traceback-koru

        self._render_inline_children(children, insert)
        tb.configure(state="disabled")

        # Yüksekliği içeriğe göre ayarla — CTkTextbox height PİKSEL cinsinden!
        # displaylines = word-wrap dahil GÖRÜNEN satır sayısı (mantıksal 

        # sayısından farklı — uzun satırlar sarılınca daha çok satır olur).
        try:
            tb.update_idletasks()
            try:
                count_result = internal.count("1.0", "end-1c", "displaylines")
                display_lines = count_result if isinstance(count_result, int) else (count_result[0] if count_result else 1)
            except (tk.TclError, AttributeError):
                display_lines = int(internal.index("end-1c").split(".")[0])
            display_lines = max(1, display_lines)

            # Trailing newline savunması (inline textbox)
            try:
                last_char = internal.get("end-2c")
                if last_char == "\n" and display_lines > 1:
                    display_lines -= 1
            except tk.TclError:
                pass

            try:
                from tkinter import font as tkfont
                font_tuple = internal.cget("font")
                if isinstance(font_tuple, str):
                    f = tkfont.Font(name=font_tuple, exists=True)
                else:
                    f = tkfont.Font(font=font_tuple)
                line_height_px = f.metrics("linespace")
            except (tk.TclError, AttributeError, ValueError, ImportError):
                line_height_px = 22  # fallback: 13pt font için ~22px

            height_px = display_lines * line_height_px + 5
            height_px = max(30, min(3000, height_px))
            tb.configure(height=height_px)
            tb.update_idletasks()
        except (tk.TclError, ValueError):
            pass

    def _render_inline_children(self, children: list, insert_fn: Callable) -> None:
        """İnline node'ları özyinelemeli işle."""
        for child in children:
            t = child.get("type", "")
            if t == "text":
                insert_fn(child.get("raw", ""), "normal")
            elif t == "softbreak":
                insert_fn(" ", "normal")
            elif t == "linebreak":
                insert_fn("\n", "normal")
            elif t == "strong":
                sub = child.get("children", [])
                # Bold içinde italic var mı?
                if any(c.get("type") == "emphasis" for c in sub):
                    for c in sub:
                        if c.get("type") == "emphasis":
                            insert_fn(self._collect_text(c.get("children", [])), "bold_italic")
                        else:
                            insert_fn(self._collect_text(c.get("children", [c])), "bold")
                else:
                    insert_fn(self._collect_text(sub), "bold")
            elif t == "emphasis":
                sub = child.get("children", [])
                if any(c.get("type") == "strong" for c in sub):
                    insert_fn(self._collect_text(sub), "bold_italic")
                else:
                    insert_fn(self._collect_text(sub), "italic")
            elif t == "codespan":
                insert_fn(f" {child.get('raw', '')} ", "code")
            elif t == "link":
                url = child.get("attrs", {}).get("url", "")
                label = self._collect_text(child.get("children", [])) or url
                insert_fn(label, "normal")  # basit link metni
            else:
                raw = child.get("raw", "")
                if raw:
                    insert_fn(raw, "normal")

    # ── Kod Bloğu ─────────────────────────────────────────────

    def _render_code_block(self, node: dict) -> None:
        code = node.get("raw", "").rstrip()
        lang = (node.get("attrs") or {}).get("info", "") or ""
        lang = lang.strip().lower()

        surface2 = self._c.get("surface2", "#18182A")
        surface3 = self._c.get("surface3", "#1F1F35")
        border   = self._c.get("border",   "#2C2C44")
        muted    = self._c.get("muted",    "#44445A")
        accent   = self._c.get("accent",   "#7C6AF7")
        green    = self._c.get("green",    "#38D9A9")

        # ── Dış çerçeve ──
        outer = ctk.CTkFrame(
            self._parent,
            fg_color=surface2,
            border_color=border,
            border_width=1,
            corner_radius=8,
        )
        outer.pack(fill="x", padx=14, pady=(4, 6))

        # ── Başlık şeridi ──
        header = ctk.CTkFrame(outer, fg_color=surface3, corner_radius=0, height=28)
        header.pack(fill="x")
        header.pack_propagate(False)

        lang_label = lang or "kod"
        ctk.CTkLabel(
            header,
            text=f"  {lang_label}",
            font=ctk.CTkFont("Courier New", 10),
            text_color=accent,
            anchor="w",
        ).pack(side="left", padx=6, pady=4)

        # Kopyala butonu
        def _copy():
            try:
                self._parent.clipboard_clear()
                self._parent.clipboard_append(code)
            except Exception as e:
                log.warning("Kopyalama panoya eklenemedi: %s", e, exc_info=True)  # aday-66: traceback-koru

        ctk.CTkButton(
            header,
            text="▣ Kopyala",
            width=75, height=20,
            fg_color="transparent",
            hover_color=border,
            text_color=muted,
            font=ctk.CTkFont(size=10),
            command=_copy,
        ).pack(side="right", padx=6, pady=4)

        # ── Kod alanı ──
        # Eski hata: 400px sabit tavan → ~21 satırdan uzun kod blokları
        # kesiliyor, iç scrollbar devreye giriyordu. Diğer düzeltilmiş
        # textbox'larla (bkz. _render_all_in_single_textbox) tutarlı olması
        # için tavan 3000px'e çıkarıldı.
        line_count = code.count("\n") + 1
        height = min(max(line_count * 18 + 16, 40), 3000)

        code_box = ctk.CTkTextbox(
            outer,
            height=height,
            width=580,  # Eski hata: width verilmiyordu → CTkTextbox varsayılanı ~200px
            font=ctk.CTkFont("Courier New", 12),
            fg_color=surface2,
            text_color=self._c.get("text", "#E8E8F2"),
            border_width=0,
            corner_radius=0,
            wrap="none",
            activate_scrollbars=False,  # kendi scroll'u yok — parent canvas scroll kullanır
        )
        code_box.pack(fill="x", padx=0, pady=0)

        if PYGMENTS_AVAILABLE and lang:
            self._insert_highlighted_code(code_box, code, lang)
        else:
            code_box.insert("1.0", code)

        code_box.configure(state="disabled")

        # ── Satır sayısı footer ──
        ctk.CTkLabel(
            outer,
            text=f"  {line_count} satır",
            font=ctk.CTkFont(size=9),
            text_color=muted,
            anchor="w",
        ).pack(fill="x", padx=6, pady=(0, 4))

    def _insert_highlighted_code(self, textbox, code: str, lang: str) -> None:
        """Pygments ile sözdizim renklendirmesi uygula."""
        try:
            lexer = get_lexer_by_name(lang, stripall=False)
        except (ValueError, AttributeError, TypeError):
            try:
                from pygments.lexers import guess_lexer
                lexer = guess_lexer(code)
            except Exception:
                textbox.insert("1.0", code)
                return

        internal = textbox._textbox
        palette = self._pygments_colors

        # Her token tipi için tag oluştur (lazy)
        _defined_tags: set[str] = set()

        def get_tag(ttype) -> str:
            # Token hiyerarşisi: Token.Keyword → Token.Keyword.Declaration
            # En spesifik eşleşmeyi bul
            while ttype is not Token:
                if ttype in palette:
                    break
                ttype = ttype.parent
            color = palette.get(ttype, palette.get(Token, "#E8E8F2"))
            tag_name = f"tok_{str(ttype).replace('.', '_')}"
            if tag_name not in _defined_tags:
                internal.tag_configure(tag_name, foreground=color)
                _defined_tags.add(tag_name)
            return tag_name

        textbox.insert("1.0", "")  # başlangıç
        for ttype, value in lex(code, lexer):
            tag = get_tag(ttype)
            textbox.insert("end", value, tag)

    # ── Alıntı ────────────────────────────────────────────────

    def _render_blockquote(self, node: dict) -> None:
        accent  = self._c.get("accent",  "#7C6AF7")
        surface = self._c.get("surface2","#18182A")

        outer = ctk.CTkFrame(
            self._parent,
            fg_color=surface,
            corner_radius=6,
        )
        outer.pack(fill="x", padx=14, pady=(4, 4))

        # Sol renkli şerit
        ctk.CTkFrame(
            outer,
            width=3,
            fg_color=accent,
            corner_radius=2,
        ).pack(side="left", fill="y", padx=(6, 0), pady=6)

        content_frame = ctk.CTkFrame(outer, fg_color="transparent")
        content_frame.pack(side="left", fill="x", expand=True, padx=8, pady=6)

        # İçerik: özyinelemeli render (alıntı içinde liste/bold olabilir)
        inner_renderer = _RichRenderer(content_frame, self._c, self._wrap - 40, self._dark)
        inner_renderer.render_nodes(node.get("children", []))

    # ── Liste ─────────────────────────────────────────────────

    def _render_list(self, node: dict) -> None:
        ordered = node.get("attrs", {}).get("ordered", False)
        items = node.get("children", [])
        self._list_depth += 1

        accent = self._c.get("accent", "#7C6AF7")
        green  = self._c.get("green",  "#38D9A9")
        text_c = self._c.get("text",   "#E8E8F2")
        muted  = self._c.get("dim",    "#7878A0")

        # Renk döngüsü (iç içe listeler için farklı renk)
        depth_colors = [accent, green, muted]
        bullet_color = depth_colors[(self._list_depth - 1) % len(depth_colors)]

        for idx, item in enumerate(items):
            if item.get("type") != "list_item":
                continue

            row = ctk.CTkFrame(self._parent, fg_color="transparent")
            row.pack(fill="x", padx=(14 + (self._list_depth - 1) * 20, 14), pady=(1, 1))
            row.grid_columnconfigure(1, weight=1)

            # Bullet / numara
            bullet_text = f"{idx + 1}." if ordered else "●"
            ctk.CTkLabel(
                row,
                text=bullet_text,
                font=ctk.CTkFont(size=11 if ordered else 8),
                text_color=bullet_color,
                width=18,
                anchor="ne",
            ).grid(row=0, column=0, sticky="ne", padx=(0, 6), pady=(2, 0))

            # Madde içeriği
            item_children = item.get("children", [])
            item_text = ""
            sub_lists = []
            for child in item_children:
                if child.get("type") == "list":
                    sub_lists.append(child)
                elif child.get("type") == "block_text":
                    item_text += self._collect_text(child.get("children", []))
                else:
                    item_text += self._collect_text(child.get("children", [child]))

            if item_text.strip():
                # Inline formatting var mı?
                has_inline = any(
                    c.get("type") in ("strong", "emphasis", "codespan")
                    for ic in item_children
                    for c in ic.get("children", [])
                    if isinstance(c, dict)
                )
                if has_inline:
                    # Küçük textbox
                    sub_all_children = []
                    for ic in item_children:
                        if ic.get("type") != "list":
                            sub_all_children.extend(ic.get("children", []))

                    inner = ctk.CTkFrame(row, fg_color="transparent")
                    inner.grid(row=0, column=1, sticky="ew")
                    inner_renderer = _RichRenderer(inner, self._c, self._wrap - 60, self._dark)
                    inner_renderer._render_inline_textbox(sub_all_children)
                else:
                    ctk.CTkLabel(
                        row,
                        text=item_text.strip(),
                        font=ctk.CTkFont(size=13),
                        text_color=text_c,
                        anchor="w", justify="left",
                        wraplength=self._wrap - 60,
                    ).grid(row=0, column=1, sticky="ew")

            # İç içe listeler
            for sub in sub_lists:
                sub_frame = ctk.CTkFrame(row, fg_color="transparent")
                sub_frame.grid(row=1, column=1, sticky="ew")
                inner_renderer = _RichRenderer(sub_frame, self._c, self._wrap - 40, self._dark)
                inner_renderer._render_list(sub)

        self._list_depth -= 1

    # ── Tablo ─────────────────────────────────────────────────

    def _render_table(self, node: dict) -> None:
        """mistune AST table node → TableBlock → build_table_widget.

        mistune table plugin ile üretilen AST yapısı:
          table → table_head (table_cell...) + table_body (table_row → table_cell...)
        """
        header: list[str] = []
        rows: list[list[str]] = []
        raw_lines: list[str] = []

        # table_head → başlık hücreleri
        for child in node.get("children", []):
            if child.get("type") == "table_head":
                head_cells = []
                for cell in child.get("children", []):
                    if cell.get("type") == "table_cell":
                        cell_text = self._collect_text(cell.get("children", []))
                        head_cells.append(cell_text)
                if head_cells:
                    header = head_cells
                    raw_lines.append("| " + " | ".join(head_cells) + " |")
                    raw_lines.append("| " + " | ".join("---" for _ in head_cells) + " |")

            elif child.get("type") == "table_body":
                for row_node in child.get("children", []):
                    if row_node.get("type") == "table_row":
                        row_cells = []
                        for cell in row_node.get("children", []):
                            if cell.get("type") == "table_cell":
                                cell_text = self._collect_text(cell.get("children", []))
                                row_cells.append(cell_text)
                        if row_cells:
                            rows.append(row_cells)
                            raw_lines.append("| " + " | ".join(row_cells) + " |")

        if not header and not rows:
            # Boş tablo — düz metin fallback
            raw = node.get("raw", "")
            if raw.strip():
                self._render_text_label(raw)
            return

        # Hücre sayısı eşitle (eksik hücreleri boş doldur)
        num_cols = max(len(header), max((len(r) for r in rows), default=0))
        if num_cols == 0:
            return
        while len(header) < num_cols:
            header.append("")
        for row in rows:
            while len(row) < num_cols:
                row.append("")

        # TableBlock oluştur ve build_table_widget ile render et
        table_block = TableBlock(
            header=header,
            rows=rows,
            raw_markdown="\n".join(raw_lines),
        )
        table_widget = build_table_widget(self._parent, table_block, self._c)
        if table_widget:
            table_widget.pack(fill="x", padx=14, pady=(4, 4))
        else:
            # Widget oluşturulamadı — düz metin fallback
            raw = "\n".join(raw_lines)
            self._render_text_label(raw)

    # ── Yatay Çizgi ───────────────────────────────────────────

    def _render_hr(self) -> None:
        ctk.CTkFrame(
            self._parent,
            height=1,
            fg_color=self._c.get("border", "#2C2C44"),
        ).pack(fill="x", padx=20, pady=8)

    # ── Yardımcılar ───────────────────────────────────────────

    def _render_text_label(self, text: str, colors_override=None) -> None:
        text_c = (colors_override or self._c).get("text", "#E8E8F2")
        ctk.CTkLabel(
            self._parent,
            text=text,
            font=ctk.CTkFont(size=13),
            text_color=text_c,
            anchor="w",
            justify="left",
            wraplength=self._wrap,
        ).pack(fill="x", padx=14, pady=(4, 2))

    def _spacer(self, height: int = 4) -> None:
        ctk.CTkFrame(
            self._parent, height=height, fg_color="transparent"
        ).pack()

    def _collect_text(self, nodes: list) -> str:
        """AST node listesinden düz metin topla."""
        parts = []
        for node in nodes:
            if not isinstance(node, dict):
                continue
            t = node.get("type", "")
            if t in ("text", "raw_html", "codespan"):
                parts.append(node.get("raw", ""))
            elif t == "softbreak":
                parts.append(" ")
            elif t == "linebreak":
                parts.append("\n")
            elif "children" in node:
                parts.append(self._collect_text(node["children"]))
        return "".join(parts)


# ── Fallback: mistune yok ─────────────────────────────────────────

def _render_plain(bubble, text: str, colors: dict, wrap: int) -> None:
    """mistune kurulu değilse eski basit render."""
    clean = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    clean = re.sub(r"\*(.*?)\*",     r"\1", clean)
    clean = re.sub(r"`([^`]+)`",     r"\1", clean)
    clean = re.sub(r"#{1,6}\s*",     "",    clean).strip()
    if CTK_AVAILABLE:
        ctk.CTkLabel(
            bubble, text=clean,
            font=ctk.CTkFont(size=13),
            text_color=colors.get("text", "#E8E8F2"),
            justify="left", anchor="w",
            wraplength=wrap,
        ).pack(padx=14, pady=(10, 4), anchor="w")


# ── Entegrasyon yardımcısı ────────────────────────────────────────

def patch_render_msg_widget(original_fn: Callable) -> Callable:
    """
    _render_msg_widget metodunu wrap et — hiç kod değiştirmeden
    render_rich_bubble'ı inject eder.

    Kullanım (App.__init__ sonunda):
        self._render_msg_widget = patch_render_msg_widget(self._render_msg_widget)

    VEYA doğrudan _render_msg_widget içindeki ilgili satırları değiştir:

    # ESKİ:
        if TABLE_SUPPORT_AVAILABLE and ui_role == "ai":
            render_blocks_in_bubble(bubble, content, _UI.chat_label, colors=C)
        else:
            _UI.chat_label(bubble, clean).pack(padx=14, pady=(10, 4), anchor="w")

    # YENİ:
        is_dark = (ctk.get_appearance_mode().lower() == "dark")
        render_rich_bubble(bubble, content, colors=C,
                           wrap=CONFIG.BUBBLE_WRAP_LENGTH, is_dark=is_dark)
    """
    # Wrapper (gelişmiş entegrasyon için — opsiyonel)
    return original_fn


# ── Paket gereksinimleri bilgi fonksiyonu ─────────────────────────

def check_requirements() -> dict[str, bool]:
    """Kurulu paketlerin durumunu raporla."""
    return {
        "customtkinter": CTK_AVAILABLE,
        "mistune": MISTUNE_AVAILABLE,
        "pygments": PYGMENTS_AVAILABLE,
        "table_support": TABLE_SUPPORT_AVAILABLE,
    }


if __name__ == "__main__":
    print("=== rich_renderer bağımlılık durumu ===")
    for pkg, ok in check_requirements().items():
        print(f"  {'✓' if ok else '✗'} {pkg}")


# ── Rich Renderer toplu bayrak ────────────────────────────────────
# A13 fix: RICH_RENDERER_AVAILABLE artık mistune'a bağlı DEĞİL.
# _render_all_in_single_textbox mistune kullanmaz (regex tabanlı).
# mistune sadece _RichRenderer fallback için gerekir (3. öncelik).
# Eskiden: MISTUNE_AVAILABLE and CTK_AVAILABLE
#   → mistune yoksa render_rich_bubble HİÇ çağrılmıyordu
#   → render_blocks_in_bubble'a düşüyordu (widget-per-line, scroll zıplaması)
#   → tablolar markdown olarak görünüyordu
# Şimdi: CTK_AVAILABLE (mistune opsiyonel)
#   → render_rich_bubble her zaman çağrılır (CTK varsa)
#   → içinde _render_all_in_single_textbox önce denenir (mistune bağımsız)
#   → tablolar regex ile hizalı render edilir
RICH_RENDERER_AVAILABLE = CTK_AVAILABLE

# --- End of Rich Renderer section ---


# ============================================================================
# __all__ - Public API exports (aday-61 G2: gerçek-kullanıma indirgendi,
# 107→41; kullanım-unionu: from-import + attr/string-getattr, src+tests+scripts)
# ============================================================================

__all__ = [
    # Document / processor çekirdeği
    'TXTProcessor', 'PDFProcessor', 'DocumentElement', 'Document',
    'parse_pdf_with_font_info', 'save_document_cache', 'load_document_cache',
    'PYDANTIC_AVAILABLE', 'validate_document', 'process_document_for_ui',
    'get_format_display_name', 'get_file_dialog_types',
    'PDFPageProcessor',
    # Semantic / BM25 / intent
    'TurkishNormalizer', '_VectorDiskCache', 'SemanticSearchEngine',
    'BM25PageIndexFast', 'BM25S_AVAILABLE', 'RANK_BM25_AVAILABLE',
    'LibrarianPlan', 'LibrarianMode', 'IntentTOMLParser',
    'SemanticIntentResolver', 'LocalPreprocessor',
    # Dönüştürme / tablo / görsel
    'FileConverter', 'Pymupdf4llmPatch', 'TextBlock', 'TableBlock',
    'parse_message_blocks', 'build_table_widget', 'render_blocks_in_bubble',
    'TABLE_SUPPORT_AVAILABLE', 'TKWEB_AVAILABLE',
    'PdfVisualViewer', 'open_pdf_visual',
    # Önbellek / durum
    'read_pdf_cached', 'invalidate_pdf_cache', 'clear_pdf_cache',
    'DATA_DIR', 'render_rich_bubble',
]
