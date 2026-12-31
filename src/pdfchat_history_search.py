"""Sohbet geçmişinde anahtar kelime arama (işlik 6).

Diskteki oturum dosyalarını (sessions/*.toml[.gz] ve
pdf_sessions/*.toml) ve geçerli sohbeti tarayarak anahtar kelime
eşleşmelerini bulur. Tamamen yereldir: ağ kullanılmaz, API çağrısı
yapılmaz, oturum dosyaları DEĞİŞTİRİLMEZ (bozuk dosyalar taşınmaz —
load_session_compressed'in .corrupt yan etkisi burada yoktur).

Arama büyük/küçük harf duyarsızdır (aday 9'dan beri tr_lower; Türkçe
I/ı-İ/i eşleşmesi tek kaynaktan gelir). Snippet konumu, normalleştirme
uzunluğu değiştirse bile özgün metin uzayında kesilir (aday 10). Ayrı bir
yerel kural YOKTUR: arama, kullanıcı ne yazdıysa tr_lower üzerinden o
diziyle eşleşir.
"""
from __future__ import annotations

import gzip

try:
    # Tek kaynak (aday 9): tr_lower merged_auxiliary_modules'ta.
    from merged_auxiliary_modules import tr_lower, tr_lower_saf
    # aday-182: OCR karışım katlaması BM25 ile aynı kök-uzayı — 'Findık'
    # (OCR ı→i) içeriği 'Fındık' sorgusuyla eşleşsin. Tablo 1:1; konum
    # haritası hizası korunur.
    from pdfchat_bm25_compat import OCR_KATLAMA
except ImportError:  # tek başına çalıştırma yedeği
    def tr_lower(t: str) -> str:
        return (t or '').replace('\u0130', 'i').replace('I', '\u0131').lower().replace('i\u0307', 'i')
    tr_lower_saf = tr_lower
    OCR_KATLAMA = str.maketrans({
        "ı": "i", "ş": "s", "ğ": "g", "ç": "c", "ö": "o", "ü": "u",
        "0": "o", "1": "l", "5": "s", "6": "b", "8": "b",
        "9": "g", "2": "b", "7": "t", "z": "b",  # aday-196/198: bm25_compat paritesi (3→b çıkarıldı)
    })
import io
import tomllib
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from pdfchat_oturum_meta import (
    oturum_basligi_oku as _oturum_basligi_oku,
    oturum_etiketleri_oku as _oturum_etiketleri_oku,
)

__all__ = [
    "HistoryMatch",
    "HistorySearchResult",
    "find_in_messages",
    "make_snippet",
    "search_current_history",
    "search_main_session_file",
    "search_pdf_sessions_file",
    "search_all_history",
    "format_history_report",
]

SNIPPET_WIDTH = 72
DEFAULT_LIMIT = 200


@dataclass(frozen=True)
class HistoryMatch:
    """Tek bir mesaj içindeki eşleşme grubu (mesaj başına bir kayıt)."""

    keyword: str
    source_kind: str  # 'current' | 'main' | 'pdf'
    label: str  # insan-okur kaynak etiketi
    role: str
    match_count: int
    snippet: str
    message_index: int | None = None  # yalnız current: geçerli pencerede atlama indeksi
    file: str | None = None
    pdf_path: str | None = None
    session_id: str | None = None
    saved_at: str | None = None
    session_title: str | None = None
    session_tags: tuple[str, ...] = ()


@dataclass
class HistorySearchResult:
    keyword: str
    matches: list[HistoryMatch] = field(default_factory=list)
    scanned_files: int = 0
    unreadable: list[tuple[str, str]] = field(default_factory=list)
    truncated: bool = False
    limit: int = DEFAULT_LIMIT

    @property
    def total_match_count(self) -> int:
        return sum(m.match_count for m in self.matches)


def _esle(content: str) -> tuple[str, list[int] | None]:
    """İçeriği küçültüp (özgün-uzay)→(küçük-uzay) indeks tablosu üretir.

    tr_lower_saf 'i+U+0307'yi tek harfe indirir; tablo olmadan snippet
    ofseti kayardı (aday 10). aday-182: karakter-başına OCR_KATLAMA da
    uygulanır — tablo 1:1 olduğundan hiza bozulmaz; 'Findık' (OCR ı→i)
    içeriği 'Fındık' sorgusuyla eşleşir. Döndürülen tablo hay[i] harfinin
    özgün içerikteki indeksini verir; uyumsuzlukta None → eski davranış.
    """
    parcalar: list[str] = []
    kaynak: list[int] = []
    i = 0
    while i < len(content):
        if content[i] == "i" and content[i + 1:i + 2] == "\u0307":
            parcalar.append("i")          # i̇ → i (uzunluk 2→1)
            kaynak.append(i)
            i += 2
            continue
        parca = tr_lower_saf(content[i]).translate(OCR_KATLAMA)
        parcalar.append(parca)
        kaynak.extend([i] * len(parca))
        i += 1
    hay = "".join(parcalar)
    return hay, (kaynak if hay == tr_lower_saf(content).translate(OCR_KATLAMA) else None)


def find_in_messages(messages: list[dict], keyword: str) -> list[tuple[int, int, int]]:
    """Mesaj listesinde (indeks, eşleşme sayısı, ilk konum) üçlülerini döndürür.

    Yalnız 'content' alanı str olan mesajlar taranır; rol filtresi uygulanmaz.
    """
    needle = tr_lower(keyword).translate(OCR_KATLAMA)  # aday-182: OCR katlaması
    if not needle:
        return []
    found: list[tuple[int, int, int]] = []
    for i, msg in enumerate(messages):
        if not isinstance(msg, dict):
            continue
        content = msg.get("content")
        if not isinstance(content, str) or not content:
            continue
        hay, kaynak = _esle(content)
        count = hay.count(needle)
        if count:
            ilk = hay.find(needle)
            # Konum ÖZGÜN metin uzayında verilir (aday 10); tablo yoksa eski davranış.
            found.append((i, count, kaynak[ilk] if kaynak is not None else ilk))
    return found


def make_snippet(content: str, offset: int, keyword_len: int, width: int = SNIPPET_WIDTH) -> str:
    """Eşleşme çevresinde okunabilir alıntı üretir; kesilen uçlara '…' koyar."""
    if not content:
        return ""
    offset = max(0, min(offset, len(content) - 1))
    half = max(8, width // 2)
    start = max(0, offset - half)
    end = min(len(content), offset + keyword_len + half)
    prefix = "…" if start > 0 else ""
    suffix = "…" if end < len(content) else ""
    # Kesilen sözcüğü tamamlamaya çalış (yalnız önek tarafında boşluğa kadar geri).
    if prefix:
        sp = content.find(" ", start, offset)
        if sp != -1:
            start = sp + 1
            prefix = "…" if start > 0 else ""
    return f"{prefix}{content[start:end].strip()}{suffix}"


def _match_for_message(keyword: str, msg: dict, *, kind: str, label: str,
                       index: int | None, file: str | None, pdf_path: str | None,
                       session_id: str | None, saved_at: str | None,
                       session_title: str | None = None,
                       session_tags: tuple[str, ...] = ()) -> HistoryMatch | None:
    content = msg.get("content")
    if not isinstance(content, str) or not content:
        return None
    hay, kaynak = _esle(content)
    # aday-196: iğne de katlanmalıdır — find_in_messages katlanmış iğneyle
    # eşler, burada yalnız tr_lower uygulanıyordu; z→b genişlemesi bu
    # tutarsızlığı yüzeye çıkardı ('tez' find'da 'teb' bulunur, buradaki
    # katlanmamış 'teb'.count('tez')=0 → eşleşme düşer). aday-182'den beri
    # yatan kusur: 'Fındık'/'findık'-sınıfı anahtarlar da etkilenebilirdi.
    needle = tr_lower(keyword).translate(OCR_KATLAMA)
    count = hay.count(needle)
    if not count:
        return None
    ilk = hay.find(needle)
    offset = kaynak[ilk] if kaynak is not None else ilk
    role = msg.get("role") if isinstance(msg.get("role"), str) else "?"
    return HistoryMatch(
        keyword=keyword, source_kind=kind, label=label, role=role,
        match_count=count, snippet=make_snippet(content, offset, len(needle)),
        message_index=index, file=file, pdf_path=pdf_path,
        session_id=session_id, saved_at=saved_at,
        session_title=session_title, session_tags=session_tags,
    )


def search_current_history(messages: list[dict], keyword: str,
                           pdf_name: str | None = None) -> list[HistoryMatch]:
    """Geçerli sohbet penceresinde arar; message_index atlamak için set edilir."""
    label = "Geçerli sohbet" + (f" · {pdf_name}" if pdf_name else "")
    out: list[HistoryMatch] = []
    for idx, count, offset in find_in_messages(messages, keyword):
        msg = messages[idx]
        content = msg.get("content", "")
        role = msg.get("role") if isinstance(msg.get("role"), str) else "?"
        out.append(HistoryMatch(
            keyword=keyword, source_kind="current", label=label, role=role,
            match_count=count,
            snippet=make_snippet(content, offset, len(tr_lower(keyword))),
            message_index=idx,
        ))
    return out


def _read_toml_maybe_compressed(path: str | Path) -> tuple[dict[str, Any] | None, str | None]:
    """Oturum dosyasını (lz4/gzip/plain TOML) güvenle okur; YAN ETKİSİZDİR.

    Dönüş: (data, None) veya (None, hata_açıklaması). Bozuk dosyaları
    TAŞIMAZ (app'in load_session_compressed'i .corrupt'a alır; bu fonksiyon
    salt-okunur arama içindir).
    """
    p = Path(path)
    try:
        raw = p.read_bytes()
    except OSError as e:
        return None, f"okunamadı: {e}"
    toml_bytes: bytes | None = None
    if raw[:4] == b"\x04\x22\x4d\x18":  # lz4 frame magic
        try:
            import lz4.frame

            toml_bytes = lz4.frame.decompress(raw)
        except Exception as e:  # lz4 yok veya akış bozuk
            return None, f"lz4 açılamadı: {e}"
    if toml_bytes is None:
        try:
            with gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb") as gz_f:
                toml_bytes = gz_f.read()
        except (OSError, EOFError, gzip.BadGzipFile):
            # gzip değilse düz TOML dene
            toml_bytes = raw
    try:
        data = tomllib.load(io.BytesIO(toml_bytes))
    except (tomllib.TOMLDecodeError, ValueError) as e:
        return None, f"TOML çözülemedi: {e}"
    if not isinstance(data, dict):
        return None, "beklenmeyen biçim: dict değil"
    return data, None


def search_main_session_file(path: str | Path, keyword: str,
                             limit: int = DEFAULT_LIMIT) -> tuple[list[HistoryMatch], str | None]:
    """Ana oturum dosyasını (history + pdf_histories) arar."""
    p = Path(path)
    data, err = _read_toml_maybe_compressed(p)
    if err or data is None:
        return [], err
    saved_at = data.get("saved_at") if isinstance(data.get("saved_at"), str) else None
    out: list[HistoryMatch] = []

    def _emit(msgs: Any, label: str, pdf_path: str | None) -> bool:
        if not isinstance(msgs, list):
            return False
        for i, _count, _offset in find_in_messages(msgs, keyword):
            if len(out) >= limit:
                return True
            m = _match_for_message(keyword, msgs[i], kind="main", label=label,
                                   index=None, file=str(p), pdf_path=pdf_path,
                                   session_id=data.get("session_id") if isinstance(data.get("session_id"), str) else None,
                                   saved_at=saved_at)
            if m:
                out.append(m)
        return len(out) >= limit

    hist = data.get("history")
    if isinstance(hist, list):
        if _emit(hist, f"Ana oturum · {p.name}", None):
            return out, None
    pdf_histories = data.get("pdf_histories")
    if isinstance(pdf_histories, dict):
        for pdf_path, msgs in pdf_histories.items():
            name = Path(str(pdf_path)).name if pdf_path else "?"
            if _emit(msgs, f"Ana oturum · {name}", pdf_path if isinstance(pdf_path, str) else None):
                break
    return out, None


def search_pdf_sessions_file(path: str | Path, keyword: str,
                             limit: int = DEFAULT_LIMIT) -> tuple[list[HistoryMatch], str | None]:
    """PDF oturum dosyasını (session_* anahtarları) arar; oturum başına etiket."""
    p = Path(path)
    data, err = _read_toml_maybe_compressed(p)
    if err or data is None:
        return [], err
    meta = data.get("_meta") if isinstance(data.get("_meta"), dict) else {}
    pdf_path = meta.get("pdf_path") if isinstance(meta.get("pdf_path"), str) else None
    updated = meta.get("updated_at") if isinstance(meta.get("updated_at"), str) else None
    pdf_name = Path(pdf_path).name if pdf_path else p.stem
    needle = tr_lower(keyword).translate(OCR_KATLAMA)
    out: list[HistoryMatch] = []
    for key in sorted(k for k in data if isinstance(k, str) and k.startswith("session_")):
        msgs = data[key]
        if not isinstance(msgs, list):
            continue
        short = key[len("session_"):][:8] or key
        baslik = _oturum_basligi_oku(data, key)
        etiketler = tuple(_oturum_etiketleri_oku(data, key))
        label = f"{pdf_name} · oturum {short}"
        if baslik:
            label += f" · {baslik}"
        if etiketler:
            label += " · " + " ".join(f"#{e}" for e in etiketler)
        onceki_uzunluk = len(out)
        for i, _count, _offset in find_in_messages(msgs, keyword):
            if len(out) >= limit:
                return out, None
            m = _match_for_message(
                keyword, msgs[i], kind="pdf", label=label, index=None,
                file=str(p), pdf_path=pdf_path, session_id=key,
                saved_at=updated, session_title=baslik or None,
                session_tags=etiketler)
            if m:
                out.append(m)
        if len(out) == onceki_uzunluk and needle:
            baslik_eslesir = bool(baslik) and needle in tr_lower(baslik).translate(OCR_KATLAMA)
            etiket_eslesen = [e for e in etiketler
                              if needle in tr_lower(e).translate(OCR_KATLAMA)]
            if baslik_eslesir or etiket_eslesen:
                if len(out) >= limit:
                    return out, None
                parcalar = []
                if baslik_eslesir:
                    parcalar.append(f"Başlık: {baslik}")
                if etiket_eslesen:
                    parcalar.append("Etiket: " + ", ".join(etiket_eslesen))
                out.append(HistoryMatch(
                    keyword=keyword, source_kind="pdf", label=label, role="oturum",
                    match_count=1, snippet=" · ".join(parcalar),
                    file=str(p), pdf_path=pdf_path, session_id=key,
                    saved_at=updated, session_title=baslik or None,
                    session_tags=etiketler))
    return out, None


def search_all_history(keyword: str, session_dir: str | Path,
                       pdf_sessions_dir: str | Path,
                       current_history: list[dict] | None = None,
                       current_pdf_name: str | None = None,
                       limit: int = DEFAULT_LIMIT) -> HistorySearchResult:
    """Geçerli sohbet + tüm kayıtlı oturum dosyalarında arar.

    Sıra: geçerli sohbet, sonra sessions/ (mtime azalan), sonra
    pdf_sessions/ (mtime azalan). Limit aşılırsa kalan dosyalar taranmaz
    ve truncated=True döner.
    """
    result = HistorySearchResult(keyword=keyword, limit=limit)
    if not keyword.strip():
        return result

    if current_history:
        for m in search_current_history(current_history, keyword, current_pdf_name):
            if len(result.matches) >= limit:
                result.truncated = True
                break
            result.matches.append(m)
        if result.truncated:
            return result

    def _files(directory: Path, pattern: str) -> list[Path]:
        try:
            return sorted(
                (p for p in directory.glob(pattern)
                 if p.is_file() and not p.name.endswith(".corrupt")
                 and not p.name.startswith(".")),
                key=lambda p: p.stat().st_mtime, reverse=True)
        except OSError:
            return []

    def _add(matches: list[HistoryMatch]) -> None:
        for m in matches:
            if len(result.matches) >= limit:
                result.truncated = True
                return
            result.matches.append(m)

    sdir = Path(session_dir)
    if sdir.is_dir():
        for p in _files(sdir, "*.toml*"):
            result.scanned_files += 1
            matches, err = search_main_session_file(
                p, keyword, limit=limit - len(result.matches) + 1)
            if err:
                result.unreadable.append((p.name, err))
                continue
            _add(matches)
            if result.truncated:
                break

    pdir = Path(pdf_sessions_dir)
    if pdir.is_dir() and not result.truncated:
        for p in _files(pdir, "*.toml"):
            result.scanned_files += 1
            matches, err = search_pdf_sessions_file(
                p, keyword, limit=limit - len(result.matches) + 1)
            if err:
                result.unreadable.append((p.name, err))
                continue
            _add(matches)
            if result.truncated:
                break

    return result


def format_history_report(result: HistorySearchResult) -> str:
    """Arama sonucunu okunabilir rapor metnine dönüştürür (seçilebilir/kopyalanabilir)."""
    kw = result.keyword
    if not result.matches:
        lines = [f'"{kw}" için sonuç yok ({result.scanned_files} dosya tarandı).']
        for name, err in result.unreadable:
            lines.append(f"  ! {name}: {err}")
        return "\n".join(lines)

    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    head = (f'"{kw}" için {len(result.matches)} mesajda {result.total_match_count} eşleşme '
            f"({result.scanned_files} dosya, {now})")
    if result.truncated:
        head += " — ilk {} sonuç gösteriliyor".format(len(result.matches))
    lines = [head]
    last_label: str | None = None
    for m in result.matches:
        if m.label != last_label:
            lines.append(f"── {m.label}")
            last_label = m.label
        where = f"[{m.message_index}] " if m.message_index is not None else ""
        stamp = f" ({m.saved_at[:16]})" if m.saved_at else ""
        role = {"user": "kullanıcı", "assistant": "asistan"}.get(m.role, m.role)
        count_note = f" ×{m.match_count}" if m.match_count > 1 else ""
        lines.append(f"  {where}{role}{stamp}{count_note}: {m.snippet}")
    if result.unreadable:
        lines.append("Okunamayan dosyalar:")
        for name, err in result.unreadable:
            lines.append(f"  ! {name}: {err}")
    current_any = any(m.source_kind == "current" for m in result.matches)
    if current_any:
        lines.append("Geçerli sohbette atlamak için arama çubuğunda ▼/▲ veya Enter kullanın.")
    return "\n".join(lines)
