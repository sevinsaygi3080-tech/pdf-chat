"""Conservative heading placement based on verified PDF line geometry."""
import copy
from collections import Counter
import fitz
import pytest
import pdf_chat_app_v44 as app
from pdfchat_chunking import split_document_with_metadata
from pdfchat_layout_repair import repair_page_heading_order, repair_pdf_heading_order

TITLE='Araştırma başlığı'
BODY='Bu ilk paragraf bir araştırma sonuçlarını açıklamaktadır.'
OTHER='Bu bölümün önceki bağımsız içeriği korunmalıdır.'


def line(text, x=40, y=50, w=200, h=10):
    return {'bbox':(x,y,x+w,y+h),'spans':[{'text':text}]}


class Page:
    def __init__(self, lines): self.lines=lines
    def get_text(self, mode, **kw):
        assert mode=='dict'
        return {'blocks':[{'type':0,'lines':self.lines}]}


def page():
    # Physical heading above body, but PDF's extraction yields body first.
    return Page([line(OTHER,y=10),line(BODY,y=75),line(TITLE,y=50)])


def test_moves_only_exact_unique_heading_and_preserves_other_content():
    text=f'{OTHER}\n\n{BODY}\n\n## {TITLE}'
    fixed,n=repair_page_heading_order(page(),text)
    assert n==1 and fixed.index(OTHER)<fixed.index('## '+TITLE)<fixed.index(BODY)
    assert fixed.endswith('\n')  # terminal heading needed a newline when moved
    before=[x for x in text.splitlines() if x and not x.startswith('#')]
    after=[x for x in fixed.splitlines() if x and not x.startswith('#')]
    assert before==after
    chunks,pages,meta=split_document_with_metadata('--- Sayfa 1 ---\n'+fixed)
    i=next(i for i,c in enumerate(chunks) if BODY in c.split('\n[...]')[0])
    assert meta[i]['headings']==((2,1,TITLE),) and pages[i]==0


def test_when_heading_is_already_before_body_leave_text_unchanged():
    text=f'## {TITLE}\n{BODY}\n'
    assert repair_page_heading_order(page(),text)==(text,0)


def test_duplicate_title_in_document_or_pdf_is_ambiguous():
    text=f'{BODY}\n## {TITLE}\n## {TITLE}\n'
    assert repair_page_heading_order(page(),text)==(text,0)
    text=f'{BODY}\n## {TITLE}\n'
    dup=Page(page().lines+[line(TITLE,y=30)])
    assert repair_page_heading_order(dup,text)==(text,0)


def test_same_title_with_different_markdown_levels_is_ambiguous():
    text=f'{BODY}\n# {TITLE}\n## {TITLE}\n'
    assert repair_page_heading_order(page(),text)==(text,0)


def test_duplicate_anchor_does_not_relabel_wrong_paragraph():
    text=f'{BODY}\n{BODY}\n## {TITLE}\n'
    assert repair_page_heading_order(page(),text)==(text,0)
    text=f'{BODY}\n## {TITLE}\n'
    dup=Page(page().lines+[line(BODY,y=150)])
    assert repair_page_heading_order(dup,text)==(text,0)


def test_an_unmarked_or_nonmatching_heading_is_not_invented():
    text=f'{BODY}\n{TITLE}\n'
    assert repair_page_heading_order(page(),text)==(text,0)
    text=f'{BODY}\n## Başka başlık\n'
    assert repair_page_heading_order(page(),text)==(text,0)


@pytest.mark.parametrize('bad_body', [line(BODY,x=60,y=75),line(BODY,y=100),line(BODY,y=55)])
def test_alignment_and_distance_must_be_verified(bad_body):
    text=f'{BODY}\n## {TITLE}\n'
    doc=Page([line(TITLE,y=50),bad_body])
    assert repair_page_heading_order(doc,text)==(text,0)


def test_side_lane_near_heading_causes_safe_fallback():
    text=f'{BODY}\n## {TITLE}\n'
    doc=Page([line(TITLE,y=50),line(BODY,y=75),line('Başka bir sütundaki metin',x=350,y=72,w=100)])
    assert repair_page_heading_order(doc,text)==(text,0)


def test_does_not_skip_an_immediate_short_line_to_move_heading():
    text=f'Kısa\n{BODY}\n## {TITLE}\n'
    doc=Page([line(TITLE,y=50),line('Kısa',y=65,w=25),line(BODY,y=75)])
    assert repair_page_heading_order(doc,text)==(text,0)


def test_anchor_must_begin_a_single_unheaded_prepared_line():
    text=f'Önceki cümlenin devamı: {BODY}\n## {TITLE}\n'
    assert repair_page_heading_order(page(),text)==(text,0)


def test_page_limit_and_broken_pdf_fallback_do_not_change_content(tmp_path):
    text=f'{BODY}\n## {TITLE}\n'
    dense=Page([line(str(i),y=i*10) for i in range(2001)])
    assert repair_page_heading_order(dense,text)==(text,0)
    assert repair_pdf_heading_order(str(tmp_path/'notfound.pdf'),[text])==([text],0)


def test_real_pdf_font_parser_repairs_app_text_and_headings(tmp_path, monkeypatch):
    file=tmp_path/'font-order.pdf'
    doc=fitz.open();p=doc.new_page()
    body='This paragraph explains the documented subject clearly.'
    p.insert_text((40,100),body,fontsize=11)
    p.insert_text((40,114),'The second line contains enough additional reliable source text.',fontsize=11)
    p.insert_text((40,70),'Verified Heading',fontsize=18)
    doc.save(file);doc.close()
    raw,n=app.read_pdf_cached(str(file))
    structured=app.App._prepare_structured_pdf_text(str(file),raw,n)
    assert structured.index('# Verified Heading') < structured.index(body)
    chunks,pages,meta=split_document_with_metadata(structured)
    idx=next(i for i,c in enumerate(chunks) if body in c.split('\n[...]')[0])
    assert pages[idx]==0 and meta[idx]['headings'][0][2]=='Verified Heading'


def test_ocr_prepared_text_is_never_reordered_with_pdf_glyphs(tmp_path,monkeypatch):
    import pdfchat_layout_repair as repair
    def fail(*args): pytest.fail('OCR text must not be mapped to PDF text glyphs')
    monkeypatch.setattr(repair,'repair_pdf_heading_order',fail)
    text='--- Sayfa 1 ---\nOCR metni\n## OCR başlığı'
    assert app.App._prepare_structured_pdf_text(str(tmp_path/'x.pdf'),text,1,ocr_used=True)==text
