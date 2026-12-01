import os
import stat
from pathlib import Path
import pytest
import nltk
import pdfchat_models as m

POSIX = pytest.mark.skipif(os.name != 'posix', reason='POSIX ownership/permissions required')


@pytest.fixture
def managed(monkeypatch, tmp_path):
    system=tmp_path/'system'; system.mkdir()
    root=system/'nltk_data'; root.mkdir()
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR',str(system)); monkeypatch.setenv('NLTK_DATA',str(root))
    return root


@POSIX
def test_real_nltk_existing_group_writable_resources_are_fixed_and_reused(managed, monkeypatch):
    root=managed
    corpus=root/'corpora'/'stopwords'; corpus.mkdir(parents=True)
    resource=corpus/'turkish'; resource.write_text('ve\nbir\n', encoding='utf-8')
    for p in (root, root/'corpora',corpus,resource): p.chmod(0o777 if p.is_dir() else 0o666)
    original=resource.read_bytes()
    monkeypatch.setattr(nltk,'download',lambda *a,**k: pytest.fail('mevcut veriler yeniden indirilmemeli'))
    monkeypatch.setattr(nltk.data, 'path', list(nltk.data.path))
    assert m.ensure_stopwords(False) == 'yüklü'
    assert resource.read_bytes()==original
    for p in (root, root/'corpora',corpus,resource):
        assert not stat.S_IMODE(p.stat().st_mode) & 0o022


@POSIX
def test_other_corpora_and_external_symlinks_are_untouched(managed):
    root=managed
    other=root/'corpora'/'unrelated'; other.mkdir(parents=True); secret=other/'other.txt'; secret.write_text('korunmalı'); secret.chmod(0o666)
    outside=root.parent/'external'; outside.mkdir(); target=outside/'data'; target.write_text('dışarı'); target.chmod(0o666)
    stop=root/'corpora'/'stopwords'; stop.mkdir(); (stop/'link').symlink_to(target)
    m.prepare_nltk_data_dir('stopwords')
    assert stat.S_IMODE(secret.stat().st_mode)==0o666 and stat.S_IMODE(target.stat().st_mode)==0o666
    assert (stop/'link').is_symlink()


@POSIX
def test_managed_parent_symlink_cannot_change_external_files(managed):
    outside=managed.parent/'external'; outside.mkdir(); (outside/'stopwords').mkdir(); target=outside/'stopwords'/'turkish'; target.write_text('external');target.chmod(0o666)
    (managed/'corpora').symlink_to(outside, target_is_directory=True)
    with pytest.raises(RuntimeError, match='sembolik bağlantı'):
        m.prepare_nltk_data_dir('stopwords')
    assert stat.S_IMODE(target.stat().st_mode)==0o666


@POSIX
def test_custom_nltk_data_directory_is_not_modified(monkeypatch, tmp_path):
    system=tmp_path/'system'; system.mkdir(); custom=tmp_path/'custom'; custom.mkdir(); custom.chmod(0o777)
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR',str(system)); monkeypatch.setenv('NLTK_DATA',str(custom))
    assert m.prepare_nltk_data_dir('stopwords') == custom
    assert stat.S_IMODE(custom.stat().st_mode)==0o777


@POSIX
def test_foreign_owner_is_reported_without_chown(managed, monkeypatch):
    root=managed; path=root/'corpora'; path.mkdir()
    real=Path.lstat
    def fake_lstat(p):
        st=real(p)
        if p == path:
            values=list(st); values[4]=os.geteuid()+12345; return os.stat_result(values)
        return st
    monkeypatch.setattr(Path,'lstat',fake_lstat)
    monkeypatch.setattr(os,'chown',lambda *a,**k: pytest.fail('otomatik chown yapılmamalı'))
    with pytest.raises(PermissionError, match='sahibi farklı'):
        m.prepare_nltk_data_dir('stopwords')


@POSIX
def test_access_failure_reports_specific_problem_instead_of_silent_download(managed, monkeypatch):
    managed.chmod(0o777)
    monkeypatch.setattr(os,'chmod',lambda *a,**k: (_ for _ in ()).throw(PermissionError('denied')))
    monkeypatch.setattr(nltk,'download',lambda *a,**k: pytest.fail('indirime geçilmemeli'))
    with pytest.raises(PermissionError, match='denied'):
        m.ensure_stopwords()


@POSIX
def test_real_nltk_punkt_reused_without_network_after_permission_repair(managed, monkeypatch):
    root=managed; turkish=root/'tokenizers'/'punkt_tab'/'turkish'; turkish.mkdir(parents=True)
    for name in ('collocations.tab','sent_starters.txt','abbrev_types.txt','ortho_context.tab'):
        f=turkish/name; f.write_text('', encoding='utf-8'); f.chmod(0o666)
    for p in (root,root/'tokenizers',root/'tokenizers'/'punkt_tab',turkish): p.chmod(0o777)
    monkeypatch.setattr(nltk,'download',lambda *a,**k: pytest.fail('yeniden indirme olmamalı'))
    monkeypatch.setattr(nltk.data,'path',list(nltk.data.path))
    assert m.ensure_nltk(False) == 'yüklü'
    assert all(not (p.stat().st_mode & 0o022) for p in (root,turkish,*turkish.iterdir()))


@POSIX
def test_symlinked_system_parent_is_not_modified(monkeypatch, tmp_path):
    target=tmp_path/'external'; target.mkdir(); root=target/'nltk_data'; root.mkdir(); root.chmod(0o777)
    link=tmp_path/'system-link'; link.symlink_to(target, target_is_directory=True)
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR',str(link)); monkeypatch.setenv('NLTK_DATA',str(link/'nltk_data'))
    assert m.prepare_nltk_data_dir('stopwords') == link/'nltk_data'
    assert stat.S_IMODE(root.stat().st_mode)==0o777


@POSIX
def test_missing_nltk_dir_under_symlinked_parent_is_not_created(monkeypatch,tmp_path):
    target=tmp_path/'external'; target.mkdir()
    link=tmp_path/'system-link'; link.symlink_to(target,target_is_directory=True)
    monkeypatch.setenv('PDFCHAT_SYSTEM_DIR',str(link)); monkeypatch.setenv('NLTK_DATA',str(link/'nltk_data'))
    with pytest.raises(RuntimeError, match='sembolik bağlantılı'):
        m.prepare_nltk_data_dir('stopwords')
    assert not (target/'nltk_data').exists()
