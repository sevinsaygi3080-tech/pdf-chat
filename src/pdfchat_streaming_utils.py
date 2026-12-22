"""Akış/yanıt yardımcıları: StreamingTableBuffer, RepetitionDetector, ThreadTracker.

v44 L4008-4039 / L6014-6219 / L13430-13484'ten birebir taşındı. Bağımlılıklar
yalnızca stdlib (re/threading/weakref/time) + logging + pdfchat_errors.ExceptionManager
(CONFIG/UI/DATA_DIR: YOK — leaf-modül). Adlar v44'ten ihrak edilmeye devam eder
(v44.StreamingTableBuffer / RepetitionDetector / ThreadTracker geçerli).
"""
from __future__ import annotations

import logging
import re
import threading
import time
import weakref
from typing import Callable

from pdfchat_errors import ExceptionManager

log = logging.getLogger("pdfchat")

class StreamingTableBuffer:
    """Akış görünümü için metni bir kez yaz; yalnız sondaki boşluğu beklet.

    Canlı görünüm bir CTkTextbox'tır; tablo dahil gelen metni olduğu gibi
    gösterir. Gerçek tablo algılama akış bitince final renderer'da yapılır.
    Sondaki boşluklar daha sonra içerik gelirse aynen yazılır, aksi halde
    finalize'da yalnızca geçici görünümden çıkarılır. API yanıtı değiştirilmez.
    """

    def __init__(self, flush_callback, table_finish_callback=None):
        self._flush = flush_callback
        # Parametre eski çağrılarla uyumluluk için tutulur; canlı metin tek yoldan akar.
        self._pending_whitespace: list[str] = []

    def feed(self, token: str) -> None:
        if not token:
            return
        content = token.rstrip()
        if not content:
            self._pending_whitespace.append(token)
            return
        if self._pending_whitespace:
            content = ''.join(self._pending_whitespace) + content
            self._pending_whitespace.clear()
        self._flush(content)
        tail = token[len(token.rstrip()):]
        if tail:
            self._pending_whitespace.append(tail)

    def finalize(self) -> None:
        # Sadece ekranda geçici olarak bekletilen trailing boşluklar kaldırılır.
        self._pending_whitespace.clear()

class RepetitionDetector:
    """Streaming token'larında tekrar döngüsü algılayıcı.

    İki katmanlı algılama:
    1. Token düzeyinde: Son N token'daki benzersiz token oranı düşükse döngü var
    2. Karakter düzeyinde: Birikmiş metinde aynı alt-dizi çok tekrar ediyorsa döngü var

    Bu, LLM'lerin "ate ate ate..." veya "umumumumum..." şeklindeki
    sonsuz döngülerini erken tespit eder.

    Kullanım:
        det = RepetitionDetector()
        for token in stream:
            if det.is_repeating(token):
                break  # Tekrar döngüsü algılandı
    """

    __slots__ = (
        "_window",
        "_window_size",
        "_repeat_threshold",
        "_min_tokens",
        "_char_check_interval",
        "_total_tokens",
        "_detected",
        "_text_buffer",
    )

    def __init__(
        self,
        window_size: int = 25,          # Son 25 token'ı kontrol et
        repeat_threshold: float = 0.6,   # %60 tekrar oranı = döngü
        min_tokens: int = 10,            # En az 10 token sonrası kontrol başlasın
        char_check_interval: int = 10,   # Her 10 token'da karakter düzeyinde kontrol
    ):
        self._window: list[str] = []
        self._window_size = window_size
        self._repeat_threshold = repeat_threshold
        self._min_tokens = min_tokens
        self._char_check_interval = char_check_interval
        self._total_tokens = 0
        self._detected = False
        self._text_buffer: str = ""      # Karakter düzeyinde kontrol için

    def _is_inside_table(self) -> bool:
        """Mevcut metin tamponu bir markdown tablosu içinde mi?

        Markdown tablo sözdizimi (|, ---) doğası gereği tekrarlıdır.
        RepetitionDetector bunu yanlışlıkla tekrar döngüsü olarak algılayabilir.
        Bu kontrol, tablo içindeyken eşikleri yükseltmek için kullanılır.
        """
        last_lines = self._text_buffer[-200:].split("\n") if len(self._text_buffer) > 200 else self._text_buffer.split("\n")
        # Son 3 satırdan en az 2'si pipe karakteri içeriyorsa tablo içindeyiz
        pipe_lines = sum(1 for line in last_lines[-3:] if "|" in line and line.strip())
        return pipe_lines >= 2

    def _is_inside_list(self) -> bool:
        """Mevcut metin tamponu bir liste (numaralı/madde işaretli) içinde mi?

        Listeler yapısal olarak tekrarlıdır:
        - "1. ..., 2. ..., 3. ..." (numaralı)
        - "- ..., - ..., - ..." (madde işaretli)
        - "* ..., * ..., * ..." (yıldız)

        Bu pattern'ler RepetitionDetector tarafından yanlış tekrar döngüsü
        olarak algılanabilir. Bu kontrol, liste içindeyken eşikleri yükseltir.
        """
        last_lines = self._text_buffer[-300:].split("\n") if len(self._text_buffer) > 300 else self._text_buffer.split("\n")
        # Son 5 satırdan en az 3'ü liste işaretiyle başlıyorsa liste içindeyiz
        list_patterns = [
            r"^\s*\d+\.\s",  # "1. " veya "10. "
            r"^\s*[-*•]\s",  # "- " veya "* " veya "• "
            r"^\s*\d+\)\s",  # "1) "
        ]
        list_lines = 0
        for line in last_lines[-5:]:
            line_stripped = line.strip()
            if not line_stripped:
                continue
            for pattern in list_patterns:
                if re.match(pattern, line_stripped):
                    list_lines += 1
                    break
        return list_lines >= 3

    def _check_char_repetition(self) -> bool:
        """Birikmiş metinde karakter düzeyinde tekrar döngüsü kontrol et.

        Son 300 karakterde aynı 4 karakterlik alt-dizi tekrar ederse döngü var.
        Tablo/liste içindeyse eşik yükseltilir (yapısal tekrarlar normaldir).

        A19 fix: Boşluk-only tekrarları tamamen yoksaymak yerine, "whitespace flood"
        tespiti eklendi — modelin cevaptan sonra \n\n\n\n... üretmeye devam etmesi
        (token bütçesini boşa harcaması) artık yakalanıyor.
        """
        text = self._text_buffer[-300:] if len(self._text_buffer) > 300 else self._text_buffer
        if len(text) < 30:
            return False

        # A19: Whitespace flood tespiti — son 300 karakterin >%50'si \n/boşluksa
        whitespace_count = sum(1 for c in text if c in '\n\r\t ')
        if whitespace_count > len(text) * 0.5 and text.count('\n') > 8:
            log.warning(
                "Whitespace flood tespit edildi: son %d karakterde %d boşluk/\\n "
                "(model cevaptan sonra boş satır üretmeye devam ediyor)",
                len(text), whitespace_count
            )
            return True

        # Tablo/liste içindeysek karakter tekrar eşiğini yükselt
        in_table = self._is_inside_table()
        in_list = self._is_inside_list()
        if in_table or in_list:
            char_threshold = 25  # Yapısal tekrarlar için yüksek eşik
        else:
            char_threshold = 12  # Normal metin için (8 → 12'ye yükseltildi)

        # En çok tekrar eden 4 karakterlik alt-diziyi bul
        from collections import Counter
        try:
            substrings = [text[i:i+4] for i in range(len(text) - 4)]
            if not substrings:
                return False
            most_common_sub, most_common_count = Counter(substrings).most_common(1)[0]
            # Boşluk/noktalama alt-dizilerini yoksay
            if most_common_sub.strip() and most_common_count >= char_threshold:
                # Ek kontrol: alt-dizi sadece rakam/noktalama mı?
                # "1. ", "2. " gibi pattern'leri yoksay
                if re.match(r"^[\d\s\.\-\*\)\(]+$", most_common_sub):
                    return False  # Liste numarası pattern'i — normal
                return True
        except Exception as e:
            ExceptionManager.handle(e, "RepetitionDetector char check")
        return False

    def is_repeating(self, token: str) -> bool:
        """Token ekle ve tekrar döngüsü var mı kontrol et.

        Returns:
            True = tekrar döngüsü algılandı, stream durdurulmalı

        Önemli: Tablo ve liste içinde tekrar kontrolü TAMAMEN atlanır.
        - Markdown tabloları (| ... |) doğası gereği tekrarlıdır
        - Numaralı/madde işaretli listeler (1., -, *) yapısal olarak tekrarlıdır
        RepetitionDetector bunları yanlış tekrar döngüsü olarak algılayıp
        stream'i durduruyordu. Bu da yarım tablolara/listelere yol açıyordu.
        """
        if self._detected:
            return True

        self._total_tokens += 1
        self._window.append(token)
        # aday-36: tüketiciler yalnız kuyruğu okur ([-200:]/[-300:]) —
        # tampon son 300 kr ile sınırlı; O(n²) birikim → O(n).
        self._text_buffer = (self._text_buffer + token)[-300:]

        # Pencere boyutunu sınırla
        if len(self._window) > self._window_size:
            self._window = self._window[-self._window_size:]

        # Yeterli token yoksa kontrol etme
        if self._total_tokens < self._min_tokens:
            return False

        # ── Tablo veya liste içindeysek tekrar kontrolü YAPMA ──
        in_table = self._is_inside_table()
        if in_table:
            return False
        in_list = self._is_inside_list()
        if in_list:
            return False

        # ── Katman 1: Token düzeyinde tekrar oranı (sadece tablo/liste dışında) ──
        unique = len(set(self._window))
        total = len(self._window)
        if total == 0:
            return False

        repeat_ratio = 1.0 - (unique / total)
        effective_threshold = self._repeat_threshold

        if repeat_ratio >= effective_threshold:
            self._detected = True
            log.warning(
                "⚠ Streaming tekrar döngüsü algılandı: %.0f%% token tekrar oranı "
                "(son %d token'da %d benzersiz). Stream durduruldu.",
                repeat_ratio * 100, total, unique,
            )
            return True

        # ── Katman 2: Karakter düzeyinde alt-dizi tekrarı (her N token'da) ──
        if self._total_tokens % self._char_check_interval == 0:
            if self._check_char_repetition():
                self._detected = True
                log.warning(
                    "⚠ Streaming karakter düzeyinde tekrar döngüsü algılandı "
                    "(%d token işlendi). Stream durduruldu.",
                    self._total_tokens
                )
                return True

        return False

    @property
    def detected(self) -> bool:
        return self._detected

class ThreadTracker:
    def __init__(self) -> None:
        self._threads: list[weakref.ref] = []
        self._lock = threading.Lock()

    def start(
        self, target: Callable, args: tuple = (), name: str | None = None
    ) -> threading.Thread:
        t = threading.Thread(target=target, args=args, name=name, daemon=True)
        with self._lock:
            alive = []
            for ref in self._threads:
                obj = ref()
                if obj is not None and obj.is_alive():
                    alive.append(ref)
            self._threads = alive
            self._threads.append(weakref.ref(t))
        t.start()
        return t

    def join_all(self, timeout: float = 3.0) -> int:
        joined = 0
        with self._lock:
            threads = [ref() for ref in self._threads if ref() is not None]
        # aday-37: tek son-tarihi — kapanış beklemesi iş-parçacığı sayısıyla
        # çarpılmaz (eskiden her thread tam timeout bekliyordu).
        bitis = time.monotonic() + timeout
        for t in threads:
            if t and t.is_alive():
                t.join(timeout=max(0.0, bitis - time.monotonic()))
                if not t.is_alive():
                    joined += 1
        return joined

    def active_kinds(self) -> dict[str, int]:
        # Belge adı veya soruyu günlüğe eklemeden kapanış tanısı.
        kinds = {"bm25": 0, "semantic": 0, "diğer": 0}
        with self._lock:
            for ref in self._threads:
                thread = ref()
                if thread is not None and thread.is_alive():
                    kind = ("bm25" if thread.name.startswith("bm25_") else
                            "semantic" if thread.name.startswith("semantic_") else "diğer")
                    kinds[kind] += 1
        return kinds

    @property
    def active_count(self) -> int:
        with self._lock:
            count = 0
            for ref in self._threads:
                obj = ref()
                if obj is not None and obj.is_alive():
                    count += 1
            return count
