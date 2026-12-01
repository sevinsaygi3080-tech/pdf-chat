"""Offline OCR question-style lexical candidates, never generative answers."""
from pathlib import Path
import fcntl
import os
import sqlite3
import pytest
import pdf_chat_app_v44 as app
import pdfchat_ocr_rank as rank
import pdfchat_ocr_index as ix
import pdfchat_ocr_compare as ocr
from pdfchat_local_actions import execute_local_action,parse_local_action,LocalAction
from test_ocr_compare import create_pdf
from test_ocr_index import setup_fake

class Lemma:
    is_active=True
    def get_stem(self,w):
        return {'kadınların':'kadın','kadınlar':'kadın','kadının':'kadın',
                'çalışması':'çalış','çalışmasıyla':'çalış','çalıştı':'çalış',
                'istihdamı':'istihdam'}.get(w,w)


def make(tmp_path,monkeypatch,contents):
    path=create_pdf(tmp_path,len(contents));pages=['x']*len(contents);setup_fake(monkeypatch)
    monkeypatch.setattr(ix,'compare_page',lambda p,ps,n:(ocr.Comparison(n,ps[n-1],contents[n-1],1,1,0),''))
    r,e=ix.build_index(path,pages,str(tmp_path))
    assert not e and r.count==len(contents)
    return path,pages


def test_parser_malformed_and_long_are_offline():
    assert parse_local_action('OCR dizininde kanıt ara: kadınların çalışması')==LocalAction('ocr_index_rank','kadınların çalışması')
    for q in ('OCR dizininde kanıt ara','OCR dizininde kanıt ara:', 'OCR dizininde kanıt ara: '+('a'*501), 'OCR dizininde kanıt ara: foo\nbar','OCR dizininde kanıt ara kadın'):
        assert parse_local_action(q).kind=='ocr_index_rank_help'


def test_stems_and_no_false_result_pages(tmp_path,monkeypatch):
    contents=['Orman ve deniz hakkında örnek.', 'Kadınlar çalıştı; istihdamı arttı.', 'Kadının istihdamı düştü.']
    path,pages=make(tmp_path,monkeypatch,contents)
    r,e=rank.search(path,pages,str(tmp_path),'kadınların çalışması',Lemma())
    assert not e and r.count==3 and r.chunks==3 and r.matched_chunks==2
    assert r.results[0].page==2 and 1 not in [x.page for x in r.results]
    for x in r.results:assert x.text==contents[x.page-1][x.start:x.end]
    out,sources=rank.format_result(r,e)
    assert sources==(2,3) and '0 API' in out and 'Kapsam uyarısı' in out and 'Zeyrek' in out
    assert 'fiziksel sayfa 2' in out and 'anlamsal arama' in out


def test_no_match_does_not_claim_absence(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['Kadınlar çalıştı.','İstihdam artıyor.'])
    r,e=rank.search(path,pages,str(tmp_path),'süperiletkenlik',Lemma())
    assert not e and not r.results and r.matched_chunks==0
    out,sources=rank.format_result(r,e)
    assert not sources and 'yokluğunu kanıtlamaz' in out


def test_partial_index_reports_missing_and_no_fake_sources(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['Kadınlar çalıştı.','Boş sayfa.','Çalışma raporu.'])
    db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:
        c.execute('DELETE FROM pages WHERE page=2')
        c.execute("UPDATE pages SET status='failed',text='' WHERE page=3")
    r,e=rank.search(path,pages,str(tmp_path),'kadınların çalışması',Lemma())
    assert not e and (r.count,r.failed,r.pending)==(1,1,1) and [x.page for x in r.results]==[1]
    assert 'işlenmeyen 1' in rank.format_result(r,e)[0]


def test_cancel_rejects_all_partial_results_and_unlocks(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['Kadınlar çalıştı.']*4);flag=[False]
    r,e=rank.search(path,pages,str(tmp_path),'kadınların çalışması',Lemma(),cancelled=lambda:flag[0],progress=lambda x:flag.__setitem__(0,'sayfa 2/' in x))
    assert r is None and 'durduruldu' in e
    r,e=rank.search(path,pages,str(tmp_path),'kadınların çalışması',Lemma())
    assert not e and r.results


def test_query_rules_and_zeyrek_availability(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['Kadınlar çalıştı.'])
    for question in ('','a'*501,'b\nc','a'*129,'bir ve ile'):
        assert rank.search(path,pages,str(tmp_path),question,Lemma())[0] is None
    class Unready(Lemma):is_active=False
    assert 'Zeyrek' in rank.search(path,pages,str(tmp_path),'kadınlar',Unready())[1]
    assert '32 farklı' in rank.search(path,pages,str(tmp_path),' '.join('kelime'+str(i) for i in range(33)),Lemma())[1]


def test_chunks_preserve_chars_and_do_not_cross_page(tmp_path,monkeypatch):
    contents=['kadın '+('alfabe '*300)+' çalıştı','kadın '+('muz '*600)]
    path,pages=make(tmp_path,monkeypatch,contents)
    r,e=rank.search(path,pages,str(tmp_path),'kadınlar çalışması',Lemma())
    assert not e and r.chunks>=4 and len([x for x in r.results if x.page==1])<=2
    for x in r.results:
        assert x.text==contents[x.page-1][x.start:x.end] and len(x.text)<=rank.CHUNK_CHARS
    assert ''.join(part for _,_,part in rank._chunks(contents[0]))==contents[0]


def test_reset_other_cache_engine_lock_and_changed_file(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['Kadınlar çalıştı.'])
    identity=ix.identify_pdf(path,1);fd=ix._locked(str(tmp_path),identity.pdf_hash)
    try:assert 'başka bir OCR' in rank.search(path,pages,str(tmp_path),'kadınların',Lemma())[1]
    finally:fcntl.flock(fd,fcntl.LOCK_UN);os.close(fd)
    monkeypatch.setattr(ix,'engine_signature',lambda:('b'*64,'other'))
    assert 'değişmiş' in rank.search(path,pages,str(tmp_path),'kadınların',Lemma())[1]
    with open(path,'ab') as f:f.write(b' ')
    assert rank.search(path,pages,str(tmp_path),'kadınların',Lemma())[0] is None


def test_local_action_no_api_exact_page_source(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['Kadınlar çalıştı.','Deniz orman.'])
    monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API çağrısı'))
    text='--- Sayfa 1 ---\na\f--- Sayfa 2 ---\nb'
    result=execute_local_action(parse_local_action('OCR dizininde kanıt ara: kadınların çalışması'),text,2,app._physical_pdf_pages,pdf_path=path,data_dir=str(tmp_path),lemmatizer=Lemma())
    assert result.pages==(1,) and '0 API' in result.text


def test_skips_extreme_word_without_lying(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['kadın '+'q'*129+' çalıştı'])
    r,e=rank.search(path,pages,str(tmp_path),'kadınların',Lemma())
    assert not e and r.ignored_long_words==1
    assert '128 karakter sınırı' in rank.format_result(r,e)[0]


def test_extreme_token_fragments_cannot_fake_query_word(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['q'*1000+' kadın'])
    r,e=rank.search(path,pages,str(tmp_path),'q'*100,Lemma())
    assert not e and not r.results and r.ignored_long_words>=2


def test_no_index_offers_correct_next_step(tmp_path,monkeypatch):
    path=create_pdf(tmp_path,1)
    r,e=rank.search(path,['a'],str(tmp_path),'kadınlar',Lemma())
    assert r is None and 'önce' in e and 'OCR dizini oluştur' in e


def test_missing_index_when_other_document_has_cache(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['Kadınlar çalıştı.'])
    import fitz
    other=tmp_path/'other.pdf';d=fitz.open();d.new_page();d.save(other);d.close()
    r,e=rank.search(str(other),['x'],str(tmp_path),'kadınlar',Lemma())
    assert r is None and 'OCR dizini oluştur' in e


from test_local_actions import GUI,setup_app,wait_for

@GUI
def test_gui_rank_background_cancel_cross_document_no_api(tmp_path,monkeypatch):
    import threading,time
    path,pages=make(tmp_path,monkeypatch,['Kadınlar çalıştı.']*3)
    monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'_lemmatizer',Lemma())
    monkeypatch.setattr(app,'call_api',lambda *a,**k:pytest.fail('API'))
    original=rank._terms;ids=[]
    def slow(*a,**k):
        ids.append(threading.get_ident());time.sleep(.20)
        yield from original(*a,**k)
    monkeypatch.setattr(rank,'_terms',slow)
    w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':'\f'.join(f'--- Sayfa {i+1} ---\nx' for i in range(3)), 'name':'test.pdf','pages':3}
        w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        ticks=[];w.after(100,lambda:(ticks.append(1),w.send_btn.invoke()))
        w.chat_box.insert('1.0','OCR dizininde kanıt ara: kadınlar');w._send();wait_for(w,lambda:len(w.history)==2,timeout=15)
        assert ids and ids[0]!=threading.get_ident() and ticks==[1]
        assert 'durduruldu' in w.history[-1]['content'] and not w.history[-1]['sources']
        w._cross_pdf_mode=True
        w.chat_box.insert('1.0','OCR dizininde kanıt ara: kadınlar');w._send();wait_for(w,lambda:len(w.history)==4)
        assert 'Çapraz PDF modunu kapatıp' in w.history[-1]['content']
    finally:w.destroy()


def test_turkish_dotted_i_does_not_mix_different_words(tmp_path,monkeypatch):
    path,pages=make(tmp_path,monkeypatch,['IŞIK aydınlıktır','İŞIK başka bir örnek'])
    r,e=rank.search(path,pages,str(tmp_path),'IŞIK',Lemma())
    assert not e and [x.page for x in r.results]==[1]


def test_offline_search_does_not_use_network(tmp_path,monkeypatch):
    import socket
    path,pages=make(tmp_path,monkeypatch,['Kadınlar çalıştı.'])
    monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('Ağ bağlantısı'))
    r,e=rank.search(path,pages,str(tmp_path),'kadınların çalışması',Lemma())
    assert not e and r.results and r.results[0].page==1


def _index_search(kind,path,pages,data,**kw):
    return (rank.search(path,pages,str(data),'kadınların çalışması',Lemma(),**kw) if kind=='rank' else
            ix.search_index(path,pages,str(data),'kadınlar',**kw))


def _index_format(kind,result,error):
    return rank.format_result(result,error) if kind=='rank' else ix.format_search(result,error)


@pytest.mark.parametrize('kind',['rank','literal'])
@pytest.mark.parametrize('state',['match','mismatch','invalid','unknown'])
def test_index_local_search_load_identity(tmp_path,monkeypatch,kind,state):
    import hashlib
    path,pages=make(tmp_path,monkeypatch,['Kadınlar çalıştı PRIVATE']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    expected={'match':sha,'mismatch':'0'*64,'invalid':'A'*64,'unknown':None}[state]
    r,e=_index_search(kind,path,pages,tmp_path,loaded_pdf_sha256=expected);text,src=_index_format(kind,r,e)
    if state in ('mismatch','invalid'):
        assert r is None and not src and 'PRIVATE' not in text and 'yeniden açın' in text
    else:
        assert r is not None and not e and src==(1,) and ('yükleme kimliği bilinmiyor' in text.lower())==(state=='unknown')


@pytest.mark.parametrize('kind',['rank','literal'])
def test_index_local_search_replaced_pdf_with_new_valid_index(tmp_path,monkeypatch,kind):
    import hashlib,fitz
    path,pages=make(tmp_path,monkeypatch,['Kadınlar çalıştı OLD']);old=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    new=tmp_path/'new.pdf'
    with fitz.open() as d:p=d.new_page();p.insert_text((30,70),'new document');d.save(new)
    os.replace(new,path);digest=hashlib.sha256(Path(path).read_bytes()).hexdigest();assert old!=digest
    monkeypatch.setattr(ix,'compare_page',lambda p,ps,n:(ocr.Comparison(n,ps[n-1],'Kadınlar çalıştı PRIVATE_NEW',1,1,0),''))
    b,e=ix.build_index(path,pages,str(tmp_path));assert not e and b.count==1
    r,e=_index_search(kind,path,pages,tmp_path,loaded_pdf_sha256=old);text,src=_index_format(kind,r,e)
    assert r is None and not src and 'PRIVATE_NEW' not in text and 'yeniden açın' in text
    r,e=_index_search(kind,path,pages,tmp_path,loaded_pdf_sha256=digest);assert r is not None and not e


@pytest.mark.parametrize('kind',['rank','literal'])
def test_index_local_search_snapshot_change_or_exception(tmp_path,monkeypatch,kind):
    import hashlib
    path,pages=make(tmp_path,monkeypatch,['Kadınlar çalıştı']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    r,e=_index_search(kind,path,pages,tmp_path,loaded_pdf_sha256=sha,snapshot_current=lambda:1/0)
    assert r is None and 'yeniden açın' in e
    changed=[False]
    def progress(msg):
        if 'fiziksel sayfa' in msg:changed[0]=True
    r,e=_index_search(kind,path,pages,tmp_path,loaded_pdf_sha256=sha,snapshot_current=lambda:not changed[0],progress=progress)
    assert changed[0] and r is None and 'yeniden açın' in e


@pytest.mark.parametrize('kind',['rank','literal'])
def test_index_local_search_same_stat_content_change_and_no_partial(tmp_path,monkeypatch,kind):
    import hashlib
    path,pages=make(tmp_path,monkeypatch,['Kadınlar çalıştı']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();frozen=ocr._stat(path)
    monkeypatch.setattr(ix,'_stat',lambda _:frozen);monkeypatch.setattr(rank,'_stat',lambda _:frozen);changed=[False]
    def progress(msg):
        if 'fiziksel sayfa' in msg and not changed[0]:
            data=Path(path).read_bytes();assert data.startswith(b'%PDF-1.')
            data=data[:7]+(b'6' if data[7:8]!=b'6' else b'7')+data[8:];Path(path).write_bytes(data);changed[0]=True
    r,e=_index_search(kind,path,pages,tmp_path,loaded_pdf_sha256=sha,progress=progress)
    assert changed[0] and r is None and 'değişti' in e


@pytest.mark.parametrize('kind',['rank','literal'])
def test_index_local_search_cancel_during_progress_no_partial(tmp_path,monkeypatch,kind):
    path,pages=make(tmp_path,monkeypatch,['Kadınlar çalıştı']);stopped=[False]
    def progress(msg):
        if 'fiziksel sayfa' in msg:stopped[0]=True
    r,e=_index_search(kind,path,pages,tmp_path,cancelled=lambda:stopped[0],progress=progress)
    assert stopped[0] and r is None and ('durduruldu' in e.lower() or 'iptal' in e.lower())


@pytest.mark.parametrize('kind',['rank','literal'])
def test_index_local_search_result_suppressed_when_snapshot_changes_during_format(tmp_path,monkeypatch,kind):
    import hashlib
    path,pages=make(tmp_path,monkeypatch,['Kadınlar çalıştı PRIVATE']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();changed=[False]
    module=rank if kind=='rank' else ix;attr='format_result' if kind=='rank' else 'format_search';original=getattr(module,attr)
    def formatter(*a,**kw):changed[0]=True;return original(*a,**kw)
    monkeypatch.setattr(module,attr,formatter)
    action=parse_local_action('OCR dizininde kanıt ara: kadınların çalışması' if kind=='rank' else 'OCR dizininde ara: kadınlar')
    r=execute_local_action(action,'--- Sayfa 1 ---\nx',1,app._physical_pdf_pages,pdf_path=path,data_dir=str(tmp_path),lemmatizer=Lemma(),loaded_pdf_sha256=sha,snapshot_current=lambda:not changed[0])
    assert not r.pages and 'PRIVATE' not in r.text and 'yeniden açın' in r.text


@GUI
@pytest.mark.parametrize('kind',['rank','literal'])
@pytest.mark.parametrize('state',['match','unknown','mismatch','record-change'])
def test_gui_index_search_identity_snapshot(tmp_path,monkeypatch,kind,state):
    import hashlib
    path,pages=make(tmp_path,monkeypatch,['Kadınlar çalıştı PRIVATE']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':'--- Sayfa 1 ---\nx','name':'x.pdf','pages':1,'loaded_pdf_sha256':'0'*64 if state=='mismatch' else (None if state=='unknown' else sha)}
        w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[];monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));monkeypatch.setattr(app,'_lemmatizer',Lemma())
        monkeypatch.setattr(app,'call_api',lambda *a,**kw:pytest.fail('API'));token=[];monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:(token.append(1) or None))
        module,attr=(rank,'search') if kind=='rank' else (ix,'search_index');original=getattr(module,attr)
        def mutate(*a,**kw):
            result=original(*a,**kw)
            if state=='record-change':
                with app.lock_mgr.acquire('pdf'):w.pdfs[path]={**w.pdfs[path]}
            return result
        monkeypatch.setattr(module,attr,mutate)
        w.chat_box.insert('1.0','OCR dizininde kanıt ara: kadınların çalışması' if kind=='rank' else 'OCR dizininde ara: kadınlar')
        w._send();wait_for(w,lambda:len(w.history)==2,timeout=15);w.update();out=w.history[-1]
        if state in ('mismatch','record-change'):
            assert not out['sources'] and 'yeniden açın' in out['content'] and 'PRIVATE' not in out['content']
        else:
            assert out['sources']==[1] and ('yükleme kimliği bilinmiyor' in out['content'].lower())==(state=='unknown')
        assert not token
    finally:w.destroy()


@GUI
def test_gui_literal_search_stops_without_partial_results(tmp_path,monkeypatch):
    import threading,time
    path,pages=make(tmp_path,monkeypatch,['Kadınlar çalıştı']*2);w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':'--- Sayfa 1 ---\nx\f--- Sayfa 2 ---\nx','name':'x.pdf','pages':2};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path));real=ix._search_text;ids=[]
        def slow(*a,**kw):ids.append(threading.get_ident());time.sleep(.3);return real(*a,**kw)
        monkeypatch.setattr(ix,'_search_text',slow);w.after(100,lambda:w.send_btn.invoke())
        w.chat_box.insert('1.0','OCR dizininde ara: kadınlar');w._send();wait_for(w,lambda:len(w.history)==2,timeout=15)
        assert ids and ids[0]!=threading.get_ident() and 'durduruldu' in w.history[-1]['content'].lower() and not w.history[-1]['sources']
    finally:w.destroy()


@pytest.mark.parametrize('kind',['rank','literal'])
def test_index_local_search_performs_two_hashes(tmp_path,monkeypatch,kind):
    import hashlib
    path,pages=make(tmp_path,monkeypatch,['Kadınlar çalıştı']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();original=ix.identify_pdf;calls=[]
    def tracked(*a,**kw):calls.append(1);return original(*a,**kw)
    monkeypatch.setattr(ix if kind=='literal' else rank,'identify_pdf',tracked)
    r,e=_index_search(kind,path,pages,tmp_path,loaded_pdf_sha256=sha)
    assert r is not None and not e and len(calls)==2


def test_document_ocr_question_still_uses_only_two_hashes(tmp_path,monkeypatch):
    import hashlib
    from test_ocr_index_question import call
    path,pages=make(tmp_path,monkeypatch,['Kadınlar çalıştı']);sha=hashlib.sha256(Path(path).read_bytes()).hexdigest();calls=[];original=ix.identify_pdf;http=[]
    def tracked(*a,**kw):calls.append(1);return original(*a,**kw)
    monkeypatch.setattr(ix,'identify_pdf',tracked);monkeypatch.setattr(rank,'identify_pdf',tracked)
    monkeypatch.setattr(app,'_call_economic_summary_once',lambda *a,**kw:(http.append(1) or ('Yanıt\nKAYNAKLAR: Sayfa 1','stop')))
    out,src,_,online=call(path,pages,tmp_path,loaded_pdf_sha256=sha)
    assert online and src==[1] and http==[1] and len(calls)==2
