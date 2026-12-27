"""Uygulama sabitleri: AppConfig (v44'ten birebir).

v44 L1876-1938'den taşındı. Bağımlılık yalnızca stdlib (dataclass/pathlib)
+ DATA_DIR; DATA_DIR v44'teki tek veri-kökü kaynağından import sonrası
enjekte edilir. Ad v44'ten ihrak edilir (v44.AppConfig / CONFIG geçerli).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

# v44 veri-kökünü hesapladıktan sonra bu değeri günceller.
DATA_DIR: str = ""

@dataclass(frozen=True)
class AppConfig:
    WINDOW_SIZE: str = "1280x820"
    # uzlaşma: uzak gizlilik kontrolleri alt-şeridi 670px yaptı; min 680.
    MIN_SIZE: tuple[int, int] = (1000, 680)
    BUBBLE_WRAP_LENGTH: int = 580
    SIDEBAR_WIDTH: int = 340

    PDF_CACHE_MAX: int = 20
    SESSION_HISTORY_MAX: int = 500
    
    VIRTUAL_SCROLL_PAGE: int = 30  # ekranda max mesaj
    VIRTUAL_SCROLL_BUFFER: int = 10  # sayfa başı/sonu buffer

    GROQ_TIMEOUT_SEC: int = 60
    OLLAMA_TIMEOUT_SEC: int = 90
    COHERE_TIMEOUT_SEC: int = 90
    OPENROUTER_TIMEOUT_SEC: int = 90   # aday-109: OpenRouter (OpenAI-uyumlu)
    NVIDIA_TIMEOUT_SEC: int = 90       # aday-132: NVIDIA NIM (OpenAI-uyumlu)
    PARTICLE_TIMEOUT_SEC: int = 90     # Particle AI (OpenAI-uyumlu)
    MAX_API_RETRIES: int = 3
    MIN_AVAILABLE_TOKENS: int = 400

    # A2 fix: Token başına karakter oranı — tek yerden yönetilen sabit.
    
    PDF_NAME_MAX_SIDEBAR: int = 22
    
    STARTUP_DELAY_MS: int = 300
    CLEANUP_DELAY_MS: int = 2000
    STATUS_TOAST_MS: int = 2000
        
    THREAD_JOIN_TIMEOUT_SEC: float = 3.0

    USE_COMPRESSION: bool = True
    ZEYREK_ENABLED: bool = True  # False yaparak suffix fallback'e zorlanabilir

    # PDF boyut ve sayfa limitleri
    MAX_PDF_SIZE_MB: int = 200
    MAX_PDF_PAGES: int = 2000
    WARN_PDF_SIZE_MB: int = 50
    WARN_PDF_PAGES: int = 500

    # Provider-spesifik minimum çağrı aralıkları (saniye)
    # NOT: Bu değerler free tier varsayımıdır. Paid tier için azaltılabilir.
    RATE_LIMIT_GROQ_SEC: float = 6.0  # Groq free: ~10 req/min
    RATE_LIMIT_OLLAMA_SEC: float = 6.0  # Ollama Cloud
    RATE_LIMIT_COHERE_SEC: float = 6.0  # Cohere free: ~10 req/min
    RATE_LIMIT_NVIDIA_SEC: float = 6.0  # aday-132: NVIDIA NIM

    # Map-reduce RAG ayarları
    MAP_REDUCE_MAX_CHUNKS: int = 10  # Güvenlik sınırı (rate limit)
    MAP_REDUCE_EARLY_EXIT: int = 2  # Bu kadar chunk bilgi döndürünce dur

    @property
    def SESSION_DIR(self) -> str:  # noqa: N802 — sabit benzeri property
        return str(Path(DATA_DIR) / 'sessions')

    @property
    def PDF_SESSIONS_DIR(self) -> str:  # noqa: N802 — sabit benzeri property
        """Her PDF için ayrı oturum dosyaları: {session_id: [messages]} formatında."""
        return str(Path(DATA_DIR) / 'pdf_sessions')

    @property
    def SETTINGS_FILE(self) -> str:  # noqa: N802 — sabit benzeri property
        return str(Path(DATA_DIR) / 'settings.toml')
