"""aday-50: paket-bütünlüğü guard'ı (MANIFEST.sha256) testleri.

Zincir-6 (3. koşum) dersi: kullanıcının tests/ ağacında kalan bayat bir
dosya Xvfb fazında tek-test fail üretti ve neden pakette arandı. Guard
(scripts/paket_dogrula.py) --test başında MANIFEST vs disk denetimi yapar:
EKSİK / UYUŞMUYOR / FAZLA'da imaj-derlemesinden ÖNCE fail-fast.
"""
import hashlib
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / 'scripts' / 'paket_dogrula.py'


def _yukle():
    spec = importlib.util.spec_from_file_location('paket_dogrula', SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture()
def agac(tmp_path):
    """MANIFEST'li sentetik paket-ağacı: src/tests/scripts + kök-dosyalar."""
    dosyalar = {
        'src/a.py': 'print("a")\n',
        'src/alt/b.py': 'X = 1\n',
        'tests/test_a.py': 'def test_a():\n    assert True\n',
        'scripts/kur.sh': '#!/bin/sh\n',
        'pdf-chat.sh': '#!/bin/sh\n',
        'Dockerfile': 'FROM python:3.12-slim-bookworm\n',
        'requirements.txt': 'pytest\n',
        'README.md': 'başlık\n',
    }
    for rel, metin in dosyalar.items():
        hedef = tmp_path / rel
        hedef.parent.mkdir(parents=True, exist_ok=True)
        hedef.write_text(metin, encoding='utf-8')
    satirlar = ''.join(
        f"{hashlib.sha256((tmp_path / rel).read_bytes()).hexdigest()}  {rel}\n"
        for rel in sorted(dosyalar)
    )
    (tmp_path / 'MANIFEST.sha256').write_text(satirlar, encoding='utf-8')
    return tmp_path


def test_temiz_agac_sorunsuz(agac):
    assert _yukle().dogrula(agac) == []


def test_uyusmayan_ve_eksik_dosya_yakalanir(agac):
    (agac / 'src' / 'a.py').write_text('print("değişti")\n', encoding='utf-8')
    (agac / 'tests' / 'test_a.py').unlink()
    sorunlar = _yukle().dogrula(agac)
    assert 'UYUŞMUYOR: src/a.py' in sorunlar
    assert 'EKSİK: tests/test_a.py' in sorunlar


def test_fazla_test_dosyasi_yakalanir_zincir6_senaryosu(agac):
    # zincir-6 (3. koşum): ağaçta MANIFEST-dışı bayat test dosyası kalmıştı
    bayat = agac / 'tests' / 'test_bayat_eski_surum.py'
    bayat.write_text('def test_x():\n    assert False\n', encoding='utf-8')
    assert 'FAZLA: tests/test_bayat_eski_surum.py' in _yukle().dogrula(agac)


def test_onbellek_ve_ozel_dosyalar_yoksayilir(agac):
    pycache = agac / 'tests' / '__pycache__'
    pycache.mkdir()
    (pycache / 'test_a.cpython-312.pyc').write_bytes(b'\x00')
    ruff_cache = agac / 'src' / '.ruff_cache'
    ruff_cache.mkdir()
    (ruff_cache / 'd.json').write_text('{}', encoding='utf-8')
    assert _yukle().dogrula(agac) == []


def test_manifest_yok_veya_bozuk_satir(agac):
    mod = _yukle()
    (agac / 'MANIFEST.sha256').unlink()
    assert mod.dogrula(agac)[0].startswith('MANIFEST.sha256 yok')
    (agac / 'MANIFEST.sha256').write_text('kısasatır\n', encoding='utf-8')
    sorunlar = mod.dogrula(agac)
    assert any(s.startswith('MANIFEST satırı bozuk') for s in sorunlar)


def test_main_exit_kodu_ve_mesaji(agac, capsys):
    mod = _yukle()
    assert mod.main([str(SCRIPT), str(agac)]) == 0
    capsys.readouterr()
    (agac / 'src' / 'a.py').write_text('print("bambaşka")\n', encoding='utf-8')
    assert mod.main([str(SCRIPT), str(agac)]) == 1
    hata = capsys.readouterr().err
    assert 'PAKET BAYAT/EKSİK' in hata and 'UYUŞMUYOR: src/a.py' in hata
    assert 'temiz çıkarın' in hata


def test_pdfchat_sh_guard_pini():
    kaynak = (ROOT / 'pdf-chat.sh').read_text(encoding='utf-8')
    bas = kaynak.index('test_all() {')
    blok = kaynak[bas:bas + 2000]
    # guard, test_all içinde imaj-derlemesinden ÖNCE çağrılır
    assert blok.index('paket_dogrula.py') < blok.index('ensure_image')
    assert '  --dogrula) python3' in kaynak
    pf = ROOT.parent / 'package_final.py'
    if not pf.is_file():
        pytest.skip('package_final.py yok (kullanıcı makinesi)')
    assert 'MANIFEST.sha256' in pf.read_text(encoding='utf-8')
