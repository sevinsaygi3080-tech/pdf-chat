"""Merkezi yapılandırma: ConfigManager + _clean_none_values (v44'ten birebir).

v44 L2068-2363 / L2366-2383'ten taşındı. Bağımlılıklar yalnızca stdlib
(os/tempfile/threading/logging/pathlib) + pdfchat_errors.ExceptionManager.
`SYSTEM_CONFIG_FILE` v44 tarafından kendi veri-kökü hesaplandıktan sonra
enjekte edilir (bkz. v44: pdfchat_config.SYSTEM_CONFIG_FILE = ...), böylece
yol-çözümü tek kaynaktan gelir. Adlar v44'ten ihrak edilir.
"""
from __future__ import annotations

import logging
import os
import tempfile
import threading
import tomllib
from pathlib import Path
from typing import Any

from pdfchat_errors import ExceptionManager

try:
    import tomli_w
except ImportError:
    tomli_w = None  # type: ignore[assignment]

log = logging.getLogger("pdfchat")

# v44 veri-kökünü hesapladıktan sonra bu değeri günceller.
SYSTEM_CONFIG_FILE: str = ""

class ConfigManager:
    """Merkezi yapılandırma yöneticisi — config.toml okuma/yazma/cache.

    Kullanım:
        cfg = ConfigManager()          # Singleton — dosyadan okur
        n_ctx = cfg.get("gguf.n_ctx", 128)
        cfg.set("gguf.n_ctx", 256)     # Bellekte günceller
        cfg.save()                     # Diske yazar
    """

    _instance: "ConfigManager | None" = None
    _lock = threading.Lock()

    # Varsayılan değerler — config.toml'de yoksa bunlar kullanılır
    DEFAULTS: dict[str, Any] = {
        # ── GGUF Yerel Model — Önişlem (hızlı, küçük) ──
        "gguf.preprocess_enabled": False,  # Kullanıcı açıkça etkinleştirmedikçe GGUF yükleme
        "gguf.preprocess_model": "",       # Boş = otomatik tespit (en küçük .gguf)
        "gguf.preprocess_n_ctx": 512,
        "gguf.preprocess_max_tokens": 60,
        "gguf.preprocess_temperature": 0.1,
        "gguf.preprocess_timeout": 8.0,
        "gguf.preprocess_n_threads": 2,

        # NOT: GGUF sohbet ayarları kaldırıldı — sohbet için sadece online AI provider'lar.
        # Yerel GGUF modeli yalnızca önişlem (LocalPreprocessor) için kullanılır.

        # ── GGUF Ortak Ayarlar ──
        "gguf.n_gpu_layers": 0,            # 0 = CPU-only
        "gguf.use_mmap": True,
        "gguf.use_mlock": False,
        "gguf.n_threads_batch": 2,         # İş parçacığı sayısı; batch boyutu değil

        # ── GGUF Geri Uyumluluk (eski tek-model ayarları) ──
        "gguf.model_path": "",             # Önişlem modeli (geri uyumluluk)
        "gguf.n_ctx": 512,                 # preprocess_n_ctx yoksa bu kullanılır
        "gguf.n_threads": 2,
        "gguf.inference_timeout": 5.0,
        "gguf.max_tokens": 30,
        "gguf.temperature": 0.1,

        # ── API Provider'ları ──
        "api.groq_timeout": 60,
        "api.ollama_timeout": 90,
        "api.cohere_timeout": 90,
        "api.max_retries": 3,
        "api.min_available_tokens": 400,
        "api.streaming_enabled": True,

        # ── Rate Limiting ──
        "rate_limit.groq_sec": 6.0,
        "rate_limit.ollama_sec": 6.0,
        "rate_limit.cohere_sec": 6.0,

        # ── Önişlem (Preprocessing) ──
        "preprocessing.enabled": True,
        "preprocessing.timeout": 8.0,

        # ── Gizlilik (aday-130) ──
        "gizlilik.yalniz_yerel": True,

        # ── Arayüz dili (aday-165) ──
        "ui.language": "tr",

        # ── BM25 / Semantic Arama ──
        "search.bm25_top_k": 25,
        "search.semantic_top_k": 25,
        "search.bm25_weight": 0.5,
        "search.semantic_weight": 0.5,
        "search.semantic_enabled": True,
        "search.semantic_chunk_words": 120,
        "search.semantic_chunk_overlap": 20,

        # ── Paragraf Bazlı Chunking ──
        "chunking.paragraph_min_len": 30,     # Kısa paragraflar için birleştirme eşiği (karakter)
        "chunking.paragraph_max_len": 2000,   # Uzun paragrafları bölme eşiği (karakter)
        "chunking.paragraph_overlap_chars": 200,  # Overlap uzunluğu (karakter)
        "chunking.faiss_enabled": True,       # FAISS kuruluysa kullan

        # ── PDF / Belge ──
        "pdf.max_size_mb": 200,
        "pdf.max_pages": 2000,
        "pdf.warn_size_mb": 50,
        "pdf.warn_pages": 500,
        "pdf.cache_max": 20,

        # ── Map-Reduce RAG ──
        "map_reduce.chunk_pages": 15,
        "map_reduce.overlap_pages": 2,
        "map_reduce.max_chunks": 10,
        "map_reduce.early_exit": 2,

        # ── UI ──
        "ui.window_size": "1280x820",
        "ui.sidebar_width": 320,
        "ui.theme": "dark",
        "ui.bubble_wrap_length": 580,

        # ── Zeyrek ──
        "zeyrek.enabled": True,

        # ── Genel ──
        "general.log_level": "INFO",
        "general.autosave": True,
        "general.compression": True,

        # ── Gizlilik ──
        "gizlilik.izinli_belge_saglayici_hashleri": [],
    }

    def __new__(cls) -> "ConfigManager":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self) -> None:
        if self._initialized:
            return
        self._data: dict[str, Any] = {}
        self._dirty: bool = False
        self._file_path: str = SYSTEM_CONFIG_FILE
        self._load()
        self._initialized = True
        log.info("ConfigManager başlatıldı: %s (%d ayar yüklendi)",
                 self._file_path, len(self._data))

    def _load(self) -> None:
        """config.toml dosyasını oku; hata varsa varsayılanlarla devam et."""
        try:
            if Path(self._file_path).is_file():
                with open(self._file_path, "rb") as f:
                    flat = tomllib.load(f)
                # TOML hiyerarşisini düzleştir (dot notation)
                self._data = self._flatten(flat)
                log.debug("config.toml yüklendi: %d ayar", len(self._data))
            else:
                log.info("config.toml bulunamadı — varsayılanlar kullanılıyor")
                self._data = dict(self.DEFAULTS)
                self._dirty = True
        except (OSError, tomllib.TOMLDecodeError) as e:
            log.warning("config.toml okunamadı: %s — varsayılanlar kullanılıyor", e)
            self._data = dict(self.DEFAULTS)
            self._dirty = True

    def _flatten(self, d: dict, prefix: str = "") -> dict[str, Any]:
        """İç içe TOML dict'ini dot notation'a çevir.

        Örnek: {"gguf": {"n_ctx": 128}} → {"gguf.n_ctx": 128}
        """
        out: dict[str, Any] = {}
        for k, v in d.items():
            key = f"{prefix}.{k}" if prefix else k
            if isinstance(v, dict):
                out.update(self._flatten(v, key))
            else:
                out[key] = v
        return out

    def _unflatten(self, d: dict[str, Any]) -> dict[str, Any]:
        """Dot notation dict'ini iç içe TOML dict'ine çevir.

        Örnek: {"gguf.n_ctx": 128} → {"gguf": {"n_ctx": 128}}
        """
        out: dict[str, Any] = {}
        for key, value in d.items():
            parts = key.split(".")
            current = out
            for part in parts[:-1]:
                if part not in current:
                    current[part] = {}
                current = current[part]
            current[parts[-1]] = value
        return out

    def get(self, key: str, default: Any = None) -> Any:
        """Ayar değerini oku. Öncelik: çevre değişkeni > config.toml > varsayılan.

        Çevre değişkeni kuralı: PDFCHAT_ öneki + noktalar → alt çizgi + büyük harf
        Örnek: gguf.n_ctx → PDFCHAT_GGUF_N_CTX
        """
        # 1. Çevre değişkeni kontrolü
        env_key = "PDFCHAT_" + key.upper().replace(".", "_")
        env_val = os.environ.get(env_key)
        if env_val is not None:
            # Tip dönüşümü
            expected_type = type(self.DEFAULTS.get(key, default if default is not None else ""))  # aday-119: falsy-default tipi korunur
            try:
                if expected_type == bool:
                    v = env_val.strip().lower()
                    if v in ("true", "1", "yes", "on", "evet", "do\u011fru"):
                        return True
                    if v in ("false", "0", "no", "off", "hay\u0131r", "hayir",
                             "yanl\u0131\u015f", "yanlis"):
                        return False
                    log.warning(
                        "Config: bilinmeyen boole de\u011feri %r (%s) \u2014 False varsay\u0131ld\u0131",
                        env_val, env_key)
                    return False
                elif expected_type == int:
                    return int(env_val)
                elif expected_type == float:
                    return float(env_val)
                return env_val
            except Exception as e:
                ExceptionManager.handle(e, "Yap\u0131land\u0131rma ortam de\u011fi\u015fkeni d\u00f6n\u00fc\u015f\u00fcm\u00fc")

        # 2. config.toml'den oku
        if key in self._data:
            return self._data[key]

        # 3. Varsayılan
        if default is not None:
            return default
        return self.DEFAULTS.get(key)

    def set(self, key: str, value: Any) -> None:
        """Ayar değerini bellekte günceller. save() çağırana kadar disk yazılmaz."""
        old = self._data.get(key)
        if old != value:
            self._data[key] = value
            self._dirty = True

    def save(self) -> bool:
        """Değişen ayarları config.toml'e yaz. Atomic write (tmp → replace)."""
        if not self._dirty and Path(self._file_path).is_file():
            return True

        if tomli_w is None:
            log.error("tomli_w yüklü değil — config.toml kaydedilemiyor")
            return False

        try:
            os.makedirs(str(Path(self._file_path).parent), exist_ok=True)
            nested = self._unflatten(_clean_none_values(self._data))
            _fd, tmp = tempfile.mkstemp(dir=str(Path(self._file_path).parent), prefix=".tmp_", suffix=".toml")  # aday-53 (G2)
            with os.fdopen(_fd, "wb") as f:
                tomli_w.dump(nested, f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self._file_path)
            self._dirty = False
            log.info("config.toml kaydedildi: %s", self._file_path)
            return True
        except (OSError, TypeError) as e:
            log.error("config.toml kaydedilemedi: %s", e, exc_info=True)  # aday-66: traceback-koru
            return False
        finally:
            # aday-119: hata-yolunda .tmp_ sızıntısı yok (save_index_to_disk paritesi)
            try:
                if tmp and Path(tmp).exists():
                    os.unlink(tmp)
            except (UnboundLocalError, OSError):
                pass  # aday-119: tmp-atanmadı/silinemedi — bilinçli güvenli-yut

    def get_section(self, prefix: str) -> dict[str, Any]:
        """Belirli bir bölümün tüm ayarlarını oku.

        Örnek: cfg.get_section("gguf") → {"n_ctx": 128, "n_threads": 2, ...}
        """
        section = {}
        prefix_dot = prefix + "."
        for key, value in self._data.items():
            if key.startswith(prefix_dot):
                short_key = key[len(prefix_dot):]
                section[short_key] = value
        # Varsayılanları da ekle
        for key, value in self.DEFAULTS.items():
            if key.startswith(prefix_dot) and key[len(prefix_dot):] not in section:
                short_key = key[len(prefix_dot):]
                section[short_key] = value
        return section

    def set_section(self, prefix: str, values: dict[str, Any]) -> None:
        """Belirli bir bölümün ayarlarını toplu güncelle."""
        for k, v in values.items():
            self.set(f"{prefix}.{k}", v)

    def reload(self) -> None:
        """Dosyadan yeniden yükle (dış düzenleme sonrası)."""
        self._load()

    @property
    def is_dirty(self) -> bool:
        """Kaydedilmemiş değişiklik var mı?"""
        return self._dirty

    def to_toml_string(self) -> str:
        """Mevcut ayarları TOML formatında döndür (önizleme/dışa aktarma için)."""
        import io
        nested = self._unflatten(_clean_none_values(self._data))
        buf = io.BytesIO()
        tomli_w.dump(nested, buf)
        return buf.getvalue().decode("utf-8")

def _clean_none_values(data: Any) -> Any:
    """TOML serialize öncesi None değerlerini temizler.

    TOML spesifikasyonunda null tipi YOKTUR. tomli_w.dump() bir None
    değeri görürse ValueError fırlatır. Bu fonksiyon veriyi recursive
    olarak tarar ve None değerlerini kaldırır (anahtar silinir).
    Boş listeler ve dict'ler korunur çünkü TOML'de geçerlidir.
    """
    if isinstance(data, dict):
        return {
            k: _clean_none_values(v)
            for k, v in data.items()
            if v is not None
        }
    elif isinstance(data, (list, tuple)):
        cleaned = [_clean_none_values(i) for i in data if i is not None]
        return type(data)(cleaned)  # type: ignore[call-arg]
    return data
