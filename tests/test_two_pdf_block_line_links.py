"""Every displayed difference-block row has a bound global candidate identity."""
import re
import pytest
from pdfchat_local_actions import parse_local_action, LocalAction
from test_document_compare import text, setup_two_pdf_gui, send_gui
from test_local_actions import GUI


def docs(n=25):
    return (text('\n'.join(f'LEFT{i:02d}_'+('l'*220) for i in range(n))),
            text('\n'.join(f'RIGHT{i:02d}_'+('r'*220) for i in range(n))))


def test_block_and_continuation_links_are_global_candidates_for_both_sources():
    from pdfchat_document_compare import (compare_page_details,diff_candidate_block,format_diff_candidate_block,
        diff_block_window,format_diff_block_window,slice_diff_line)
    a,b=docs();base=compare_page_details(a,1,b,1,1);fp=base.fingerprint
    all_rows=[]
    for first in range(1,base.total_rows+1,20):
        part=compare_page_details(a,1,b,1,1,first=first,last=first+19,fingerprint=fp)
        all_rows.extend(part.rows)
    expected={(s,n):i for i,(s,n,v) in enumerate(all_rows,1)}
    block=diff_candidate_block(a,1,b,1,1,1,fp)
    out=format_diff_candidate_block(block,'a','b')
    for source,rows in ((1,block.left_rows),(2,block.right_rows)):
        for number,value in rows:
            ordinal=expected[source,number]
            cmd=f'PDF fark satırı: 1 | {ordinal} | 161-{len(value)} | {fp}'
            assert cmd in out and f'[fark adayı {ordinal}]' in out
            part=slice_diff_line(a,1,b,1,1,ordinal,161,len(value),fp)
            assert (part.source,part.line_number,part.fragment)==(source,number,value[160:])
    window=diff_block_window(a,1,b,1,1,1,2,11,20,fp)
    wout=format_diff_block_window(window,'a','b')
    for number,value in window.rows:
        ordinal=expected[2,number]
        assert f'[fark adayı {ordinal}]' in wout
        assert f'PDF fark satırı: 1 | {ordinal} | 161-{len(value)} | {fp}' in wout
        part=slice_diff_line(a,1,b,1,1,ordinal,161,len(value),fp)
        assert (part.source,part.line_number,part.fragment)==(2,number,value[160:])


def test_candidate_mapping_respects_separate_blocks_repeat_and_one_sided():
    from pdfchat_document_compare import compare_page_details,diff_candidate_block,format_diff_candidate_block,diff_block_window
    a=text('baş\n'+'\n'.join('a'+str(i)+'x'*180 for i in range(12))+'\nortak\neski\nson')
    b=text('baş\n'+'\n'.join('b'+str(i)+'y'*180 for i in range(12))+'\nortak\nyeni\nson')
    initial=compare_page_details(a,1,b,1,1);fp=initial.fingerprint
    block=diff_candidate_block(a,1,b,1,1,1,fp)
    out=format_diff_candidate_block(block,'a','b')
    assert 'ortak' not in out and 'eski' not in out and 'yeni' not in out
    other=diff_block_window(a,1,b,1,1,1,2,11,12,fp)
    assert len(other.rows)==2
    for number,value in other.rows:
        # The exact source and physical line must identify the globally numbered candidate.
        ordinal=other.candidate_positions[other.rows.index((number,value))]
        actual=compare_page_details(a,1,b,1,1,first=ordinal,last=ordinal,fingerprint=fp).rows[0]
        assert actual==(2,number,value)
    x,y=text('ortak\nson'),text('ortak\n'+'v'*200+'\nson')
    t=compare_page_details(x,1,y,1,1).fingerprint
    report=format_diff_candidate_block(diff_candidate_block(x,1,y,1,1,1,t),'a','b')
    assert 'Bu blokta satır yok' in report and f'PDF fark satırı: 1 | 1 | 161-200 | {t}' in report


def test_rejects_inconsistent_mapping_instead_of_linking_to_wrong_row(monkeypatch):
    import dataclasses
    import pdfchat_document_compare as dc
    a,b=docs(2);fp=dc.compare_page_details(a,1,b,1,1).fingerprint
    original=dc.compare_page_details
    def corrupt(*args,**kwargs):
        result=original(*args,**kwargs)
        positions=list(result.candidate_positions)
        # Leave selected candidate 1 intact; corrupt two *other* ordinals.
        positions[1],positions[2]=positions[2],positions[1]
        return dataclasses.replace(result,candidate_positions=tuple(positions))
    monkeypatch.setattr(dc,'compare_page_details',corrupt)
    with pytest.raises(dc.PageDiffError,match='aday'):
        dc.diff_candidate_block(a,1,b,1,1,1,fp)


def test_mapping_keeps_previous_v4_fingerprint_and_binds_snapshot():
    from pdfchat_document_compare import compare_page_details,diff_candidate_block,PageDiffError
    a=text('\n'.join('A%02d'%i for i in range(15)));b=text('\n'.join('B%02d'%i for i in range(15)))
    binding=('file1','name1','known:xx','file2','name2','unknown')
    # Obtained independently from the previously delivered V4 ZIP.
    fp='4be28d12de31906898ff733ed489ca02fc6960699acc3c92665d848ef5f3e183'
    assert compare_page_details(a,1,b,1,1,binding=binding).fingerprint==fp
    assert diff_candidate_block(a,1,b,1,1,1,fp,binding=binding).fingerprint==fp
    with pytest.raises(PageDiffError):diff_candidate_block(a,1,b,1,1,1,fp,binding=('other',))


@GUI
@pytest.mark.parametrize('cross',[False,True])
def test_gui_links_unselected_other_document_line_to_its_exact_slice(tmp_path,monkeypatch,cross):
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch,cross)
    try:
        a,b=docs();w.pdfs[paths[0]]['text']=text('same',a.split('\n',1)[1]);w.pdfs[paths[1]]['text']=text('same',b.split('\n',1)[1])
        report=send_gui(w,'PDF sayfa farkı: 2')
        cmd=re.search(r'PDF fark bloğu: 2 \| <aday no> \| [0-9a-f]{64}',report).group().replace('<aday no>','1')
        w.history=[];w.pdf_histories[paths[0]]=[];report=send_gui(w,cmd)
        cont=re.search(r'PDF fark bloğu devamı: 2 \| 1 \| 2 \| 11-20 \| [0-9a-f]{64}',report).group()
        w.history=[];w.pdf_histories[paths[0]]=[];report=send_gui(w,cont)
        # Select a line belonging to document 2 and not the original candidate 1.
        report_line=next(line for line in report.splitlines() if 'RIGHT10_' in line)
        candidate=int(re.search(r'\[fark adayı (\d+)\]',report_line).group(1))
        link=re.search(r'PDF fark satırı: 2 \| '+str(candidate)+r' \| 161-228 \| [0-9a-f]{64}',report).group()
        assert candidate!=1 and parse_local_action(link).kind=='two_pdf_line_slice'
        w.history=[];w.pdf_histories[paths[0]]=[];out=send_gui(w,link)
        assert 'Belge 2, yüklü metin satırı 11' in out and 'r'*68 in out and 'l'*68 not in out
        assert w.history[-1]['model']=='yerel' and w.history[-1]['verbatim'] and not w.history[-1]['sources']
    finally:w.destroy()


@GUI
def test_gui_stale_generated_link_rejected_without_text(tmp_path,monkeypatch):
    from pathlib import Path
    w,paths=setup_two_pdf_gui(tmp_path,monkeypatch)
    try:
        a,b=docs(3);w.pdfs[paths[0]]['text']=text('same',a.split('\n',1)[1]);w.pdfs[paths[1]]['text']=text('same',b.split('\n',1)[1])
        report=send_gui(w,'PDF sayfa farkı: 2')
        cmd=re.search(r'PDF fark bloğu: 2 \| <aday no> \| [0-9a-f]{64}',report).group().replace('<aday no>','1')
        w.history=[];w.pdf_histories[paths[0]]=[];report=send_gui(w,cmd)
        line=next(line for line in report.splitlines() if 'RIGHT00_' in line)
        candidate=int(re.search(r'\[fark adayı (\d+)\]',line).group(1))
        link=re.search(r'PDF fark satırı: 2 \| '+str(candidate)+r' \| 161-228 \| [0-9a-f]{64}',report).group()
        Path(paths[1]).write_bytes(b'changed')
        w.history=[];w.pdf_histories[paths[0]]=[];out=send_gui(w,link)
        assert 'değişti' in out.lower() and 'r'*68 not in out
    finally:w.destroy()


def test_unselected_block_line_can_continue_past_2000_unicode_codepoints():
    from pdfchat_document_compare import (compare_page_details,diff_candidate_block,format_diff_candidate_block,
        slice_diff_line,format_diff_line_slice)
    line='prefixé🙂e\u0301'+('z'*2400)+'SON'
    a,b=text('old'),text(line)
    result=compare_page_details(a,1,b,1,1);fp=result.fingerprint
    out=format_diff_candidate_block(diff_candidate_block(a,1,b,1,1,1,fp),'a','b')
    command=re.search(r'PDF fark satırı: 1 \| 2 \| 161-2160 \| [0-9a-f]{64}',out).group()
    assert parse_local_action(command)==LocalAction('two_pdf_line_slice',f'1|2|161-2160|{fp}')
    part=slice_diff_line(a,1,b,1,1,2,161,2160,fp)
    assert f'PDF fark satırı: 1 | 2 | 2161-{len(line)} | {fp}' in format_diff_line_slice(part,'a','b')
    end=slice_diff_line(a,1,b,1,1,2,2161,len(line),fp)
    assert line[:160]+part.fragment+end.fragment==line
