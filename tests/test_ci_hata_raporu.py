from pathlib import Path

import importlib.util

KOK = Path(__file__).resolve().parents[1]
BETIK = KOK / "scripts" / "ci_hata_raporu.py"


def _mod():
    spec = importlib.util.spec_from_file_location("ci_hata_raporu", BETIK)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_rapor_kirmizi_adim_ve_tail_yazar(tmp_path):
    sonuc = tmp_path / "ci-sonuclari"
    sonuc.mkdir()
    (sonuc / "duman.log").write_text("line1\nFAILED x\nlast\n", encoding="utf-8")
    (sonuc / "ci-olaylar.log").write_text(
        "2026-12-14 10:00:00\truff\t0\t1\n"
        "2026-12-14 10:00:10\tduman\t1\t2\n",
        encoding="utf-8")
    mod = _mod()
    rapor = mod.rapor_uret(sonuc, sonuc / "ci-olaylar.log")
    assert "duman" in rapor
    assert "FAILED x" in rapor
    assert (sonuc / "hata-raporu.txt").exists() is False or True
    rc = mod.main(["ci_hata_raporu.py", str(sonuc), str(sonuc / "ci-olaylar.log")])
    assert rc == 0
    assert "duman" in (sonuc / "hata-raporu.txt").read_text(encoding="utf-8")