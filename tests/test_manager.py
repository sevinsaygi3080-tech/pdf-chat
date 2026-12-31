"""Yönetim betiğinin Docker komut akışı; Docker çalıştırılmaz, komut taklit edilir.

aday-77: kalıcı data kökü proje-dışındadır (PDFCHAT_DATA_ROOT; mock-testlerde
tmp_path/'data-dis'). Mock-docker model-dosyalarını bu köke yazar; legacy
data/home testleri taşıma-zinciri-sonrası (data_dis) yollarını doğrular."""
import hashlib
import os
import re
import shutil
import subprocess
import tomllib
import pytest
from pathlib import Path

pytestmark = pytest.mark.slow

PROJECT = Path(__file__).resolve().parents[1]


def _manifest_yaz(project):
    """aday-51: sentetik mock-projeye güncel MANIFEST.sha256 ver.

    test_all guard'ı (--test/--all başı) MANIFEST vs disk denetler; mock
    projeler paketten çıkarılmış gibi tam ağaçla kurulmalıdır. Üretim,
    subprocess'ten HEMEN önce yapılır çünkü stub/fake test dosyaları
    _mock_project'ten SONRA eklenir (FAZLA-algısı olmasın).
    """
    satirlar = []
    for yol in sorted(project.rglob('*')):
        if not yol.is_file() or yol.is_symlink():
            continue
        if {'__pycache__', '.pytest_cache', '.ruff_cache'} & set(yol.relative_to(project).parts):
            continue
        if yol.suffix in ('.pyc', '.pyo'):
            continue
        rel = yol.relative_to(project).as_posix()
        satirlar.append(f"{hashlib.sha256(yol.read_bytes()).hexdigest()}  {rel}\n")
    (project / 'MANIFEST.sha256').write_text(''.join(satirlar), encoding='utf-8')


def _meta_kopyala(project):
    """derleme-meta.toml'u mock projeye kopyalar; tazelik kapısı meta okur."""
    if (PROJECT / 'dogrulama' / 'derleme-meta.toml').exists():
        shutil.copytree(PROJECT / 'dogrulama', project / 'dogrulama',
                        ignore=shutil.ignore_patterns('*.md'))


def _sahte_artefaktlar_yaz(project):
    """Derlenmiş AppImage/EXE paketlerini taklit eder; tazelik kapısı geçsin.

    Docker taklit edildiği için gerçek paket üretilmez; kapı paket ister.
    Paketlerin gömülü BUILD-COMMIT'i meta commit'iyle aynı olmalıdır.
    """
    meta = tomllib.loads(
        (project / 'dogrulama' / 'derleme-meta.toml').read_text(encoding='utf-8'))
    surum = re.search(
        r'^APP_VERSION\s*=\s*"([^"]+)"',
        (project / 'src' / 'pdfchat_version.py').read_text(encoding='utf-8'),
        re.M).group(1)
    dist = project / 'dist'
    dist.mkdir(exist_ok=True)
    appimage = dist / f'pdf-chat-{surum}-x86_64.AppImage'
    appimage.write_text(
        '#!/bin/sh\n'
        'mkdir -p squashfs-root/usr/src\n'
        f"printf '%s\\n' {meta['appimage']['commit']} >"
        ' squashfs-root/usr/src/BUILD-COMMIT\n',
        encoding='utf-8')
    appimage.chmod(0o755)
    ic = dist / 'pdfchat_exe' / '_internal'
    ic.mkdir(parents=True)
    (ic / 'BUILD-COMMIT').write_text(
        meta['exe']['commit'] + '\n', encoding='utf-8')


def _sahte_df_yaz(fakebin):
    """aday-126: sahte df — bol alan bildirir (27 GB); appimage() 5GB-guard'ı
    gerçek `df -Pk $ROOT/dist` okur, küçük-tmpfs hostlarda RED verir (3F).
    Guard yapısı aynen sınanır; yalnız ölçüm yapaydır. Üretim betiği aynı."""
    df_sahte = fakebin / 'df'
    df_sahte.write_text('#!/bin/sh\n'
                      'echo "Filesystem 1K-blocks Used Available Use% Mounted on"\n'
                      'echo "/dev/fake 100000000 73000000 27000000 73% /fake"\n')
    df_sahte.chmod(0o755)


def test_help():
    result = subprocess.run(['bash', str(PROJECT / 'pdf-chat.sh'), '--help'], capture_output=True, text=True)
    assert result.returncode == 0
    assert '--all-run' in result.stdout


def test_all_invokes_expected_steps(tmp_path):
    fakebin = tmp_path / 'bin'
    fakebin.mkdir()
    _sahte_df_yaz(fakebin)  # aday-126
    log = tmp_path / 'docker.log'
    docker = fakebin / 'docker'
    docker.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$DOCKER_MOCK_LOG"\ncase "$*" in *pdfchat-install-model.py*) mkdir -p "$PDFCHAT_DATA_ROOT/system/models/fastembed-pinned"; for f in config.json special_tokens_map.json tokenizer_config.json tokenizer.json model_optimized.onnx; do touch "$PDFCHAT_DATA_ROOT/system/models/fastembed-pinned/$f"; done;; esac\nexit 0\n')
    docker.chmod(0o755)
    env = os.environ.copy()
    env.update(PATH=f'{fakebin}:{env["PATH"]}', DOCKER_MOCK_LOG=str(log),
               PDFCHAT_DATA_ROOT=str(tmp_path / 'data-dis'))
    project = tmp_path / 'project'
    project.mkdir()
    data_dis = tmp_path / 'data-dis'
    for name in ['pdf-chat.sh', 'Dockerfile', 'requirements.txt', 'requirements-optional.txt']:
        shutil.copy2(PROJECT / name, project / name)
    _meta_kopyala(project)
    shutil.copytree(PROJECT / 'src', project / 'src', ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copytree(PROJECT / 'scripts', project / 'scripts')
    shutil.copytree(PROJECT / 'tests', project / 'tests', ignore=shutil.ignore_patterns('__pycache__'))
    _sahte_artefaktlar_yaz(project)
    _manifest_yaz(project)
    result = subprocess.run(['bash', str(project / 'pdf-chat.sh'), '--all'], env=env, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    commands = log.read_text().splitlines()
    assert any(line.startswith('build ') for line in commands)
    assert any('--entrypoint python' in line and 'import nltk, spacy, fastembed' in line for line in commands)
    assert any('pytest' in line and 'xvfb-run' not in line for line in commands)
    gui_commands = [line for line in commands if 'xvfb-run' in line]
    assert len(gui_commands) >= 2
    assert all('run --rm --init ' in line and 'PDFCHAT_AUTO_DOWNLOAD=0' in line for line in gui_commands)
    passed_files = [word for line in gui_commands for word in line.split() if word.startswith('/app/tests/test_') and word.endswith('.py')]
    expected = ['/app/tests/' + p.name for p in sorted((project / 'tests').glob('test_*.py'))]
    assert sorted(passed_files) == sorted(expected)  # no omitted or duplicated test files
    assert all(sum(word.startswith('/app/tests/test_') for word in line.split()) <= 29 for line in gui_commands)
    assert any('appdir_builder.sh' in line and f'{data_dis}:/data' in line for line in commands)


def test_gui_mounts_selected_documents_read_only(tmp_path):
    """Docker taklit edilir; gerçek X ekran bağlantısı veya container başlatılmaz."""
    import pytest
    if not Path('/tmp/.X11-unix').is_dir():
        pytest.skip('X11 socket dizini yok')
    project = tmp_path / 'project'
    project.mkdir()
    for name in ['pdf-chat.sh', 'Dockerfile', 'requirements.txt', 'requirements-optional.txt']:
        shutil.copy2(PROJECT / name, project / name)
    shutil.copytree(PROJECT / 'src', project / 'src', ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copytree(PROJECT / 'scripts', project / 'scripts')
    fakebin = tmp_path / 'bin'
    fakebin.mkdir()
    log = tmp_path / 'docker.log'
    docker = fakebin / 'docker'
    docker.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$DOCKER_MOCK_LOG"\n'
                      'case "$*" in *"image inspect"*"--format"*) '
                      'cat Dockerfile requirements.txt requirements-optional.txt '
                      '2>/dev/null | sha256sum | cut -c1-12; exit 0;; esac\n'
                      'exit 0\n')
    docker.chmod(0o755)
    xauth = fakebin / 'xauth'
    xauth.write_text('#!/bin/sh\nif [ "$1" = nlist ]; then echo 0100mockcookie; else cat >/dev/null; fi\n')
    xauth.chmod(0o755)
    docs = tmp_path / 'belgeler'
    docs.mkdir()
    env = os.environ.copy()
    env.update(PATH=f'{fakebin}:{env["PATH"]}', DOCKER_MOCK_LOG=str(log),
               DISPLAY=':42', PDFCHAT_DOCUMENTS_DIR=str(docs), PDFCHAT_GROQ_TPM_LIMIT='250000',
               PDFCHAT_DATA_ROOT=str(tmp_path / 'data-dis'))
    env.pop('PDFCHAT_DOCUMENTS_MODE', None)
    _manifest_yaz(project)
    result = subprocess.run(['bash', str(project / 'pdf-chat.sh'), '--run'],
                            env=env, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    command = log.read_text()
    assert f'{docs}:/documents:ro' in command
    assert '--workdir /documents' in command
    assert 'PDFCHAT_GROQ_TPM_LIMIT=250000' in command
    assert f'{project}/documents:/exports' in command


def test_models_invokes_docker_with_persistent_data(tmp_path):
    data_dis = tmp_path / 'data-dis'
    project = tmp_path / 'project'
    project.mkdir()
    for name in ['pdf-chat.sh', 'Dockerfile', 'requirements.txt', 'requirements-optional.txt']:
        shutil.copy2(PROJECT / name, project / name)
    shutil.copytree(PROJECT / 'src', project / 'src', ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copytree(PROJECT / 'scripts', project / 'scripts')
    fakebin = tmp_path / 'bin'
    fakebin.mkdir()
    log = tmp_path / 'docker.log'
    docker = fakebin / 'docker'
    docker.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$DOCKER_MOCK_LOG"\n'
                      'case "$*" in *"image inspect"*"--format"*) '
                      'cat Dockerfile requirements.txt requirements-optional.txt '
                      '2>/dev/null | sha256sum | cut -c1-12; exit 0;; esac\n'
                      'exit 0\n')
    docker.chmod(0o755)
    env = os.environ.copy()
    env.update(PATH=f'{fakebin}:{env["PATH"]}', DOCKER_MOCK_LOG=str(log),
               PDFCHAT_DATA_ROOT=str(tmp_path / 'data-dis'))
    _manifest_yaz(project)
    result = subprocess.run(['bash', str(project / 'pdf-chat.sh'), '--models'],
                            env=env, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    command = log.read_text()
    assert 'python /app/src/pdfchat_models.py' in command
    assert f'{data_dis}:/data' in command


def test_models_sahte_projede_head_hatasi_yazmaz(tmp_path):
    """Sahte projede (git deposu yok) --models çıktısında yanlış HEAD HATA satırı yok."""
    project, env = _mock_project(tmp_path)
    _manifest_yaz(project)
    result = subprocess.run(['bash', str(project / 'pdf-chat.sh'), '--models'], env=env,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    assert 'HATA' not in result.stdout + result.stderr


def test_exe_site_yoksa_net_hata_verir(tmp_path):
    """--exe, build/py-site yoksa docker derlemesine geçmeden yönlendirir."""
    project, env = _mock_project(tmp_path)
    shutil.rmtree(project / 'build')
    shutil.copy2(PROJECT / 'Dockerfile.exe', project / 'Dockerfile.exe')
    _manifest_yaz(project)
    result = subprocess.run(['bash', str(project / 'pdf-chat.sh'), '--exe'], env=env,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode != 0
    assert 'build/py-site eksik' in result.stderr
    assert 'scripts/exe_site_hazirla.sh' in result.stderr
    log = tmp_path / 'docker.log'
    assert not log.exists() or 'build ' not in log.read_text()


def test_exe_sahte_projede_head_hatasi_yazmaz(tmp_path):
    """Sahte projede --exe meta güncellemesi yanlış HEAD HATA satırı yazmaz."""
    project, env = _mock_project(tmp_path)
    shutil.copy2(PROJECT / 'Dockerfile.exe', project / 'Dockerfile.exe')
    _sahte_artefaktlar_yaz(project)
    (project / 'dist/pdfchat_exe/pdf-chat.exe').write_text('x', encoding='utf-8')
    _manifest_yaz(project)
    result = subprocess.run(['bash', str(project / 'pdf-chat.sh'), '--exe'], env=env,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    assert 'HATA' not in result.stdout + result.stderr


def test_old_image_missing_packages_is_rebuilt(tmp_path):
    project = tmp_path / 'project'
    project.mkdir()
    for name in ['pdf-chat.sh', 'Dockerfile', 'requirements.txt', 'requirements-optional.txt']:
        shutil.copy2(PROJECT / name, project / name)
    shutil.copytree(PROJECT / 'src', project / 'src', ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copytree(PROJECT / 'scripts', project / 'scripts')
    fakebin = tmp_path / 'bin'
    fakebin.mkdir()
    log = tmp_path / 'docker.log'
    state = tmp_path / 'built'
    docker = fakebin / 'docker'
    docker.write_text('''#!/bin/sh
printf "%s\\n" "$*" >> "$DOCKER_MOCK_LOG"
case "$*" in *"image inspect"*"--format"*) cat Dockerfile requirements.txt requirements-optional.txt 2>/dev/null | sha256sum | cut -c1-12; exit 0;; esac
case "$*" in *pdfchat-install-model.py*) mkdir -p "$PDFCHAT_DATA_ROOT/system/models/fastembed-pinned"; for f in config.json special_tokens_map.json tokenizer_config.json tokenizer.json model_optimized.onnx; do touch "$PDFCHAT_DATA_ROOT/system/models/fastembed-pinned/$f"; done; exit 0;; esac
if [ "$1" = build ]; then touch "$DOCKER_MOCK_STATE"; fi
if [ "$1" = run ] && [ "$3" = --entrypoint ] && [ ! -f "$DOCKER_MOCK_STATE" ]; then exit 1; fi
exit 0
''')
    docker.chmod(0o755)
    env = os.environ.copy()
    env.update(PATH=f'{fakebin}:{env["PATH"]}', DOCKER_MOCK_LOG=str(log), DOCKER_MOCK_STATE=str(state), PDFCHAT_DATA_ROOT=str(tmp_path / 'data-dis'))
    _manifest_yaz(project)
    result = subprocess.run(['bash', str(project / 'pdf-chat.sh'), '--models'],
                            env=env, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    commands = log.read_text().splitlines()
    assert any(line.startswith('build ') for line in commands)
    assert sum('--entrypoint python' in line and 'import nltk, spacy' in line for line in commands) == 2


def _mock_project(tmp_path):
    project = tmp_path / 'project'
    project.mkdir()
    for name in ['pdf-chat.sh', 'Dockerfile', 'requirements.txt', 'requirements-optional.txt']:
        shutil.copy2(PROJECT / name, project / name)
    _meta_kopyala(project)
    shutil.copytree(PROJECT / 'src', project / 'src', ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copytree(PROJECT / 'scripts', project / 'scripts')
    (project / 'build' / 'py-site').mkdir(parents=True)
    fakebin = tmp_path / 'bin'
    fakebin.mkdir()
    _sahte_df_yaz(fakebin)  # aday-126
    docker = fakebin / 'docker'
    docker.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$DOCKER_MOCK_LOG"\n'
                      'case "$*" in *"image inspect"*"--format"*) '
                      'cat Dockerfile requirements.txt requirements-optional.txt '
                      '2>/dev/null | sha256sum | cut -c1-12; exit 0;; esac\n'
                      'exit 0\n')
    docker.chmod(0o755)
    env = os.environ.copy()
    env.update(PATH=f'{fakebin}:{env["PATH"]}', DOCKER_MOCK_LOG=str(tmp_path / 'docker.log'),
               PDFCHAT_DATA_ROOT=str(tmp_path / 'data-dis'))
    return project, env


def test_fresh_run_does_not_create_data_home(tmp_path):
    project, env = _mock_project(tmp_path)
    data_dis = tmp_path / 'data-dis'
    _manifest_yaz(project)
    result = subprocess.run(['bash', str(project / 'pdf-chat.sh'), '--models'], env=env,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    # aday-77: veri klasörü proje-dışında oluşur; proje-içi data oluşmaz.
    assert (data_dis / 'user').is_dir()
    assert (data_dis / 'system').is_dir()
    assert not (data_dis / 'home').exists()
    assert not (project / 'data').exists()
    log = (tmp_path / 'docker.log').read_text()
    assert 'os.environ.get("HOME") == "/data/user"' in log
    assert 'HOME=/data/user' in (project / 'Dockerfile').read_text()
    assert '/data/home' not in (project / 'Dockerfile').read_text()


def test_legacy_home_merge_preserves_collision_and_symlinks(tmp_path):
    project, env = _mock_project(tmp_path)
    data_dis = tmp_path / 'data-dis'
    home_kaynak = project / 'data/home'
    user_kaynak = project / 'data/user'
    (home_kaynak / '.config/app').mkdir(parents=True)
    (user_kaynak / '.config/app').mkdir(parents=True)
    (home_kaynak / '.config/app/old-only.txt').write_text('moved')
    (home_kaynak / '.config/app/duplicate.txt').write_text('legacy secret')
    (user_kaynak / '.config/app/duplicate.txt').write_text('current secret')
    (home_kaynak / '.cache').mkdir()
    (home_kaynak / '.cache/cached.bin').write_bytes(b'cache')
    external = tmp_path / 'external'
    external.mkdir()
    (external / 'keep.txt').write_text('external')
    (home_kaynak / 'external-link').symlink_to(external, target_is_directory=True)
    _manifest_yaz(project)
    result = subprocess.run(['bash', str(project / 'pdf-chat.sh'), '--models'], env=env,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    # aday-77: önce taşıma (project/data → data_dis), sonra eski-home birleştirme.
    assert not (project / 'data').exists()
    home = data_dis / 'home'
    user = data_dis / 'user'
    assert not home.exists()
    assert (user / '.config/app/old-only.txt').read_text() == 'moved'
    assert (user / '.config/app/duplicate.txt').read_text() == 'current secret'
    assert (user / '.cache/cached.bin').read_bytes() == b'cache'
    assert (user / 'external-link').is_symlink()
    assert (external / 'keep.txt').read_text() == 'external'
    backups = list(user.glob('.home-tasima-yedegi.*'))
    assert len(backups) == 1
    assert (backups[0] / '.config/app/duplicate.txt').read_text() == 'legacy secret'
    # Idempotent: no new backup on next run.
    result2 = subprocess.run(['bash', str(project / 'pdf-chat.sh'), '--models'], env=env,
                             capture_output=True, text=True, timeout=30)
    assert result2.returncode == 0, result2.stderr
    assert list(user.glob('.home-tasima-yedegi.*')) == backups


def test_legacy_home_symlink_is_preserved_not_followed(tmp_path):
    project, env = _mock_project(tmp_path)
    (project / 'data').mkdir()
    external = tmp_path / 'external'
    external.mkdir()
    (external / 'private.txt').write_text('protected')
    (project / 'data/home').symlink_to(external, target_is_directory=True)
    _manifest_yaz(project)
    result = subprocess.run(['bash', str(project / 'pdf-chat.sh'), '--models'], env=env,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    data_dis = tmp_path / 'data-dis'
    assert not (project / 'data').exists()  # aday-77 taşıma
    assert not (data_dis / 'home').is_symlink()
    backups = list((data_dis / 'user').glob('.home-tasima-yedegi.*'))
    assert len(backups) == 1 and (backups[0] / 'home').is_symlink()
    assert (external / 'private.txt').read_text() == 'protected'


def test_legacy_home_regular_file_is_preserved(tmp_path):
    project, env = _mock_project(tmp_path)
    (project / 'data').mkdir()
    (project / 'data/home').write_text('legacy file')
    _manifest_yaz(project)
    result = subprocess.run(['bash', str(project / 'pdf-chat.sh'), '--models'], env=env,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    data_dis = tmp_path / 'data-dis'
    assert not (project / 'data').exists()  # aday-77 taşıma
    backups = list((data_dis / 'user').glob('.home-tasima-yedegi.*'))
    assert len(backups) == 1 and (backups[0] / 'home').read_text() == 'legacy file'


def test_failed_move_does_not_delete_source(tmp_path):
    project, env = _mock_project(tmp_path)
    old = project / 'data/home/.config/settings'
    old.parent.mkdir(parents=True)
    old.write_text('important')
    mv = tmp_path / 'bin/mv'
    mv.write_text('#!/bin/sh\necho "simulated permission failure" >&2\nexit 1\n')
    mv.chmod(0o755)
    _manifest_yaz(project)
    result = subprocess.run(['bash', str(project / 'pdf-chat.sh'), '--models'], env=env,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode != 0
    assert old.read_text() == 'important'
    assert not (project / 'data/user/.config').exists()


def test_missing_tkinterweb_forces_rebuild_of_old_docker_image(tmp_path):
    project = tmp_path / 'project'
    project.mkdir()
    for name in ['pdf-chat.sh', 'Dockerfile', 'requirements.txt', 'requirements-optional.txt']:
        shutil.copy2(PROJECT / name, project / name)
    shutil.copytree(PROJECT / 'src', project / 'src', ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copytree(PROJECT / 'scripts', project / 'scripts')
    (project / 'tests').mkdir()
    (project / 'tests/test_stub.py').write_text('def test_stub(): pass\n')
    fakebin = tmp_path / 'bin'
    fakebin.mkdir()
    log = tmp_path / 'docker.log'
    marker = tmp_path / 'built'
    docker = fakebin / 'docker'
    docker.write_text('''#!/bin/sh
printf "%s\\n" "$*" >> "$DOCKER_MOCK_LOG"
case "$*" in *"image inspect"*"--format"*) cat Dockerfile requirements.txt requirements-optional.txt 2>/dev/null | sha256sum | cut -c1-12; exit 0;; esac
case "$*" in *pdfchat-install-model.py*) mkdir -p "$PDFCHAT_DATA_ROOT/system/models/fastembed-pinned"; for f in config.json special_tokens_map.json tokenizer_config.json tokenizer.json model_optimized.onnx; do touch "$PDFCHAT_DATA_ROOT/system/models/fastembed-pinned/$f"; done; exit 0;; esac
if [ "$1" = build ]; then touch "$DOCKER_MOCK_BUILT"; exit 0; fi
case "$*" in
  *"--entrypoint python"*"tkinterweb"*) [ -f "$DOCKER_MOCK_BUILT" ] || exit 1;;
esac
exit 0
''')
    docker.chmod(0o755)
    env = os.environ.copy()
    env.update(PATH=f'{fakebin}:{env["PATH"]}', DOCKER_MOCK_LOG=str(log), DOCKER_MOCK_BUILT=str(marker), PDFCHAT_DATA_ROOT=str(tmp_path / 'data-dis'))
    _manifest_yaz(project)
    result = subprocess.run(['bash', str(project / 'pdf-chat.sh'), '--test'],
                            env=env, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    assert marker.exists()
    commands = log.read_text().splitlines()
    assert sum(line.startswith('build ') for line in commands) == 1
    assert sum('--entrypoint python' in line and 'import nltk, spacy' in line for line in commands) == 2


@pytest.mark.parametrize('missing', [
    'pdfchat_ocr_quote_audit.py', 'pdfchat_ocr_quote_search.py', 'pdfchat_pdf_quote_search.py', 'pdfchat_quote_sources_compare.py', 'pdfchat_text_ocr_coverage.py', 'pdfchat_ocr_triage.py', 'pdfchat_page_image_cues.py',
    'pdfchat_chunking.py', 'pdfchat_semantic_compat.py', 'pdfchat_embedding_pool.py', 'pdfchat_bm25_compat.py',
])
def test_manager_reports_missing_quote_dependency_before_docker(tmp_path, missing):
    project = tmp_path / 'project'
    project.mkdir()
    for name in ['pdf-chat.sh', 'Dockerfile', 'requirements.txt', 'requirements-optional.txt']:
        shutil.copy2(PROJECT / name, project / name)
    shutil.copytree(PROJECT / 'src', project / 'src', ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copytree(PROJECT / 'scripts', project / 'scripts')
    (project / 'src' / missing).unlink()
    _manifest_yaz(project)
    result = subprocess.run(['bash', str(project / 'pdf-chat.sh'), '--build'], capture_output=True, text=True, timeout=10)
    assert result.returncode != 0
    assert 'Eksik proje dosyası: src/' + missing in result.stderr
    assert 'Docker kurulu değil' not in result.stderr


def test_optional_ocr_request_rebuilds_when_existing_image_lacks_ocr(tmp_path):
    project, env = _mock_project(tmp_path)
    docker = tmp_path / 'bin/docker'
    docker.write_text('''#!/bin/sh
printf "%s\\n" "$*" >> "$DOCKER_MOCK_LOG"
case "$*" in *"image inspect"*"--format"*) cat Dockerfile requirements.txt requirements-optional.txt 2>/dev/null | sha256sum | cut -c1-12; exit 0;; esac
case "$*" in
  *pdfchat-install-model.py*) mkdir -p "$PDFCHAT_DATA_ROOT/system/models/fastembed-pinned"; for f in config.json special_tokens_map.json tokenizer_config.json tokenizer.json model_optimized.onnx; do touch "$PDFCHAT_DATA_ROOT/system/models/fastembed-pinned/$f"; done; exit 0;;
  *"import pytesseract"*) [ -f "$DOCKER_MOCK_STATE" ] || exit 1;;
esac
if [ "$1" = build ]; then touch "$DOCKER_MOCK_STATE"; fi
exit 0
''')
    env.update(INSTALL_OPTIONAL='1', DOCKER_MOCK_STATE=str(tmp_path/'rebuilt'))
    _manifest_yaz(project)
    result=subprocess.run(['bash',str(project/'pdf-chat.sh'),'--models'],env=env,
                          capture_output=True,text=True,timeout=30)
    assert result.returncode==0, result.stderr
    commands=(tmp_path/'docker.log').read_text().splitlines()
    assert sum('import pytesseract' in line for line in commands)==2
    assert any(line.startswith('build ') and 'INSTALL_OPTIONAL=1' in line for line in commands)
    assert any('cohere, mistune, zeyrek' in line for line in commands)


def test_automatic_repair_retains_ocr_from_existing_image(tmp_path):
    project, env = _mock_project(tmp_path)
    docker=tmp_path/'bin/docker'
    docker.write_text('''#!/bin/sh
printf "%s\\n" "$*" >> "$DOCKER_MOCK_LOG"
case "$*" in *"image inspect"*"--format"*) cat Dockerfile requirements.txt requirements-optional.txt 2>/dev/null | sha256sum | cut -c1-12; exit 0;; esac
case "$*" in
  *pdfchat-install-model.py*) mkdir -p "$PDFCHAT_DATA_ROOT/system/models/fastembed-pinned"; for f in config.json special_tokens_map.json tokenizer_config.json tokenizer.json model_optimized.onnx; do touch "$PDFCHAT_DATA_ROOT/system/models/fastembed-pinned/$f"; done; exit 0;;
  *"import nltk, spacy"*) [ -f "$DOCKER_MOCK_STATE" ] || exit 1;;
esac
if [ "$1" = build ]; then touch "$DOCKER_MOCK_STATE"; fi
exit 0
''')
    env.pop('INSTALL_OPTIONAL',None)
    env['DOCKER_MOCK_STATE']=str(tmp_path/'rebuilt')
    _manifest_yaz(project)
    result=subprocess.run(['bash',str(project/'pdf-chat.sh'),'--models'],env=env,
                          capture_output=True,text=True,timeout=30)
    assert result.returncode==0, result.stderr
    commands=(tmp_path/'docker.log').read_text().splitlines()
    assert any(line.startswith('build ') and 'INSTALL_OPTIONAL=1' in line for line in commands)
    assert 'OCR kurulumu' in result.stdout


def test_xvfb_docker_run_uses_init_and_reports_each_test(tmp_path):
    """Docker taklidi: Xvfb PID 1 olursa başarısız say; gerçek Docker testi değil."""
    project, env = _mock_project(tmp_path)
    (project / 'tests').mkdir()
    (project / 'tests/test_stub.py').write_text('def test_stub(): pass\n')
    docker=tmp_path/'bin/docker'
    docker.write_text('''#!/bin/sh
printf "%s\\n" "$*" >> "$DOCKER_MOCK_LOG"
case "$*" in *"image inspect"*"--format"*) cat Dockerfile requirements.txt requirements-optional.txt 2>/dev/null | sha256sum | cut -c1-12; exit 0;; esac
case "$*" in *xvfb-run*) case "$*" in *" --init "*) :;; *) exit 71;; esac;; esac
exit 0
''')
    _manifest_yaz(project)
    result=subprocess.run(['bash',str(project/'pdf-chat.sh'),'--test'],env=env,
                          capture_output=True,text=True,timeout=30)
    assert result.returncode==0, result.stderr
    lines=(tmp_path/'docker.log').read_text().splitlines()
    xvfb=[line for line in lines if 'xvfb-run -a python -m pytest' in line]
    assert len(xvfb)==1 and ' --init ' in xvfb[0]
    assert ' -q -p no:cacheprovider ' in xvfb[0]
    assert '/app/tests/test_stub.py' in xvfb[0]


def test_appimage_docker_run_has_init(tmp_path):
    project, env = _mock_project(tmp_path)
    _sahte_artefaktlar_yaz(project)
    _manifest_yaz(project)
    result=subprocess.run(['bash',str(project/'pdf-chat.sh'),'--appimage'],env=env,
                          capture_output=True,text=True,timeout=30)
    assert result.returncode==0, result.stderr
    calls=(tmp_path/'docker.log').read_text().splitlines()
    image_build=[line for line in calls if line.startswith('run ') and 'bash /app/scripts/appdir_builder.sh' in line]
    assert len(image_build)==1 and ' --init ' in image_build[0]


def test_docker_test_mounts_all_live_project_files_not_stale_image(tmp_path):
    """Hem GUI hem birim testi, aynı proje dosyalarını container'a bağlamalı."""
    project, env = _mock_project(tmp_path)
    (project / 'tests').mkdir()
    (project / 'tests/test_stub.py').write_text('def test_stub(): pass\n')
    _manifest_yaz(project)
    result=subprocess.run(['bash',str(project/'pdf-chat.sh'),'--test'],env=env,
                          capture_output=True,text=True,timeout=30)
    assert result.returncode==0, result.stderr
    calls=(tmp_path/'docker.log').read_text().splitlines()
    runs=[x for x in calls if x.startswith('run ') and 'python -m pytest' in x]
    assert len(runs)==2
    for cmd in runs:
        # aday-110: TEK kök-mount — proje KÖKÜ aynen /app'e (ro) bağlanır;
        # /app birebir canlı-proje → imaj-gölgesi imkansız. (Eski kalemsel
        # liste src:/app/src... kök-mount'la birlikte evrimleşti; amaç aynı:
        # canlı dosyalar, bayat-imaj-dosyası değil.)
        assert f'{project}:/app:ro' in cmd
        # bir-zamanlar-kalemsel-listelenen canlı-öğeler kökün içinde var
        # → kök-mount onları da canlı bağlar:
        for local in ('src','tests','scripts','pdf-chat.sh','Dockerfile',
                      'requirements.txt','requirements-optional.txt'):
            assert (project / local).exists(), local
    assert ' --init ' in next(x for x in runs if 'xvfb-run' in x)


def test_appimage_uses_live_scripts_directory(tmp_path):
    project, env = _mock_project(tmp_path)
    _sahte_artefaktlar_yaz(project)
    _manifest_yaz(project)
    result=subprocess.run(['bash',str(project/'pdf-chat.sh'),'--appimage'],env=env,
                          capture_output=True,text=True,timeout=30)
    assert result.returncode==0, result.stderr
    lines=(tmp_path/'docker.log').read_text().splitlines()
    cmd=next(x for x in lines if 'bash /app/scripts/appdir_builder.sh' in x)
    assert f'{project}/scripts:/app/scripts:ro' in cmd
    assert ' --init ' in cmd


def test_aday126_mock_project_sahte_df_bol_alan_bildirir(tmp_path):
    """aday-126 pin: _mock_project fakebin'inde sahte df var ve 5GB üstü alan
    bildirir (appimage guard eşiği 5242880 KB); awk $4 alanı gerçekçi biçimde
    okunur (ikinci satır, dördüncü sütun)."""
    _proj, env = _mock_project(tmp_path)
    fakebin = tmp_path / 'bin'
    df_yolu = fakebin / 'df'
    assert df_yolu.is_file() and os.access(df_yolu, os.X_OK)
    cikti = subprocess.run([str(df_yolu), '-Pk', str(tmp_path)],
                           capture_output=True, text=True, timeout=10)
    assert cikti.returncode == 0
    satirlar = cikti.stdout.splitlines()
    assert len(satirlar) == 2
    bos_kb = int(satirlar[1].split()[3])
    assert bos_kb >= 5242880  # 5 GB eşiği (pdf-chat.sh appimage guard)
    # guard'ın awk sorgusu da aynı değeri okur:
    awk_cikti = subprocess.run(
        ['awk', 'NR==2{print $4}'], input=cikti.stdout,
        capture_output=True, text=True, timeout=10)
    assert int(awk_cikti.stdout.strip()) == bos_kb


def test_aday126_kaynak_pinleri():
    """aday-126 pin: üretim betiğinde sahte df yok; gerçek df kontrolü yerinde.
    (Sahte df'nin konumu ve sayısı davranış testiyle kanıtlanır; bu dosyanın
    kendisini sayan doğrulamalar kırılgandır, burada yok.)"""
    uretim = (PROJECT / 'pdf-chat.sh').read_text(encoding='utf-8')
    assert 'fakebin' not in uretim
    assert 'bos_kb=$(df -Pk "$ROOT/dist"' in uretim


def test_empty_test_directory_fails_before_running_or_building_appimage(tmp_path):
    project, env = _mock_project(tmp_path)
    _manifest_yaz(project)
    result = subprocess.run(['bash', str(project / 'pdf-chat.sh'), '--test'], env=env,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode != 0
    assert 'tests/test_*.py bulunamadı' in result.stderr
    assert 'xvfb-run' not in (tmp_path / 'docker.log').read_text()


def test_failed_xvfb_group_stops_all_before_appimage(tmp_path):
    project, env = _mock_project(tmp_path)
    (project / 'tests').mkdir()
    for n in range(31):
        (project / 'tests' / f'test_fake_{n:02}.py').write_text('def test_fake(): pass\n')
    docker = tmp_path / 'bin/docker'
    docker.write_text('''#!/bin/sh
printf "%s\\n" "$*" >> "$DOCKER_MOCK_LOG"
case "$*" in *"image inspect"*"--format"*) cat Dockerfile requirements.txt requirements-optional.txt 2>/dev/null | sha256sum | cut -c1-12; exit 0;; esac
case "$*" in
  *pdfchat-install-model.py*) mkdir -p "$PDFCHAT_DATA_ROOT/system/models/fastembed-pinned"; for f in config.json special_tokens_map.json tokenizer_config.json tokenizer.json model_optimized.onnx; do touch "$PDFCHAT_DATA_ROOT/system/models/fastembed-pinned/$f"; done;;
  *xvfb-run*) exit 37;;
esac
exit 0
''')
    docker.chmod(0o755)
    _manifest_yaz(project)
    result = subprocess.run(['bash', str(project / 'pdf-chat.sh'), '--all'], env=env,
                            capture_output=True, text=True, timeout=30)
    # --all first builds; fake model installer must leave the expected files.
    # Supply a ready model through a mock installer instead of networking.
    assert result.returncode != 0
    commands = (tmp_path / 'docker.log').read_text().splitlines()
    assert any('xvfb-run' in line for line in commands), result.stdout + result.stderr
    assert not any('appdir_builder.sh' in line for line in commands)


def test_appdir_builder_installs_wellformed_appstream_metadata():
    """appimagetool'un 'AppStream metadata missing' uyarısı kaynak dosyayla giderilir."""
    script = (PROJECT / 'scripts' / 'appdir_builder.sh').read_text()
    marker = 'cat > "$app/usr/share/metainfo/pdf-chat.appdata.xml" <<\'APPDATA\'\n'
    assert marker in script, 'appdata.xml kurulum satırı yok'
    body = script.split(marker, 1)[1].split('\nAPPDATA\n', 1)[0]
    import xml.dom.minidom
    root = xml.dom.minidom.parseString(body).documentElement
    assert root.tagName == 'component' and root.getAttribute('type') == 'desktop-application'
    assert root.getElementsByTagName('launchable')[0].firstChild.nodeValue.strip() == 'pdf-chat.desktop'
    assert 'Exec=pdf-chat' in script


@pytest.mark.skipif(not Path('/tmp/.X11-unix').exists(), reason='X11 soket dizini yok')
def test_run_gui_cleans_xauth_dir_even_when_app_crashes(tmp_path, monkeypatch):
    """Uygulama 139 gibi sıra dışı kodla ölünce trap hata basmamalı, /tmp sızmamalı."""
    fakebin = tmp_path / 'bin'
    fakebin.mkdir()
    xauth = fakebin / 'xauth'
    xauth.write_text('#!/bin/sh\ncase "$1" in nlist) printf "ffff :99  0000 41424344\\n"; exit 0;; -f) cat > /dev/null; exit 0;; *) exit 0;; esac\n')
    xauth.chmod(0o755)
    log = tmp_path / 'docker.log'
    docker = fakebin / 'docker'
    docker.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$DOCKER_MOCK_LOG"\n'
                      'case "$*" in *"image inspect"*"--format"*) '
                      'cat Dockerfile requirements.txt requirements-optional.txt '
                      '2>/dev/null | sha256sum | cut -c1-12; exit 0;; esac\n'
                      'case "$*" in *pdfchat-install-model.py*) exit 0;; *"--entrypoint python"*tkinterweb*) exit 0;; esac\n'
                      'case "$1" in info|image|build) exit 0;; run) exit 139;; *) exit 0;; esac\n')
    docker.chmod(0o755)
    docs = tmp_path / 'docs'
    docs.mkdir()
    env = os.environ.copy()
    env.update(PATH=f'{fakebin}:{env["PATH"]}', DOCKER_MOCK_LOG=str(log),
               DISPLAY=':99', PDFCHAT_DOCUMENTS_DIR=str(docs), TMPDIR=str(tmp_path),
               PDFCHAT_DATA_ROOT=str(tmp_path / 'data-dis'))
    result = subprocess.run(['bash', str(PROJECT / 'pdf-chat.sh'), '--run'],
                            env=env, capture_output=True, text=True, timeout=60,
                            cwd=str(tmp_path))
    assert result.returncode == 139
    assert 'bağlanmamış' not in result.stderr, result.stderr
    assert 'unbound variable' not in result.stderr, result.stderr
    assert not list(tmp_path.glob('pdfchat-xauth.*')), 'xauth dizini sızdı'


def test_content_hash_mismatch_rebuilds_image_before_scan(tmp_path):
    """Etiketsiz/eski etiketli imaj (ör. Dockerfile apt katmanı değişmiş):
    import taraması hiç denenmeden içerik-hash label'iyle yeniden derlenir;
    derleme tam bir kez --label taşır ve tarama tek geçişte geçer."""
    project = tmp_path / 'project'
    project.mkdir()
    for name in ['pdf-chat.sh', 'Dockerfile', 'requirements.txt', 'requirements-optional.txt']:
        shutil.copy2(PROJECT / name, project / name)
    shutil.copytree(PROJECT / 'src', project / 'src', ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copytree(PROJECT / 'scripts', project / 'scripts')
    fakebin = tmp_path / 'bin'
    fakebin.mkdir()
    log = tmp_path / 'docker.log'
    state = tmp_path / 'yeni-imaj'
    docker = fakebin / 'docker'
    docker.write_text('''#!/bin/sh
printf "%s\\\\n" "$*" >> "$DOCKER_MOCK_LOG"
case "$*" in *"image inspect"*"--format"*)
  if [ -f "$DOCKER_MOCK_STATE" ]; then
    cat Dockerfile requirements.txt requirements-optional.txt 2>/dev/null | sha256sum | cut -c1-12
  else
    echo bayat-etiket
  fi
  exit 0;;
esac
case "$*" in *pdfchat-install-model.py*) mkdir -p "$PDFCHAT_DATA_ROOT/system/models/fastembed-pinned"; for f in config.json special_tokens_map.json tokenizer_config.json tokenizer.json model_optimized.onnx; do touch "$PDFCHAT_DATA_ROOT/system/models/fastembed-pinned/$f"; done; exit 0;; esac
if [ "$1" = build ]; then touch "$DOCKER_MOCK_STATE"; fi
exit 0
''')
    docker.chmod(0o755)
    env = os.environ.copy()
    env.update(PATH=f'{fakebin}:{env["PATH"]}', DOCKER_MOCK_LOG=str(log),
               DOCKER_MOCK_STATE=str(state), PDFCHAT_DATA_ROOT=str(tmp_path / 'data-dis'))
    _manifest_yaz(project)
    result = subprocess.run(['bash', str(project / 'pdf-chat.sh'), '--models'],
                            env=env, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    commands = log.read_text().splitlines()
    builds = [line for line in commands if line.startswith('build ')]
    assert len(builds) == 1
    assert '--label org.pdfchat.content-hash' in builds[0]
    assert sum('--entrypoint python' in line and 'import nltk, spacy' in line
               for line in commands) == 1
