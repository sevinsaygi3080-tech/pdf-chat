"""Re-run the local comparison against a supplied PDF; never uploads it.

PDFCHAT_AUTO_DOWNLOAD=0 python tests/benchmark_extraction_audit.py /path/document.pdf
Uses the normal app preparation/cache path; does not modify the input PDF.
"""
import os
import sys
import time
import re
import unicodedata
import fitz
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
os.environ.setdefault('PDFCHAT_AUTO_DOWNLOAD', '0')
import pdf_chat_app_v44 as app
from pdfchat_extract_summary import physical_pages
from pdfchat_extraction_audit import audit_pdf, compare_page
from pdfchat_full_summary import reconcile_extracted_pages


_TOKEN = re.compile(r'\w+|[^\w\s]', re.UNICODE)


def numeric_swap(reference, loaded):
    """Create one bounded, artificial same-multiset swap around unique anchors.

    Only single-token, distinct numbers with the same two unique neighboring
    words in both texts qualify. This intentionally selected subset is not a
    representative sample of all swaps, tables, or document errors.
    """
    normalize = lambda s: unicodedata.normalize('NFC', s)
    ref = _TOKEN.findall(normalize(reference))
    spans = list(_TOKEN.finditer(loaded))
    target = [normalize(m.group()) for m in spans]
    rc, tc = Counter(ref), Counter(target)
    anchors = {w:i for i,w in enumerate(ref) if w.isalpha() and rc[w] == 1 and tc[w] == 1}
    positions = {w:i for i,w in enumerate(target) if w in anchors}
    ordered = sorted(anchors.items(), key=lambda x:x[1])
    values = []
    for (left,ri),(right,rj) in zip(ordered,ordered[1:]):
        if rj-ri != 2:
            continue
        li,lj = positions[left],positions[right]
        if lj-li == 2 and ref[ri+1].isdecimal() and ref[ri+1] == target[li+1]:
            values.append((li+1,target[li+1],left,right))
    if values:
        a=values[0]
        b=next((item for item in values[1:] if item[1] != a[1]),None)
        if b:
            changed = loaded
            for index,value in sorted(((a[0],b[1]),(b[0],a[1])),reverse=True):
                m=spans[index]
                changed=changed[:m.start()]+value+changed[m.end():]
            return changed,(f'{a[2]} {a[1]} {a[3]}', f'{a[2]} {b[1]} {a[3]}')
    return None


def main(path):
    start = time.monotonic()
    raw, count = app.read_pdf_cached(path)
    loaded = app.App._prepare_structured_pdf_text(path, raw, count)
    pages = physical_pages(loaded, count)
    audit_start = time.monotonic()
    rows, error = audit_pdf(path, pages)
    audit_seconds = time.monotonic()-audit_start
    if error:
        raise SystemExit(error)
    print('sayfa:', count, 'durum sayıları:', dict(Counter(r.status for r in rows)),
          'fark/karşılaştırılamayan sayfalar:', [r.page for r in rows if r.status != 'no_difference'],
          'toplam süre:', round(time.monotonic()-start, 2), 'sn',
          'karşılaştırma süresi:', round(audit_seconds, 2), 'sn')
    print('sıra durumları:', dict(Counter(r.order_status for r in rows)),
          'sıra adayı sayfalar:', [r.page for r in rows if r.order_status == 'difference'],
          'sayı komşuluğu adayı olan sayfalar:', [r.page for r in rows if r.numeric_examples])
    with fitz.open(path) as doc:
        refs=[page.get_text('text') for page in doc]
    eligible=[(i, swap) for i,(ref,page) in enumerate(zip(refs,pages))
              if (swap := numeric_swap(ref,page)) is not None]
    outcomes=[]
    for i,(changed,expected) in eligible[:12]:
        before=compare_page(i+1,refs[i],pages[i])
        after=compare_page(i+1,refs[i],changed)
        assert (before.status,before.missing,before.examples) == (after.status,after.missing,after.examples)
        outcomes.append((i+1, after.order_status == 'difference', expected in after.numeric_examples))
    print('Yapay sayısal yer değiştirme: uygun sayfa',len(eligible),
          '; ilk',len(outcomes),'sayfada sıra aday sayısı',sum(x[1] for x in outcomes),
          '; hedef sayı komşuluğu gösterilen',sum(x[2] for x in outcomes),
          '; sayfalar',[x[0] for x in outcomes],
          '(seçilmiş yapay örnekler, hata oranı veya genelleme değil).')
    i = next((i for i,p in enumerate(pages) if len(p) > 500), None)
    if i is None:
        print('Yapay kayıp deneyi için yeterli uzunlukta sayfa yok.')
        return
    sample = pages.copy()
    pos = len(sample[i])//2
    sample[i] = sample[i][:pos] + sample[i][pos+200:]
    altered, error = audit_pdf(path, sample)
    if error:
        raise SystemExit(error)
    _, replaced, _ = reconcile_extracted_pages(sample, physical_pages(raw, count))
    print('Yapay 200 karakter silme, sayfa:', i+1, 'yeni aday:', altered[i].status,
          'eski uzlaştırıcı ham sayfaya döner:', i+1 in replaced)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
