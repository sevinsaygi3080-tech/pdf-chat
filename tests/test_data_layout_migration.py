"""AppImage veri düzeni geçişi testleri.

Eski ~/.local/share/pdf-chat/{user,system} düzeninden
~/.local/share/pdf-chat/data/{user,system} düzenine tek yönlü taşıma:
başarılı taşıma, no-op, boş hedef, çakışma yedekleme, idempotentlik,
XDG_DATA_HOME desteği ve AppRun/builder entegrasyonu.
"""
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / 'scripts' / 'migrate-data-dirs.sh'
BUILDER = ROOT / 'scripts' / 'appdir_builder.sh'


def _clean_env(**extra) -> dict:
    env = {k: v for k, v in os.environ.items()
           if k not in ('XDG_DATA_HOME', 'PDFCHAT_DATA_DIR', 'PDFCHAT_SYSTEM_DIR', 'NLTK_DATA')}
    env['HOME'] = str(extra.pop('home'))
    env.update(extra)
    return env


def run_migration(home: Path, **extra) -> subprocess.CompletedProcess:
    return subprocess.run(['bash', str(SCRIPT)], env=_clean_env(home=home, **extra),
                          capture_output=True, text=True, timeout=60)


def base_dir(home: Path) -> Path:
    return home / '.local' / 'share' / 'pdf-chat'


def test_eski_duzen_yeni_duzene_tasinar(tmp_path):
    home = tmp_path / 'home'
    base = base_dir(home)
    (base / 'user' / 'sessions').mkdir(parents=True)
    (base / 'user' / 'sessions' / 'oturum.json').write_text('{}', encoding='utf-8')
    (base / 'system' / 'nltk_data').mkdir(parents=True)
    (base / 'system' / 'nltk_data' / 'punkt_tab').write_text('x', encoding='utf-8')

    result = run_migration(home)

    assert result.returncode == 0, result.stderr
    assert (base / 'data' / 'user' / 'sessions' / 'oturum.json').is_file()
    assert (base / 'data' / 'system' / 'nltk_data' / 'punkt_tab').is_file()
    assert not (base / 'user').exists()
    assert not (base / 'system').exists()
    assert 'Taşındı' in result.stdout


def test_eski_dizin_yoksa_islem_yapilmaz(tmp_path):
    home = tmp_path / 'home'
    result = run_migration(home)
    assert result.returncode == 0, result.stderr
    assert not base_dir(home).exists()


def test_bos_yeni_dizin_varsa_icerigiyle_degistirilir(tmp_path):
    home = tmp_path / 'home'
    base = base_dir(home)
    (base / 'user').mkdir(parents=True)
    (base / 'user' / 'ayar.toml').write_text('a=1', encoding='utf-8')
    (base / 'data' / 'user').mkdir(parents=True)  # boş hedef

    result = run_migration(home)

    assert result.returncode == 0, result.stderr
    assert (base / 'data' / 'user' / 'ayar.toml').is_file()
    assert not (base / 'user').exists()


def test_cakismada_eski_veri_yedeklenir(tmp_path):
    home = tmp_path / 'home'
    base = base_dir(home)
    (base / 'user').mkdir(parents=True)
    (base / 'user' / 'eski.json').write_text('eski', encoding='utf-8')
    (base / 'data' / 'user').mkdir(parents=True)
    (base / 'data' / 'user' / 'yeni.json').write_text('yeni', encoding='utf-8')

    result = run_migration(home)

    assert result.returncode == 0, result.stderr
    assert (base / 'data' / 'user' / 'yeni.json').is_file()
    backups = list((base / 'data').glob('user.eski-duzen-yedegi-*'))
    assert len(backups) == 1, backups
    assert (backups[0] / 'eski.json').read_text(encoding='utf-8') == 'eski'
    assert not (base / 'user').exists()
    assert 'Çakışma' in result.stdout


def test_gecis_idempotent(tmp_path):
    home = tmp_path / 'home'
    base = base_dir(home)
    (base / 'system').mkdir(parents=True)
    (base / 'system' / 'veri').write_text('v', encoding='utf-8')

    assert run_migration(home).returncode == 0
    once = sorted(p.relative_to(base).as_posix() for p in base.rglob('*') if p.is_file())
    result = run_migration(home)
    assert result.returncode == 0, result.stderr
    twice = sorted(p.relative_to(base).as_posix() for p in base.rglob('*') if p.is_file())
    assert once == twice == ['data/system/veri']


def test_xdg_data_home_destegi(tmp_path):
    home = tmp_path / 'home'
    xdg = tmp_path / 'xdg'
    base = xdg / 'pdf-chat'
    (base / 'user').mkdir(parents=True)
    (base / 'user' / 's.json').write_text('{}', encoding='utf-8')

    result = run_migration(home, XDG_DATA_HOME=str(xdg))

    assert result.returncode == 0, result.stderr
    assert (base / 'data' / 'user' / 's.json').is_file()
    assert not (base / 'user').exists()


def test_apprun_yeni_duzeni_kullanir_ve_gecisi_cagirir():
    text = BUILDER.read_text(encoding='utf-8')
    assert 'pdf-chat/user}' not in text.replace('pdf-chat/data/user}', '')
    assert 'pdf-chat/system}' not in text.replace('pdf-chat/data/system}', '')
    assert '${XDG_DATA_HOME:-$HOME/.local/share}/pdf-chat/data/user' in text
    assert '${XDG_DATA_HOME:-$HOME/.local/share}/pdf-chat/data/system' in text
    # AppRun geçiş betiğini hataya rağmen sürererek çağırır.
    assert '"$HERE/usr/share/pdfchat/migrate-data-dirs" || true' in text
    # Betik AppDir içine çalıştırılabilir kopyalanır.
    assert 'install -m 0755 /app/scripts/migrate-data-dirs.sh "$app/usr/share/pdfchat/migrate-data-dirs"' in text


def test_models_yedek_yolu_yeni_duzende():
    models = (ROOT / 'src' / 'pdfchat_models.py').read_text(encoding='utf-8')
    # Madde-8: sabit ev yedeği yok; zincir PDFCHAT_DATA_DIR'den türer,
    # XDG kökü ev yedeği olabilir ama tam sabit yol bulunmaz.
    assert "'.local/share/pdf-chat/data/system'" not in models
    assert "'.local/share'" in models
    assert "'pdf-chat/data/system'" in models
