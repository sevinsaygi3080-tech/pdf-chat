"""BM25 cached stems must match the live stemming/chunking pipeline."""
import types
import pytest
import pdf_chat_app_v44 as app
import merged_auxiliary_modules as aux

TEXT='--- Sayfa 1 ---\nKitaplar ve kitapların dünyası hakkında yazılar.\f--- Sayfa 2 ---\nDeniz ve orman hakkında farklı bilgiler.'


def real_index():
    lemma=app.TurkishLemmatizer();assert lemma._ensure_loaded()
    idx=app.BM25PageIndex(lemma);idx.build(TEXT);assert idx.is_ready
    return idx,lemma


@pytest.fixture(scope='module')
def real():
    # Zeyrek yüklemesi (~8 sn) ve indeks kurulumu (~5.6 sn) pahalı: modül
    # içindeki testler aynı lemma/indeksi paylaşır. Durum bozan testler
    # (yeniden build, özel analyzer) kendi indeksini kurar.
    return real_index()


def test_bm25_signature_roundtrip_and_legacy_cache_rebuilt(real):
    pytest.importorskip("bm25s");pytest.importorskip("rank_bm25")
    idx,lemma=real;data=app._serialize_index(idx,'bm25')
    assert data['_ver']==5 and len(data['_bm25_pipeline_signature'])==64
    restored=app._deserialize_index(data,'bm25',lemma)
    assert restored and restored._corpus_tokens==idx._corpus_tokens
    assert restored.get_top_pages('kitaplar',10)==idx.get_top_pages('kitaplar',10)
    old=dict(data);old['_ver']=4;old.pop('_bm25_pipeline_signature')
    assert app._deserialize_index(old,'bm25',lemma) is None


def test_changed_suffix_rules_make_preexisting_cache_incompatible(monkeypatch, real):
    pytest.importorskip("bm25s");pytest.importorskip("rank_bm25")
    idx,lemma=real;data=app._serialize_index(idx,'bm25')
    monkeypatch.setattr(app,'TURKISH_SUFFIXES',app.TURKISH_SUFFIXES+['yepyeni_test_eki'])
    assert app._deserialize_index(data,'bm25',lemma) is None
    with pytest.raises(ValueError):app._serialize_index(idx,'bm25')


def test_changed_bm25_tokenizer_rejects_existing_cache(monkeypatch, real):
    pytest.importorskip("bm25s");pytest.importorskip("rank_bm25")
    idx,lemma=real;data=app._serialize_index(idx,'bm25')
    def different(self,text,memo=None):return ['different']
    monkeypatch.setattr(type(idx),'_tokenize',different)
    assert app._deserialize_index(data,'bm25',lemma) is None
    with pytest.raises(ValueError):app._serialize_index(idx,'bm25')


def test_unknown_analyzer_can_search_but_is_not_persisted():
    pytest.importorskip("bm25s");pytest.importorskip("rank_bm25")
    class External:
        def analyze(self,text):return [[types.SimpleNamespace(lemma='kitap',formatted='')]]
    lemma=app.TurkishLemmatizer();lemma._analyzer=External();lemma._available=True
    idx=app.BM25PageIndex(lemma);idx.build(TEXT);assert idx.is_ready
    assert idx.get_top_chunks('kitap')
    with pytest.raises(ValueError):app._serialize_index(idx,'bm25')


def test_changed_identity_during_build_is_not_installed_or_saved(monkeypatch, real):
    import pdfchat_bm25_compat as compat
    import pdfchat_table_evidence as table
    _,lemma=real
    monkeypatch.setattr(app,'_lemmatizer',lemma)
    values=iter(['a'*64,'b'*64]);monkeypatch.setattr(compat,'pipeline_signature',lambda *a:next(values))
    monkeypatch.setattr(table,'index_text',lambda path,text:text)
    monkeypatch.setattr(app,'load_index_from_disk',lambda *a:None)
    saved=[];monkeypatch.setattr(app,'save_index_to_disk',lambda *a,**k:saved.append(a))
    record={'text':TEXT};window=types.SimpleNamespace(pdfs={'a.pdf':record})
    app.App._build_bm25_index(window,'a.pdf',TEXT)
    assert not record.get('bm25_index') and not saved


def test_dictionary_file_identity_change_rejects_existing_cache(monkeypatch, real):
    pytest.importorskip("bm25s");pytest.importorskip("rank_bm25")
    import pdfchat_semantic_compat as compat
    idx,lemma=real;data=app._serialize_index(idx,'bm25');original=compat._stable_file_hash
    def different(path):
        if path.name=='master-dictionary.dict':return b'X'*32
        return original(path)
    monkeypatch.setattr(compat,'_stable_file_hash',different)
    assert app._deserialize_index(data,'bm25',lemma) is None
    with pytest.raises(ValueError):app._serialize_index(idx,'bm25')


def test_loaded_dictionary_change_rejects_cache_even_if_files_unchanged(real):
    pytest.importorskip("bm25s");pytest.importorskip("rank_bm25")
    import zeyrek_combined as z
    idx,lemma=real;data=app._serialize_index(idx,'bm25')
    item=next(x for x in lemma._analyzer.lexicon.item_set if z.RootAttribute.Dummy not in x.attributes)
    item.attributes.add(z.RootAttribute.Dummy)
    try:
        assert app._deserialize_index(data,'bm25',lemma) is None
        with pytest.raises(ValueError):app._serialize_index(idx,'bm25')
    finally:item.attributes.remove(z.RootAttribute.Dummy)


def test_reference_change_alone_changes_pipeline_signature(real):
    # f83a936 önbelleği refs'i anahtarda tutmuyordu: yalnız referans
    # değişirse baytlar eski kalıyor, imza sessizce aynı çıkıyordu.
    pytest.importorskip("bm25s");pytest.importorskip("rank_bm25")
    import pdfchat_bm25_compat as compat
    idx,lemma=real
    before=compat.pipeline_signature(idx,lemma)
    assert before and len(before)==64
    item=next(x for x in lemma._analyzer.lexicon.item_set
              if getattr(x,'reference_item',None) is not None)
    original=item.reference_item
    item.reference_item=types.SimpleNamespace(id_='__degisen_referans__')
    try:
        changed=compat.pipeline_signature(idx,lemma)
    finally:item.reference_item=original
    assert changed and changed!=before
    assert compat.pipeline_signature(idx,lemma)==before


def test_unverifiable_identity_allows_normal_in_memory_but_not_disk(monkeypatch, real):
    pytest.importorskip("bm25s");pytest.importorskip("rank_bm25")
    import pdfchat_bm25_compat as compat
    _,lemma=real
    monkeypatch.setattr(compat,'pipeline_signature',lambda *a:None)
    idx=app.BM25PageIndex(lemma);idx.build(TEXT)
    assert idx.is_ready and not idx._bm25_identity_changed
    assert idx.get_top_pages('kitap',10)
    with pytest.raises(ValueError):app._serialize_index(idx,'bm25')


def test_changed_active_analyzer_during_build_rejected_even_if_identity_unknown(monkeypatch):
    import pdfchat_bm25_compat as compat
    import pdfchat_table_evidence as table
    class Analyzer:
        def analyze(self,text):return [[types.SimpleNamespace(lemma='kitap',formatted='')]]
    lemma=app.TurkishLemmatizer();lemma._analyzer=Analyzer();lemma._available=True
    monkeypatch.setattr(app,'_lemmatizer',lemma);monkeypatch.setattr(compat,'pipeline_signature',lambda *a:None)
    original=app.BM25PageIndex._tokenize;first=[True]
    def switched(self,text,*args,**kwargs):
        if first[0]:first[0]=False;lemma._analyzer=Analyzer()
        return original(self,text,*args,**kwargs)
    monkeypatch.setattr(app.BM25PageIndex,'_tokenize',switched)
    monkeypatch.setattr(table,'index_text',lambda path,text:text);monkeypatch.setattr(app,'load_index_from_disk',lambda *a:None)
    saved=[];monkeypatch.setattr(app,'save_index_to_disk',lambda *a,**k:saved.append(a))
    record={'text':TEXT};window=types.SimpleNamespace(pdfs={'a.pdf':record})
    app.App._build_bm25_index(window,'a.pdf',TEXT)
    assert not record.get('bm25_index') and not saved


def test_native_suffix_fallback_roundtrip_remains_usable(monkeypatch):
    pytest.importorskip("bm25s");pytest.importorskip("rank_bm25")
    monkeypatch.setattr(app,'ZEYREK_AVAILABLE',False)
    lemma=app.TurkishLemmatizer();assert not lemma._ensure_loaded()
    idx=app.BM25PageIndex(lemma);idx.build(TEXT);assert idx.is_ready
    data=app._serialize_index(idx,'bm25')
    assert data['_stemmer']=='fallback' and data['_ver']==5
    restored=app._deserialize_index(data,'bm25',lemma)
    assert restored and restored.is_ready and restored._corpus_tokens==idx._corpus_tokens


def test_main_entrypoint_uses_same_module_without_second_app_import(real):
    pytest.importorskip("bm25s");pytest.importorskip("rank_bm25")
    import os,subprocess,sys,textwrap
    code=textwrap.dedent('''
        import ast,sys,types
        path=sys.argv[1]
        source=open(path,encoding='utf8').read();tree=ast.parse(source,path)
        assert isinstance(tree.body[-1],ast.If)
        tree.body.pop()
        mod=types.ModuleType('__main__');mod.__file__=path;sys.modules['__main__']=mod
        exec(compile(tree,path,'exec'),mod.__dict__)
        assert sys.modules['pdf_chat_app_v44'] is mod
        lemma=mod.TurkishLemmatizer();assert lemma._ensure_loaded()
        idx=mod.BM25PageIndex(lemma);idx.build('--- Sayfa 1 ---\\nKitaplar ve balıklar hakkında ayrıntılar.')
        assert idx.is_ready and idx._bm25_cache_signature
        data=mod._serialize_index(idx,'bm25');restored=mod._deserialize_index(data,'bm25',lemma)
        assert restored and restored.is_ready and sys.modules['pdf_chat_app_v44'] is mod
        print('MAIN_ENTRYPOINT_OK',data['_bm25_pipeline_signature'])
    ''')
    env=os.environ.copy()
    # Çocuk süreç src'yi görmez (yol yalnız pytest sunucusunda); ver.
    env['PYTHONPATH']=os.pathsep.join(
        [os.path.dirname(os.path.abspath(app.__file__)),env.get('PYTHONPATH','')]).rstrip(os.pathsep)
    result=subprocess.run([sys.executable,'-c',code,app.__file__],capture_output=True,text=True,env=env,timeout=90)
    assert result.returncode==0,result.stdout+'\n'+result.stderr
    idx,lemma=real
    signature=app._serialize_index(idx,'bm25')['_bm25_pipeline_signature']
    assert 'MAIN_ENTRYPOINT_OK '+signature in result.stdout
