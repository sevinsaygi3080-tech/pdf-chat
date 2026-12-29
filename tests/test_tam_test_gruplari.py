"""Tam test dosyalarının matrix gruplarına bölünmesi."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BETIK = ROOT / "scripts" / "tam_test_gruplari.py"


def test_gruplar_tum_dosyalari_kaplar(tmp_path):
    kok = tmp_path / "repo"
    (kok / "tests" / "alt").mkdir(parents=True)
    for i in range(7):
        (kok / "tests" / f"test_{i}.py").write_text(
            "x" * (i + 1), encoding="utf-8")
    (kok / "tests" / "alt" / "test_alt.py").write_text("y" * 10, encoding="utf-8")
    kod = (
        "import sys; sys.path.insert(0, %r); "
        "import tam_test_gruplari as t; "
        "g = t.gruplari_bol(%r, 4); "
        "print('\\n'.join(sorted(x for grup in g for x in grup)))"
        % (str(BETIK.parent), str(kok))
    )
    sonuc = subprocess.run([sys.executable, "-c", kod],
                           capture_output=True, text=True)
    assert sonuc.returncode == 0, sonuc.stderr
    satirlar = sonuc.stdout.splitlines()
    assert len(satirlar) == 8
    assert len(set(satirlar)) == 8


def test_grup_betik_cikisi_bos_degil():
    r = subprocess.run([sys.executable, str(BETIK), "--grup", "1", "--toplam", "4"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip()
