"""Explicit, local-only comparison of the loaded page text and PDF text layer.

Token multiplicity and short token sequences are compared independently.
Candidates are not proof of visually missing or misplaced PDF content.
Never change extraction/indexing here.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path
import hashlib
import os
import re
import unicodedata

# aday-91 F8: modül tek-başına import edildiğinde de motor-kapısı çalışır
import pdfchat_fitz_compat as _fitz_compat
_fitz_compat.uygula()

_TOKEN = re.compile(r'\w+|[^\w\s]', re.UNICODE)
_MAX_PAGE_CHARS = 500_000
_MAX_EXAMPLES = 5
_MAX_LISTED_PAGES = 30
_MAX_ORDER_TOKENS = 30_000
_MAX_ORDER_EXAMPLES = 3
_HEADING_MARKUP = re.compile(r'(?m)^[ \t]{0,3}#{1,6}[ \t]+')
_UNAVAILABLE = {'[OCR hatası]', '[boş sayfa]'}


@dataclass(frozen=True)
class PageAudit:
    page: int
    status: str
    missing: int = 0
    examples: tuple[tuple[str, int], ...] = ()
    order_status: str = 'not_checked'
    order_missing: int = 0
    order_n: int = 0
    order_examples: tuple[str, ...] = ()
    numeric_examples: tuple[tuple[str, str], ...] = ()


def _numeric_context_candidates(reference: list[str], loaded: list[str]):
    # Unique alphabetic anchors occurring once in each page reduce ambiguity.
    # Equal global counts of each involved number reject simple losses; neither
    # anchors nor textual proximity establish table-cell semantics.
    rc, lc = Counter(reference), Counter(loaded)
    anchors = {word: i for i, word in enumerate(reference)
               if word.isalpha() and rc[word] == 1 and lc[word] == 1}
    target_pos = {word: i for i, word in enumerate(loaded) if word in anchors}
    ordered = sorted(anchors.items(), key=lambda item: item[1])
    examples = []
    for (left, li), (right, ri) in zip(ordered, ordered[1:], strict=False):
        if not 1 <= ri-li-1 <= 10:
            continue
        ti, tj = target_pos[left], target_pos[right]
        if not 1 <= tj-ti-1 <= 10:
            continue
        a, b = reference[li+1:ri], loaded[ti+1:tj]
        if len(a) != len(b) or a == b:
            continue
        if not all((x.isdecimal() and y.isdecimal()) or x == y for x,y in zip(a,b,strict=False)):
            continue
        numbers = {x for x in a+b if x.isdecimal()}
        if not numbers or any(rc[x] != lc[x] for x in numbers):
            continue
        def excerpt(tokens):
            return ' '.join(token[:35] for token in tokens)[:220]
        examples.append((excerpt(reference[li:ri+1]), excerpt(loaded[ti:tj+1])))
        if len(examples) >= _MAX_ORDER_EXAMPLES:
            break
    return tuple(examples)


def _compare_order(reference: str, loaded: str):
    # Heading hashes are presentation metadata in the prepared text. Ignoring
    # them applies *only* here; the token-multiplicity check remains exact.
    r = _TOKEN.findall(_HEADING_MARKUP.sub('', unicodedata.normalize('NFC', reference)))
    t = _TOKEN.findall(_HEADING_MARKUP.sub('', unicodedata.normalize('NFC', loaded)))
    if len(r) > _MAX_ORDER_TOKENS or len(t) > _MAX_ORDER_TOKENS:
        return 'too_many_tokens', 0, 0, (), ()
    if len(r) < 3 or len(t) < 3:
        return 'too_short', 0, 0, (), ()
    n = 5 if len(r) >= 5 else 3
    original = Counter(tuple(r[i:i+n]) for i in range(len(r)-n+1))
    target = Counter(tuple(t[i:i+n]) for i in range(max(0,len(t)-n+1)))
    available = Counter(t)
    missing = [(gram, count) for gram, count in (original-target).items()
               if not Counter(gram)-available]
    examples = tuple(' '.join(token[:35] for token in gram)[:220]
                     for gram,_ in missing[:_MAX_ORDER_EXAMPLES])
    numeric = _numeric_context_candidates(r,t)
    return ('difference' if missing or numeric else 'no_difference',
            sum(count for _,count in missing), n, examples, numeric)


def compare_page(page_number: int, reference: str, loaded: str) -> PageAudit:
    """Compare exact NFC tokens on one physical page; duplicates count.

    No aggressive case/punctuation/formula normalization: meaningful symbols
    remain visible. Formatting differences can therefore produce false alarms.
    A separate bounded n-gram check flags changed local sequences; it does not
    verify reading order, semantic content, or table-cell position.
    """
    if len(reference) > _MAX_PAGE_CHARS or len(loaded) > _MAX_PAGE_CHARS:
        return PageAudit(page_number, 'too_large')
    if not reference.strip():
        return PageAudit(page_number, 'no_reference')
    if loaded.strip() in _UNAVAILABLE:
        return PageAudit(page_number, 'no_loaded')
    ref = Counter(_TOKEN.findall(unicodedata.normalize('NFC', reference)))
    target = Counter(_TOKEN.findall(unicodedata.normalize('NFC', loaded)))
    if not ref:
        return PageAudit(page_number, 'no_reference')
    diff = ref - target
    order_status, order_missing, order_n, order_examples, numeric = _compare_order(reference, loaded)
    # Most frequent discrepancies first, then lexical order for reproducibility.
    ordered = sorted(diff.items(), key=lambda item: (-item[1], item[0]))
    return PageAudit(page_number, 'difference' if diff else 'no_difference',
                     sum(diff.values()), tuple(ordered[:_MAX_EXAMPLES]),
                     order_status, order_missing, order_n, order_examples, numeric)


def _stat_key(stat):
    return (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)


def _hash_pdf(path: str, cancelled, expected=None):
    """Açık dosyanın ve yolun stat bilgisiyle birlikte SHA-256 hesapla."""
    before = _stat_key(Path(path).stat())
    if expected is not None and before != expected:
        raise RuntimeError('PDF karşılaştırma sırasında değişti; sonuçlar kullanılmadı. Belgeyi yeniden açın.')
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        if _stat_key(os.fstat(stream.fileno())) != before:
            raise RuntimeError('PDF karşılaştırma sırasında değişti; sonuçlar kullanılmadı. Belgeyi yeniden açın.')
        while True:
            if cancelled():
                raise InterruptedError('Metin karşılaştırması durduruldu; kısmi sonuç gösterilmedi.')
            block = stream.read(1024 * 1024)
            if not block:
                break
            digest.update(block)
        if _stat_key(os.fstat(stream.fileno())) != before:
            raise RuntimeError('PDF karşılaştırma sırasında değişti; sonuçlar kullanılmadı. Belgeyi yeniden açın.')
    if _stat_key(Path(path).stat()) != before:
        raise RuntimeError('PDF karşılaştırma sırasında değişti; sonuçlar kullanılmadı. Belgeyi yeniden açın.')
    return before, digest.digest()


class _SnapshotChanged(RuntimeError):
    """The loaded PDF record is no longer the one used for this scan."""


def audit_pdf(path: str, loaded_pages: list[str], *, cancelled=lambda: False,
              progress=lambda _: None, loaded_pdf_sha256: str | None = None,
              snapshot_current=lambda: True) -> tuple[list[PageAudit], str]:
    """PDF'yi salt okunur tara; iptal/değişiklikte kısmi raporu reddet.

    Özet ve kayıt kontrolleri metin/OCR doğruluğunu, imzayı veya geçici
    değişikliklerin yokluğunu kanıtlamaz.
    """
    if not path or not Path(path).is_file():
        return [], 'Etkin PDF dosyasına erişilemiyor; karşılaştırma yapılmadı.'
    if not loaded_pages:
        return [], 'Yüklenmiş fiziksel sayfalar belirlenemedi; karşılaştırma yapılmadı.'
    if loaded_pdf_sha256 is not None and (not isinstance(loaded_pdf_sha256, str) or
                                           not re.fullmatch(r"[0-9a-f]{64}", loaded_pdf_sha256)):
        return [], 'Yükleme dosyası kimliği geçersiz; belgeyi yeniden açın.'
    def check():
        if cancelled():
            raise InterruptedError('Metin karşılaştırması durduruldu; kısmi sonuç gösterilmedi.')
        try:current=bool(snapshot_current())
        except Exception:current=False
        if not current:raise _SnapshotChanged('Yüklü PDF kaydı değişti; belgeyi yeniden açın. Karşılaştırma yapılmadı.')
    def hash_cancelled():
        check()
        return False
    try:
        check()
        import fitz
        progress('PDF bütünlüğü yerel olarak kontrol ediliyor')
        check()
        before, initial_digest = _hash_pdf(path, hash_cancelled)
        check()
        if loaded_pdf_sha256 is not None and initial_digest.hex() != loaded_pdf_sha256:
            return [], ('PDF yükleme sırasında kaydedilen dosyadan farklı; yanlış sayfayı göstermemek için '
                        'karşılaştırma yapılmadı. Belgeyi yeniden açın.')
        results = []
        with fitz.open(path) as doc:
            check()
            if doc.needs_pass or doc.is_encrypted:
                return [], 'PDF şifreli; karşılaştırma yapılmadı.'
            if doc.page_count != len(loaded_pages):
                return [], (f'PDF şu anda {doc.page_count} sayfa, yüklenmiş metin {len(loaded_pages)} sayfa; '
                            'eşleştirme yapılmadı. Belgeyi yeniden açın.')
            for i in range(doc.page_count):
                check()
                if _stat_key(Path(path).stat()) != before:
                    raise RuntimeError('PDF karşılaştırma sırasında değişti; sonuçlar kullanılmadı. Belgeyi yeniden açın.')
                progress(f'Metin karşılaştırması: fiziksel sayfa {i + 1}/{doc.page_count}')
                check()
                try:
                    raw = doc.load_page(i).get_text('text')
                    check()
                    row = compare_page(i + 1, raw, loaded_pages[i])
                    check()
                except (InterruptedError, _SnapshotChanged, MemoryError):
                    raise
                except Exception:
                    row = PageAudit(i + 1, 'read_error')
                check()
                if _stat_key(Path(path).stat()) != before:
                    raise RuntimeError('PDF karşılaştırma sırasında değişti; sonuçlar kullanılmadı. Belgeyi yeniden açın.')
                results.append(row)
        check()
        progress('PDF bütünlüğü yeniden kontrol ediliyor')
        check()
        _, final_digest = _hash_pdf(path, hash_cancelled, before)
        check()
        if initial_digest != final_digest:
            raise RuntimeError('PDF karşılaştırma sırasında değişti; sonuçlar kullanılmadı. Belgeyi yeniden açın.')
        check()
        return results, ''
    except (InterruptedError, _SnapshotChanged) as exc:
        return [], str(exc)
    except RuntimeError as exc:
        return [], str(exc) if str(exc).startswith('PDF karşılaştırma sırasında değişti') else 'PDF yerel olarak okunamadı (RuntimeError); karşılaştırma yapılmadı.'
    except Exception as exc:
        return [], f'PDF yerel olarak okunamadı ({type(exc).__name__}); karşılaştırma yapılmadı.'


def format_audit(results: list[PageAudit], error: str = '', *,
                 load_identity_known: bool = False) -> tuple[str, tuple[int, ...]]:
    title = '**Yerel metin katmanı karşılaştırması — 0 API çağrısı**\n\n'
    if error:
        return title + error, ()
    counts = Counter(row.status for row in results)
    checked = counts['difference'] + counts['no_difference']
    abnormal = [row for row in results if row.status != 'no_difference']
    order_candidates = [row for row in results if row.order_status == 'difference']
    order_unavailable = [row for row in results if row.order_status in ('too_short','too_many_tokens')]
    order_checked = sum(row.order_status in ('difference','no_difference') for row in results)
    lines = [
        f'Toplam fiziksel sayfa: {len(results)}; iki metni karşılaştırılan: {checked}; '
        f'fark adayı bulunan: {counts["difference"]}; karşılaştırılamayan: {len(results)-checked}.',
        'Kaynak: PDF’nin şu anki PyMuPDF metin katmanı. Hedef: uygulamada yüklü sayfa metni. '
        'Önce kaynak belirteçler aynı sayfada adetleriyle karşılaştırılır.',
        'Tarama başında ve sonunda dosyanın SHA-256 değeri, sayfa aralarında dosya bilgileri kontrol edildi. '
        'Bu kontrol geçici olarak değiştirilip geri alınan dosyaları veya metin/OCR hatalarını kanıtlamaz.',
        ('Yükleme kimliği: Şu anki PDF, bu oturumdaki yükleme sınırlarında kaydedilen dosya özetiyle eşleşiyor. '
         'Bu, yüklü metnin veya görüntünün doğruluğunu kanıtlamaz.' if load_identity_known else
         'Yükleme kimliği bilinmiyor: PDF’nin yükleme sonrasında değişip değişmediği bu raporla doğrulanamaz.'),
    ]
    descriptions = {
        'no_reference': 'PDF metin katmanında karşılaştırılabilir metin yok; boş veya taranmış olabilir.',
        'no_loaded': 'Yüklenmiş sayfada OCR/boş sayfa hata işareti var; karşılaştırılamadı.',
        'too_large': 'Sayfa boyut sınırını aştı; karşılaştırılmadı.',
        'read_error': 'PDF sayfası okunamadı; karşılaştırılmadı.',
    }
    sources = set()
    if not abnormal:
        lines.append('Karşılaştırılan belirteçlerde fark adayı bulunmadı; bu, içeriğin eksiksiz olduğunu kanıtlamaz.')
    else:
        lines.append('Belirteç sayımı ve okunamayan sayfalar:')
        for row in abnormal[:_MAX_LISTED_PAGES]:
            sources.add(row.page)
            if row.status == 'difference':
                shown = ', '.join(f'{token[:35]!r} ×{n}' for token, n in row.examples)
                lines.append(f'- Fiziksel sayfa {row.page}: {row.missing} eşleşmeyen kaynak belirteci; '
                             f'örnekler: {shown}.')
            else:
                lines.append(f'- Fiziksel sayfa {row.page}: {descriptions.get(row.status, "Karşılaştırılamadı.")}')
        if len(abnormal) > _MAX_LISTED_PAGES:
            lines.append(f'[İlk {_MAX_LISTED_PAGES} sayfa gösterildi; {len(abnormal)-_MAX_LISTED_PAGES} sayfa daha var.]')
    lines.append(f'Sıra incelemesi: {order_checked} sayfa değerlendirildi; '
                 f'{len(order_candidates)} sayfada sıra/komşuluk farkı adayı; '
                 f'{len(results)-order_checked} sayfa değerlendirilemedi.')
    lines.append('Ayrı sıra incelemesi, kısa kaynak belirteç dizilerinin hedefte aynı sıklıkta bulunup '
                 'bulunmadığına bakar; yalnız belirteçleri hedefte mevcut dizileri gösterir. '
                 '3–4 kaynak belirteçli sayfada üçlü, diğerlerinde beşli diziler kullanılır. '
                 'Yalnız bu incelemede satır başındaki Markdown başlık işaretleri yok sayılır. '
                 'Diziler örtüşebilir; sayıları bağımsız hata sayısı değildir.')
    if order_candidates:
        lines.append('Sıra/komşuluk farkı adayları:')
        for row in order_candidates[:_MAX_LISTED_PAGES]:
            sources.add(row.page)
            lines.append(f'- Fiziksel sayfa {row.page}: {row.order_missing} adet {row.order_n}’li kaynak dizisi '
                         'hedefte aynı sıklıkta bulunamadı; kaynak örnekleri: '
                         + (', '.join(repr(x) for x in row.order_examples) if row.order_examples else 'yok') + '.')
            for before, after in row.numeric_examples:
                lines.append(f'  Sayı komşuluğu adayı — kaynak: {before!r}; yüklü: {after!r}.')
        if len(order_candidates) > _MAX_LISTED_PAGES:
            lines.append(f'[İlk {_MAX_LISTED_PAGES} sıra adayı sayfa gösterildi; {len(order_candidates)-_MAX_LISTED_PAGES} sayfa daha var.]')
    else:
        lines.append('Değerlendirilen sayfalarda sıra/komşuluk farkı adayı bulunmadı; bu, sıranın doğruluğunu kanıtlamaz.')
    if order_unavailable:
        lines.append('Sıra incelemesi yetersiz belirteç veya 30.000 belirteç sınırı nedeniyle yapılamayan ilk sayfalar: '
                     + ', '.join(str(row.page) for row in order_unavailable[:_MAX_LISTED_PAGES])
                     + (' …' if len(order_unavailable)>_MAX_LISTED_PAGES else '') + '.')
        sources.update(row.page for row in order_unavailable[:_MAX_LISTED_PAGES])
    lines.append('Bu bir aday raporudur: yazım, biçim ve farklı çıkarım/okuma sıraları yanlış uyarı oluşturabilir. '
                 'Eksik aday olmaması tüm içerik ve sıranın doğruluğunu kanıtlamaz; tekrarlanan belirteçler '
                 've korunmuş kısa diziler içindeki yer değiştirmeler kaçabilir. '
                 'PDF görselini, OCR doğruluğunu, formül anlamını, tablo satır-sütun ilişkilerini '
                 've model yanıtını doğrulamaz. Sayı komşuluğu anlamı veya hücre atamasını kanıtlamaz. '
                 'Şüphe halinde belgeyi yeniden açın.')
    return title + '\n\n'.join(lines), tuple(sorted(sources))
