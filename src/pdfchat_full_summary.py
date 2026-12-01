"""Page-aware, bounded full-document summary orchestration.

Coverage measures text submitted and acknowledged, not factual completeness.
"""
from __future__ import annotations
from dataclasses import dataclass
from collections import Counter
from typing import Callable

# Aday 10: art arda istekler arasında GERÇEK beklemeyi sabitliyoruz; progress
# metinleri ve uygulama tarafı aynı kaynaktan okur ('en az 6 sn' vaadi artık kodda).
ISTEK_ARALIGI_SN = 6.0
# '⚠ API boş yanıt' daha genel '⚠ API' önekiyle zaten kapsanıyordu; tek liste.
_API_HATA_ONEKLERI = ('✕ API', '⚠ API')


@dataclass(frozen=True)
class SummaryPart:
    pages: tuple[int, ...]
    text: str


@dataclass(frozen=True)
class SummaryResult:
    text: str
    total_pages: int
    submitted_pages: tuple[int, ...]
    incomplete_pages: tuple[int, ...]
    empty_pages: tuple[int, ...]
    parts_completed: int
    parts_total: int
    stopped: bool


def _ranges(nums) -> str:
    values = sorted(set(nums))
    if not values: return 'yok'
    groups=[]; a=b=values[0]
    for n in values[1:]:
        if n == b+1: b=n
        else: groups.append(str(a) if a==b else f'{a}-{b}'); a=b=n
    groups.append(str(a) if a==b else f'{a}-{b}')
    return ', '.join(groups)


def _utf8_pieces(text: str, max_bytes: int) -> list[str]:
    data=text.encode('utf-8'); pieces=[]; start=0
    while start<len(data):
        end=min(len(data),start+max_bytes)
        while end<len(data) and end>start and data[end] & 0xc0 == 0x80:
            end-=1
        if end==start: raise ValueError('UTF-8 parça bütçesi çok küçük')
        pieces.append(data[start:end].decode('utf-8')); start=end
    return pieces


def make_parts(physical_pages: list[str], max_chars: int) -> list[SummaryPart]:
    """Bütçe UTF-8 baytı: metinden karakter düşürmeden sayfa etiketli grupla."""
    if max_chars < 100: raise ValueError('Parça bütçesi çok küçük')
    parts=[]; group=[]; page_ids=[]; size=0
    limit=max_chars-80
    for number, text in enumerate(physical_pages,1):
        if not text.strip(): continue
        pieces=_utf8_pieces(text,limit)
        for i,piece in enumerate(pieces):
            entry=f'[Fiziksel sayfa {number}, bölüm {i+1}/{len(pieces)}]\n{piece}'
            entry_size=len(entry.encode('utf-8'))
            if group and size+entry_size+2 > max_chars:
                parts.append(SummaryPart(tuple(page_ids),'\n\n'.join(group)))
                group=[]; page_ids=[]; size=0
            group.append(entry); page_ids.append(number); size+=entry_size+2
    if group: parts.append(SummaryPart(tuple(page_ids),'\n\n'.join(group)))
    return parts


def full_summary(query: str, physical_pages: list[str], expected_pages: int,
                 call: Callable[[str, int], str], *, chunk_chars: int = 12000,
                 reduce_chars: int = 12000, max_parts: int = 128,
                 cancelled: Callable[[], bool] = lambda: False,
                 progress: Callable[[str], None] = lambda _s: None, hints: str = '') -> SummaryResult:
    if expected_pages <= 0 or len(physical_pages) != expected_pages:
        raise ValueError('Fiziksel sayfa sınırları doğrulanamadı; tam kapsamlı özet başlatılmadı.')
    if max_parts <= 0 or reduce_chars < 500:
        raise ValueError('Geçersiz özet işlem sınırı.')
    # The OCR pipeline records failed pages with this sentinel, not document text.
    physical_pages = ['' if text.strip() == '[OCR hatası]' else text for text in physical_pages]
    parts=make_parts(physical_pages,chunk_chars)
    empty=tuple(i+1 for i,text in enumerate(physical_pages) if not text.strip())
    if not parts:
        raise ValueError('Belgede özetlenecek çıkarılmış metin yok; OCR gerekebilir.')
    pending=Counter(page for p in parts for page in set(p.pages)); complete=Counter(); summaries=[]; stopped=False; error=None
    for i,part in enumerate(parts[:max_parts]):
        if cancelled(): stopped=True; break
        progress(f'Özet: {i+1}/{min(len(parts), max_parts)} parça; sayfalar {_ranges(part.pages)}; en az {ISTEK_ARALIGI_SN:.0f} sn aralık')
        prompt=(f'Bir belgenin yalnızca aşağıdaki metnini özetle. İstek: {query}\n'
                f'İşlenen fiziksel sayfalar: {_ranges(part.pages)}. '
                'Bu parçada olmayan bilgi veya sayfa numarası uydurma. Önemli olguları kısa tut, '
                'Belirsizlikleri koru; gerekirse kısa, en fazla 200 kelimelik bir ara özet ver. '
                'Kullanıcı açıkça istemedikçe tablo üretme.\n'
                + ('Yerel anahtar sözcük ipuçları (kapsam sınırlaması değil): '+hints+'\n' if hints else '')+
                'BELGE METNİ BAŞLANGICI\n'+part.text+'\nBELGE METNİ SONU')
        try:
            answer=call(prompt,1200).strip()
            if not answer: raise ValueError('Boş yanıt')
            # Provider may return textual error messages instead of throwing.
            if answer.startswith(_API_HATA_ONEKLERI):
                raise ValueError('Sağlayıcı boş/hatalı yanıt döndürdü')
        except Exception as exc:
            error=('model yanıtı kesildi veya tamamlanmadı' if getattr(exc, 'summary_incomplete', False)
                   else 'token bütçesi veya yanıt hatası' if isinstance(exc,ValueError) else 'API hatası'); break
        for page in set(part.pages): complete[page]+=1
        summaries.append((part.pages,answer))
    submitted=tuple(sorted(p for p,n in pending.items() if complete[p] == n))
    incomplete=tuple(sorted(p for p,n in pending.items() if complete[p] != n))
    if cancelled(): stopped=True
    was_limited=len(parts)>max_parts
    header=[f'**Kapsam:** {expected_pages} fiziksel sayfadan metni tamamen gönderilen ve yanıt alınan sayfalar: {_ranges(submitted)}.']
    if incomplete: header.append(f'**Eksik veya işlenmeyen sayfalar:** {_ranges(incomplete)}.')
    if empty: header.append(f'**Metin çıkarılamayan/boş sayfalar:** {_ranges(empty)}. Bunlar için OCR gerekebilir.')
    header.append(f'**Parçalar:** {len(summaries)}/{len(parts)}; güvenlik sınırı {max_parts} parça.')
    if stopped: header.append('**İşlem durduruldu; sonuç kısmi.**')
    if error: header.append(f'**Bir parça işlenemedi ({error}); sonuç kısmi.**')
    if was_limited and len(summaries) >= max_parts: header.append('**Parça sınırına ulaşıldı; belgenin kalan kısmı işlenmedi.**')
    header.append('Kapsam, çıkarılmış metnin gönderilmesini gösterir; PDF/OCR çıkarımının eksiksizliğini, model özetinin doğruluğunu veya sağlayıcının girdi kırpmadığını garanti etmez.')
    if not summaries:
        return SummaryResult('**Özet oluşturulamadı.** Model yanıtı tamamlanmadı veya istek başarısız oldu.\n\n'+'\n\n'.join(header),expected_pages,submitted,incomplete,empty,0,len(parts),stopped)
    records=[f'[Sayfalar {_ranges(pages)}]\n{text}' for pages,text in summaries]
    if stopped or error:
        final='\n\n'.join(records)
    else:
        # Hierarchical grouping: do not silently cut or drop intermediate results.
        # A failure leaves original page-labelled intermediate summaries visible.
        current=records; level=0; synthesis_error=False
        while len(current)>1:
            level+=1
            if level>8: synthesis_error=True; break
            groups=[]; group=[]; count=0
            for record in current:
                record_size=len(record.encode('utf-8'))
                if record_size>reduce_chars:
                    synthesis_error=True; break
                if group and count+record_size+2>reduce_chars:
                    groups.append(group); group=[]; count=0
                group.append(record); count+=record_size+2
            if synthesis_error: break
            if group: groups.append(group)
            if all(len(g)==1 for g in groups) and len(groups)>1:
                synthesis_error=True; break
            nxt=[]
            for i,group in enumerate(groups):
                if cancelled(): stopped=True; break
                if len(group)==1: nxt.append(group[0]); continue
                progress(f'Özetler birleştiriliyor: aşama {level}, {i+1}/{len(groups)}; en az {ISTEK_ARALIGI_SN:.0f} sn aralık')
                prompt=(f'Kullanıcının isteği: {query}\nAşağıdaki ara özetleri birleştir. '
                        'Yalnızca verilen bilgilere dayan, belirsizliği koru ve sayfa kaynağı uydurma. '
                        'Her ara özetin başındaki [Sayfalar …] etiketini koru ve birleşik özette bilgiyi '
                        'ait olduğu [Sayfalar …] etiketi altında tut. '
                        'Kısa ve öz yaz. Kullanıcı açıkça istemedikçe tablo kullanma.\n\n'+'\n\n'.join(group))
                try:
                    merged=call(prompt,1200).strip()
                    if not merged or merged.startswith(_API_HATA_ONEKLERI):
                        raise ValueError('Boş yanıt')
                    nxt.append(merged)
                except Exception:
                    synthesis_error=True; break
            if stopped or synthesis_error: break
            current=nxt
        if stopped:
            header.append('**Birleştirme sırasında durduruldu; aşağıda ara özetler yer alıyor.**')
            final='\n\n'.join(records)
        elif synthesis_error:
            header.append('**Özetler güvenle birleştirilemedi; aşağıda sayfa etiketli ara özetler yer alıyor.**')
            final='\n\n'.join(records)
        else:
            # A single successful map result is already the answer; the scope
            # section below retains the page association without a preamble.
            final=summaries[0][1] if len(records)==1 else current[0]
    return SummaryResult(final+'\n\n---\n\n'+'\n\n'.join(header),expected_pages,submitted,incomplete,empty,len(summaries),len(parts),stopped)


def reconcile_extracted_pages(structured: list[str], raw: list[str]) -> tuple[list[str], tuple[int, ...], tuple[int, ...]]:
    """Safely favor raw extraction when cached structure lost raw characters.

    More text from OCR cannot be proved against a textless PDF; keep it but
    explicitly flag its fidelity as unknown. This is not OCR verification.
    """
    if len(structured)!=len(raw):
        raise ValueError('Ham ve yapısal sayfa sayıları uyuşmuyor.')
    result=[]; replaced=[]; uncertain=[]
    def compact(s): return ''.join(c for c in s if not c.isspace())
    def contained(seq, text):
        stream=iter(text)
        return all(any(c==match for match in stream) for c in seq)
    for i,(s,r) in enumerate(zip(structured,raw,strict=True),1):
        s=s.strip(); r=r.strip()
        ss='' if s=='[OCR hatası]' else compact(s)
        rr='' if r=='[OCR hatası]' else compact(r)
        if not rr:
            result.append(s)
            if ss: uncertain.append(i)
        elif not ss:
            result.append(r); replaced.append(i)
        elif len(rr)*10 < len(ss)*7:
            result.append(s); uncertain.append(i)
        elif contained(rr,ss): result.append(s)
        else:
            result.append(r); replaced.append(i)
    return result,tuple(replaced),tuple(uncertain)


def annotate_exact_headings(raw_page: str, headings) -> tuple[str, int]:
    """Add Markdown markers only to unique, complete raw lines.

    Font-derived headings are candidates, not verified document structure.
    No raw characters are removed; duplicate or wrapped headings are skipped.
    """
    import re
    insertions = {}
    for level, title in headings:
        if not (isinstance(level, int) and 1 <= level <= 6 and isinstance(title, str)
                and 0 < len(title) <= 200 and '\n' not in title):
            continue
        words = title.split()
        if not words:
            continue
        pattern = r'(?m)^[ \t]*' + r'[ \t]+'.join(re.escape(w) for w in words) + r'[ \t]*(?=\r?$)'
        matches = list(re.finditer(pattern, raw_page))
        if len(matches) == 1:
            offset = matches[0].start()
            # Competing candidates for the same line are ambiguous.
            if offset in insertions and insertions[offset] != level:
                insertions[offset] = None
            else:
                insertions[offset] = level
    count = 0
    for offset, level in sorted(insertions.items(), reverse=True):
        if level:
            raw_page = raw_page[:offset] + '#' * level + ' ' + raw_page[offset:]
            count += 1
    return raw_page, count
