"""manifest_guncelle: dosya-adıyla güncelleme + sıralı çıktı."""
import hashlib
import importlib.util
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
SCRIPT = KOK / 'scripts' / 'manifest_guncelle.py'
PAKET = KOK / 'scripts' / 'paket_dogrula.py'


def _yukle(name, yol):
    spec = importlib.util.spec_from_file_location(name, yol)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture()
def agac(tmp_path):
    dosyalar = {
        'src/a.py': 'print("a")\n',
        'tests/test_a.py': 'def test_a():\n    assert True\n',
        'scripts/b.py': '# b\n',
        'README.md': 'merhaba\n',
    }
    for rel, metin in dosyalar.items():
        h = tmp_path / rel
        h.parent.mkdir(parents=True, exist_ok=True)
        h.write_text(metin, encoding='utf-8')
    satirlar = ''.join(
        f"{hashlib.sha256((tmp_path / r).read_bytes()).hexdigest()}  {r}\n"
        for r in sorted(dosyalar))
    (tmp_path / 'MANIFEST.sha256').write_text(satirlar, encoding='utf-8')
    return tmp_path


def _yollar(kok):
    return [s.partition('  ')[2] for s in
            (kok / 'MANIFEST.sha256').read_text(encoding='utf-8').splitlines()
            if s.strip()]


def test_degiseni_ada_gore_gunceller(agac):
    mod = _yukle('manifest_guncelle', SCRIPT)
    (agac / 'src' / 'a.py').write_text('print("zz")\n', encoding='utf-8')
    degisen = mod.guncelle(agac, ['src/a.py'])
    assert degisen == ['src/a.py']
    yollar = _yollar(agac)
    assert yollar == sorted(yollar)
    satir = next(s for s in (agac / 'MANIFEST.sha256').read_text().splitlines()
                 if s.endswith('src/a.py'))
    assert satir.partition('  ')[0] == \
        hashlib.sha256(b'print("zz")\n').hexdigest()


def test_yeni_dosya_sirali_yere_girer(agac):
    mod = _yukle('manifest_guncelle', SCRIPT)
    (agac / 'src' / 'yeni.py').write_text('X = 1\n', encoding='utf-8')
    degisen = mod.guncelle(agac, ['src/yeni.py'])
    assert degisen == ['src/yeni.py']
    yollar = _yollar(agac)
    assert yollar == sorted(yollar)
    assert 'src/yeni.py' in yollar


def test_silinen_dosya_cikar(agac):
    mod = _yukle('manifest_guncelle', SCRIPT)
    (agac / 'scripts' / 'b.py').unlink()
    mod.guncelle(agac, ['scripts/b.py'])
    assert 'scripts/b.py' not in _yollar(agac)


def test_yinelenen_yol_hata(agac):
    mod = _yukle('manifest_guncelle', SCRIPT)
    satir = (agac / 'MANIFEST.sha256').read_text(encoding='utf-8')
    (agac / 'MANIFEST.sha256').write_text(satir + satir.splitlines()[0] + '\n',
                                         encoding='utf-8')
    with pytest.raises(ValueError, match='yinelenen'):
        mod.guncelle(agac, ['README.md'])


def test_paket_dogrula_sirasiz_yakalar(agac):
    paket = _yukle('paket_dogrula', PAKET)
    satirlar = (agac / 'MANIFEST.sha256').read_text(
        encoding='utf-8').splitlines()
    ters = list(reversed(satirlar))
    (agac / 'MANIFEST.sha256').write_text('\n'.join(ters) + '\n',
                                         encoding='utf-8')
    sorunlar = paket.dogrula(agac)
    assert any(s.startswith('SIRASIZ:') for s in sorunlar)


def test_paket_dogrula_sirali_temiz(agac):
    paket = _yukle('paket_dogrula', PAKET)
    assert paket.dogrula(agac) == []


def test_main_kullanim(agac, capsys):
    mod = _yukle('manifest_guncelle', SCRIPT)
    assert mod.main(['x']) == 2


def test_status_yollari_yeniden_adlandirmayi_kapsar():
    mod = _yukle('manifest_guncelle', SCRIPT)
    yollar = mod._status_yollari('R  src/yeni.py\0src/eski.py\0')
    assert yollar == {'src/yeni.py', 'src/eski.py'}


def test_degisenler_yeni_klasordeki_ignore_dosyalarini_atlar(tmp_path):
    import shutil
    import subprocess

    if shutil.which('git') is None:
        pytest.skip('git bulunamadı')
    mod = _yukle('manifest_guncelle', SCRIPT)
    subprocess.run(['git', 'init', '-q'], cwd=tmp_path, check=True)
    (tmp_path / '.gitignore').write_text('__pycache__/\n', encoding='utf-8')
    (tmp_path / 'src').mkdir()
    (tmp_path / 'src' / 'yeni.py').write_text('x = 1\n', encoding='utf-8')
    (tmp_path / 'src' / '__pycache__').mkdir()
    (tmp_path / 'src' / '__pycache__' / 'yeni.pyc').write_bytes(b'x')
    yollar = mod._degisenler(tmp_path)
    assert 'src/yeni.py' in yollar
    assert 'src/__pycache__/yeni.pyc' not in yollar
