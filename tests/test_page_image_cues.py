"""Bounded PDF image bbox cues: not rendering or scan detection."""
from pathlib import Path
import io,math,os,socket,sqlite3,threading
import fitz,pytest
from PIL import Image
import pdf_chat_app_v44 as app
import pdfchat_page_image_cues as cue
import pdfchat_text_ocr_coverage as cov
import pdfchat_ocr_triage as triage
import pdfchat_ocr_index as ix
import pdfchat_ocr_compare as ocr
from test_local_actions import GUI,setup_app,wait_for
from test_ocr_index_compare import sample
from test_ocr_index_pages_question import structured


def idle(w,n):return len(w.history)==n and not app.lock_mgr._locks['send'][1].locked()


def images_pdf(tmp_path):
    b=io.BytesIO();Image.new('RGB',(10,10),'white').save(b,format='PNG');image=b.getvalue()
    doc=fitz.open();p=doc.new_page(width=400,height=600);p.insert_image(p.rect,stream=image,keep_proportion=False)
    p=doc.new_page(width=400,height=600);p.insert_image(fitz.Rect(50,100,250,300),stream=image,keep_proportion=False);p.set_rotation(90);p.set_cropbox(fitz.Rect(50,50,350,450))
    p=doc.new_page(width=400,height=600);p.draw_rect(fitz.Rect(0,0,400,600),fill=(0.3,0.3,0.3))
    p=doc.new_page(width=400,height=600);p.insert_image(fitz.Rect(0,0,200,300),stream=image,keep_proportion=False);p.insert_image(fitz.Rect(0,0,200,300),stream=image,keep_proportion=False)
    path=tmp_path/'images.pdf';doc.save(path);doc.close();return str(path),['']*4


def test_unknown_index_receives_only_three_read_only_image_cues(tmp_path,monkeypatch):
    path,pages=images_pdf(tmp_path);data=tmp_path/'absent';before=Path(path).read_bytes()
    monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'));monkeypatch.setattr(ix,'compare_page',lambda *a,**k:pytest.fail('OCR'))
    r,e=triage.triage(path,pages,str(data));assert not e and r.total_candidates is None and r.total_visual==4
    assert r.visual_candidates==((1,'boş'),(2,'boş'),(3,'boş'))
    assert [(x.page,x.state,x.count,x.largest_percent) for x in r.image_cues]==[(1,'ok',1,100.0),(2,'ok',1,33.3),(3,'ok',0,0.0)]
    out,src=triage.format_result(r,e);assert not src and 'OCR durumu bilinmiyor' in out and 'OCR dizini oluştur' not in out
    assert '1 görüntü yerleşimi' in out and '%100.0' in out and '%33.3' in out and '0 görüntü yerleşimi' in out
    assert 'görünür piksel veya gerçek görüntü alanı değil' in out and 'tarama, önem, metin, OCR gereksinimi' in out
    assert 'Fiziksel sayfa 4:' not in out and Path(path).read_bytes()==before and not data.exists()


def test_rotated_cropped_overlap_are_largest_rect_not_union(tmp_path):
    path,pages=images_pdf(tmp_path);r,e=triage.triage(path,pages,str(tmp_path/'none'),4,4);assert not e
    x=r.image_cues[0];assert x.count==2 and x.largest_percent==25.0
    out,_=triage.format_result(r,e);assert '2 görüntü yerleşimi' in out and '%25.0' in out and 'kutuların toplamı' in out


def test_existing_index_keeps_pending_selection_and_priorities(tmp_path,monkeypatch):
    path,pages=sample(tmp_path,monkeypatch,['N']*3,['OCR']*3);db=next((tmp_path/'cache/ocr_indexes').glob('*.sqlite3'))
    with sqlite3.connect(db) as c:c.execute('DELETE FROM pages WHERE page IN (1,3)')
    before=db.read_bytes();monkeypatch.setattr(fitz.Page,'get_text',lambda *a,**k:'')
    r,e=triage.triage(path,pages,str(tmp_path));assert not e and r.candidates==((1,'boş'),(3,'boş'))
    assert [x.page for x in r.image_cues]==[1,3] and db.read_bytes()==before
    out,_=triage.format_result(r,e);assert 'OCR dizini oluştur: 1' in out and 'OCR dizini oluştur: 3' in out and 'yerleşim' in out


@pytest.mark.parametrize('kind',['limit','bad_bbox','nan','exception'])
def test_bad_or_excess_image_metadata_is_unknown_not_zero(tmp_path,monkeypatch,kind):
    path,pages=images_pdf(tmp_path)
    def bad(*a,**k):
        if kind=='limit':return [{'bbox':(0,0,2,2)}]*(cue.MAX_IMAGES+1)
        if kind=='bad_bbox':return [{'bbox':(1,2)}]
        if kind=='nan':return [{'bbox':(0,0,math.nan,2)}]
        raise ValueError('bad page')
    monkeypatch.setattr(fitz.Page,'get_image_info',bad)
    r,e=triage.triage(path,pages,str(tmp_path/'absent'),1,1);assert not e
    assert r.image_cues[0].state==('limit' if kind=='limit' else 'unknown')
    assert r.image_cues[0].count is None and r.image_cues[0].largest_percent is None
    out,_=triage.format_result(r,e);assert 'görüntü durumu bilinmiyor' in out and '0 görüntü yerleşimi' not in out


def test_cancellation_and_memory_error_discard_entire_result(tmp_path,monkeypatch):
    path,pages=images_pdf(tmp_path);stop=[False]
    def progress(s):
        if 'görüntü yerleşimleri' in s:stop[0]=True
    r,e=triage.triage(path,pages,str(tmp_path/'none'),cancelled=lambda:stop[0],progress=progress)
    assert not r and 'durduruldu' in e and 'kısmi sonuç' in e
    def oom(*a,**k):raise MemoryError()
    monkeypatch.setattr(fitz.Page,'get_image_info',oom)
    r,e=triage.triage(path,pages,str(tmp_path/'none'));assert not r and 'bellek yetersiz' in e


def test_pdf_change_during_image_scan_rejects_everything(tmp_path,monkeypatch):
    path,pages=images_pdf(tmp_path);original=fitz.Page.get_image_info
    def change(page,*a,**k):
        value=original(page,*a,**k)
        with open(path,'ab') as f:f.write(b' ')
        return value
    monkeypatch.setattr(fitz.Page,'get_image_info',change)
    r,e=triage.triage(path,pages,str(tmp_path/'none'),1,1);assert not r and ('değişti' in e or 'doğrulanamadı' in e)
    out,src=triage.format_result(r,e);assert not src and 'kısmi sonuç' in out.lower() and 'OCR ve çevrimiçi istek yapılmadı' in out


def test_direct_cue_bad_range_rejected_without_pdf(tmp_path):
    path,pages=images_pdf(tmp_path);r,e=cov.coverage(path,pages,str(tmp_path/'none'));assert not e
    for numbers in ((1,1),(1,2,3,4),(0,),(5,),(True,)):
        result,error=cue.inspect_images(path,r.native,numbers);assert result is None and 'doğrulanamadı' in error


@GUI
def test_gui_offline_candidate_with_image_metadata(tmp_path,monkeypatch):
    path,pages=images_pdf(tmp_path);before=Path(path).read_bytes();w=setup_app(monkeypatch)
    try:
        w.pdfs[path]={'text':structured(4),'name':'x.pdf','pages':4};w.pdf_histories[path]=[];w.active_pdf_path=path;w.history=[]
        monkeypatch.setattr(app,'DATA_DIR',str(tmp_path/'absent'));monkeypatch.setattr(app,'_get_hf_tokenizer',lambda:pytest.fail('tokenizer'))
        monkeypatch.setattr(socket.socket,'connect',lambda *a,**k:pytest.fail('ağ'));monkeypatch.setattr(ix,'compare_page',lambda *a,**k:pytest.fail('OCR'))
        ids=[];old=cue.inspect_images
        def monitored(*a,**k):ids.append(threading.get_ident());return old(*a,**k)
        monkeypatch.setattr(cue,'inspect_images',monitored)
        w.chat_box.insert('1.0','PDF OCR adayları: 1-2');w._send();wait_for(w,lambda:idle(w,2),timeout=30)
        out=w.history[-1]['content'];assert '%100.0' in out and '%33.3' in out and 'OCR durumu bilinmiyor' in out
        assert ids and ids[0]!=threading.get_ident() and not w.history[-1]['sources']
        assert 'token tahmini güncellenmedi' in w.token_lbl.cget('text') and not (tmp_path/'absent').exists()
        assert Path(path).read_bytes()==before
    finally:w.destroy()


@pytest.mark.parametrize('rotation',[0,90,180,270])
def test_rotation_uses_unrotated_crop_coordinate_space(tmp_path,rotation):
    b=io.BytesIO();Image.new('RGB',(10,10),'white').save(b,format='PNG')
    doc=fitz.open();p=doc.new_page(width=400,height=600)
    p.insert_image(fitz.Rect(50,100,250,300),stream=b.getvalue(),keep_proportion=False)
    p.set_cropbox(fitz.Rect(50,50,350,450));p.set_rotation(rotation)
    path=tmp_path/'rotate.pdf';doc.save(path);doc.close()
    r,e=triage.triage(str(path),[''],str(tmp_path/'empty'));assert not e
    assert r.image_cues[0].count==1 and r.image_cues[0].largest_percent==33.3


def test_nonintersecting_bbox_is_zero_rect_area_not_absence(tmp_path,monkeypatch):
    path,pages=images_pdf(tmp_path)
    monkeypatch.setattr(fitz.Page,'get_image_info',lambda *a,**k:[{'bbox':(500,700,700,900)}])
    r,e=triage.triage(path,pages,str(tmp_path/'none'),1,1);assert not e
    assert r.image_cues[0].count==1 and r.image_cues[0].largest_percent==0.0
    out,_=triage.format_result(r,e);assert '1 görüntü yerleşimi' in out and 'görünür piksel veya gerçek görüntü alanı değil' in out


def test_cancel_during_image_extraction_discards_all(tmp_path,monkeypatch):
    path,pages=images_pdf(tmp_path);original=fitz.Page.get_image_info;stop=[False]
    def fetch(page,*a,**k):
        result=original(page,*a,**k);stop[0]=True;return result
    monkeypatch.setattr(fitz.Page,'get_image_info',fetch)
    r,e=triage.triage(path,pages,str(tmp_path/'none'),cancelled=lambda:stop[0])
    assert r is None and 'durduruldu' in e
