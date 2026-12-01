"""Read-only, conservative OCR candidate shortlist based on text coverage.

This does not start OCR, modify the index, infer scan type, or guarantee that a
candidate is useful. A missing/inaccessible index is never treated as pending.
"""
from dataclasses import dataclass
import pdfchat_text_ocr_coverage as coverage_map
from pdfchat_ocr_index import _guard_loaded_identity
from pdfchat_ocr_compare import _stat

MAX_SUGGESTIONS=3

@dataclass(frozen=True)
class Triage:
    coverage:coverage_map.Coverage
    candidates:tuple[tuple[int,str],...]
    total_candidates:int|None
    visual_candidates:tuple[tuple[int,str],...]=()
    total_visual:int|None=None
    image_cues:tuple=()


def triage(path,pages,data_dir,first=None,last=None,*,cancelled=lambda:False,progress=lambda _:None,
           loaded_pdf_sha256=None,snapshot_current=lambda:True):
    r,error=coverage_map.coverage(path,pages,data_dir,first,last,cancelled=cancelled,progress=progress,
                                  loaded_pdf_sha256=loaded_pdf_sha256,snapshot_current=snapshot_current)
    if error or r is None:return None,error or 'Kapsam haritası oluşturulamadı.'
    if cancelled():return None,'İşlem durduruldu; kısmi sonuç gösterilmedi.'
    def check_snapshot():
        if cancelled():return 'İşlem durduruldu; kısmi sonuç gösterilmedi.'
        try:
            _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,r.native)
            if _stat(path)!=r.native.pdf_stat:raise RuntimeError('PDF işlem sırasında değişti; belgeyi yeniden açın.')
        except (OSError,ValueError,RuntimeError) as exc:return str(exc)+' Kısmi sonuç gösterilmedi.'
        if cancelled():return 'İşlem durduruldu; kısmi sonuç gösterilmedi.'
        return ''
    def image_progress(message):
        progress(message)
        if cancelled():raise InterruptedError('İşlem durduruldu.')
        _guard_loaded_identity(loaded_pdf_sha256,snapshot_current,r.native)
        if _stat(path)!=r.native.pdf_stat:raise RuntimeError('PDF işlem sırasında değişti; belgeyi yeniden açın.')
    if r.ocr is None:
        # Do not equate an unavailable index with pending OCR pages.  This
        # fallback uses only fully read PDF text and is explicitly visual.
        visual=[]
        for p in r.native.pages:
            if cancelled():return None,'İşlem durduruldu; kısmi sonuç gösterilmedi.'
            if p.state=='complete' and p.nonspace<=coverage_map.SHORT_NONSPACE:
                visual.append((p.page,'boş' if p.nonspace==0 else 'kısa'))
        visual.sort(key=lambda item:(item[1]!='boş',item[0]))
        if cancelled():return None,'İşlem durduruldu; kısmi sonuç gösterilmedi.'
        chosen=tuple(visual[:MAX_SUGGESTIONS])
        from pdfchat_page_image_cues import inspect_images
        error=check_snapshot()
        if error:return None,error
        cues,error=inspect_images(path,r.native,(p for p,_ in chosen),cancelled=cancelled,progress=image_progress)
        if error or cues is None:return None,error or 'Görüntü yerleşimi incelenemedi.'
        error=check_snapshot()
        if error:return None,error
        return Triage(r,(),None,chosen,len(visual),cues),''
    candidates=[]
    for p,status in zip(r.native.pages,r.ocr.statuses,strict=True):
        if cancelled():return None,'İşlem durduruldu; kısmi sonuç gösterilmedi.'
        if p.state=='complete' and p.nonspace<=coverage_map.SHORT_NONSPACE and status=='pending':
            candidates.append((p.page,'boş' if p.nonspace==0 else 'kısa'))
    # An explicit, deterministic triage convention—not a relevance or quality ranking.
    candidates.sort(key=lambda item:(item[1]!='boş',item[0]))
    chosen=tuple(candidates[:MAX_SUGGESTIONS])
    from pdfchat_page_image_cues import inspect_images
    error=check_snapshot()
    if error:return None,error
    cues,error=inspect_images(path,r.native,(p for p,_ in chosen),cancelled=cancelled,progress=image_progress)
    if error or cues is None:return None,error or 'Görüntü yerleşimi incelenemedi.'
    error=check_snapshot()
    if error:return None,error
    return Triage(r,chosen,len(candidates),image_cues=cues),''


def format_result(result,error):
    if error:return 'Yerel OCR adayları belirlenemedi: '+error+' Yeni OCR ve çevrimiçi istek yapılmadı.',()
    r=result.coverage;n=r.native;o=r.ocr
    incomplete=sum(p.state!='complete' for p in n.pages)
    image_cues={cue.page:cue for cue in result.image_cues}
    lines=['**PDF/OCR inceleme adayları — 0 API çağrısı**',
           f'Fiziksel {n.first}–{n.last}; kapsamda {len(n.pages)} / belgede {n.total} sayfa. '
           f'Kısaltılmış, okunamayan veya sınır nedeniyle atlanan PDF sayfası: {incomplete}.']
    if o is None:
        reason=(r.ocr_error or 'Dizin okunamadı.').replace('; önce “OCR dizini oluştur” yazın.','.')
        lines.append('**OCR durumu bilinmiyor:** '+reason+
                     ' İşlenmemiş OCR sayfa veya aday sayısı varsayılmadı; OCR için seçim veya komut önerisi yapılmadı.')
        lines.append(f'**Yalnız PDF metnine göre görsel inceleme:** {result.total_visual} sayfa; '
                     f'gösterilen {len(result.visual_candidates)}. Tam okunmuş boş veya 1–50 boşluk dışı '
                     'karakterli PDF metni ölçütü kullanıldı; OCR durumları bilinmiyor. '
                     'Önce boş, sonra kısa metin ve her grupta fiziksel sıra kullanılır; bu önem veya doğruluk sıralaması değildir.')
        for number,kind in result.visual_candidates:
            lines.append(f'• **Fiziksel sayfa {number}:** PDF metni {kind}; OCR durumu bilinmiyor. '
                         'Yalnız sayfa görselini inceleme adayıdır.')
        if not result.visual_candidates:
            lines.append('Tam okunmuş boş/kısa PDF metinli sayfa bulunmadı; bu OCR gerektirmediği veya belgenin eksiksiz olduğu anlamına gelmez.')
    else:
        lines.append(f'**Bu kapsamda aday: {result.total_candidates}; gösterilen: {len(result.candidates)}.** '
                     'Ölçüt: tam okunmuş boş veya 1–50 boşluk dışı karakterli PDF metni ve kayıtlı OCR dizininde işlenmemiş durum. '
                     f'Motor: {o.signature_state}.')
        if result.candidates:
            lines.append('Sıralama, metni boş olanlar önce, ardından kısa olanlar ve her grupta fiziksel sayfa sırasıdır; '
                         'önem veya doğruluk sıralaması değildir.')
            for number,kind in result.candidates:
                lines.append(f'• **Fiziksel sayfa {number}:** PDF metni {kind}; OCR dizininde işlenmemiş. '
                             f'İsterseniz ayrıca: `OCR dizini oluştur: {number}`')
            lines.append('Bu komutları çalıştırmak yeni yerel OCR yapabilir ve OCR metnini diske kaydeder; '
                         'bu rapor onları çalıştırmaz. Durumlar sonradan değişebilir; dizinleme sırasında '
                         'PDF/motor ve mevcut kayıt yeniden kontrol edilir. Motor doğrulanamazsa OCR başlatılamayabilir.')
        else:
            lines.append('Bu ölçütlere uyan sayfa bulunmadı; bu, belgenin OCR gerektirmediğini veya eksiksiz olduğunu kanıtlamaz.')
    if image_cues:
        lines.append('**Gömülü görüntü yerleşimi ipuçları — yalnız yukarıdaki seçili sayfalar:**')
        for cue in result.image_cues:
            if cue.state=='limit':
                detail='yerleşim sayısı inceleme sınırını aştı; görüntü durumu bilinmiyor'
            elif cue.state!='ok':
                detail='yerleşimler okunamadı; görüntü durumu bilinmiyor'
            else:
                detail=(f'{cue.count} görüntü yerleşimi; en büyük sayfayla kesişen dikdörtgen kutu yaklaşık '
                        f'%{cue.largest_percent:.1f} (görünür piksel veya gerçek görüntü alanı değil)')
            lines.append(f'• Fiziksel sayfa {cue.page}: {detail}.')
        lines.append('Yerleşim kutuları görünürlük, kırpma yolu, saydamlık, maske veya üstünü örten nesneleri değerlendirmez; '
                     'tekrarlanan yerleşimler ayrı sayılabilir. Vektörler, anotasyonlar ve algılanamayan içerikler dışarıda kalabilir. '
                     'Yüzde dikdörtgenin tahmini alanıdır, kutuların toplamı veya sayfa görüntüsünün kaplanan alanı değildir. '
                     'Görüntü varlığı/yokluğu tarama, önem, metin, OCR gereksinimi veya doğruluk kanıtı değildir. '
                     'En fazla 512 yerleşim/sayfa değerlendirilir; PyMuPDF listesini bu sınırdan önce oluşturur, süre/bellek ve anında iptal garantisi yoktur.')
    lines.append('Boş/kısa metin sayfanın taranmış, hatalı, önemsiz veya OCR’a ihtiyaç duyduğunun kanıtı değildir. '
                 'Görseli kontrol edin; mevcut OCR doğru veya eksiksiz olmak zorunda değildir. '
                 'Kayıtlı boş veya hatalı OCR sayfaları bu işlenmemiş listesine katılmaz. '
                 'PDF metni ve OCR ayrı anlık okumalardır; eşzamanlı değişiklikler mümkün. '
                 'Sayfa başına 100.000, toplam 20.000.000 karakter sınırı ham PyMuPDF çıkarımından sonra uygulanır; '
                 'süre/bellek ve anında iptal garantisi yoktur. Yeni OCR, model veya çevrimiçi istek yapılmadı. '
                 'Sayfa durumları sohbet geçmişine kaydedilebilir ve sonraki normal isteğe eklenebilir; kaynak metin gösterilmez.')
    if not r.identity_known:
        lines.append('**Dosya kimliği uyarısı:** Yükleme kimliği bilinmiyor; disk PDF ile yüklenmiş belgenin aynı olduğu doğrulanamadı. Belgeyi yeniden açın.')
    return '\n\n'.join(lines),()
