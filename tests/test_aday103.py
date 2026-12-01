"""aday-103: MANIFEST.sha256 proje-göreli-yol yaması (kullanıcı-kararı (A),
2026-11-18). aday-102-bulgusu: manifest `pdf-chat/`-önekli yollarla yazılıyor-
du; doğrulayıcı `$ROOT` ile çağrıldığından --test/--dogrula'nın bütünlük
adımı kullanıcı-tarafında hep EKSİK+FAZLA üretiyordu (aday-101-zip'te
empirik: `+654 sorun daha`; rm -rf talimatı boşuna). Yeni-manifest: ÇIPLAK
yol (`Dockerfile`, `src/...`); öz-satır = gövde-hash (doğrulayıcı öz-satırını
atlar — paket_dogrula.py: `if yol == "MANIFEST.sha256": continue`).
"""
import hashlib
import pathlib
import re
import subprocess
import sys

KOK = pathlib.Path(__file__).resolve().parents[1]


def test_103_manifest_ciplak_yol_ve_hash_uyumu():
    satirlar = (KOK / "MANIFEST.sha256").read_text(encoding="utf-8").splitlines()
    assert satirlar, "MANIFEST boş"
    govde = 0
    for sat in satirlar:
        ozet, ay, yol = sat.partition("  ")
        assert ay and re.fullmatch(r"[0-9a-f]{64}", ozet), sat
        assert " " not in yol, sat
        # aday-102-bulgusu-regresyonu: zip-göreli önek YASAK
        assert not yol.startswith("pdf-chat/"), f"önek-kalıntısı: {yol}"
        if yol == "MANIFEST.sha256":
            continue
        hedef = KOK / yol
        assert hedef.is_file(), f"EKSİK: {yol}"
        assert hashlib.sha256(hedef.read_bytes()).hexdigest() == ozet, yol
        govde += 1
    assert govde >= 357, govde


def test_103_paket_dogrula_temiz():
    """Kullanıcı-garantisi: --test'in İLK adımı (bütünlük) gerçekten geçer."""
    rr = subprocess.run(
        [sys.executable, str(KOK / "scripts" / "paket_dogrula.py"), str(KOK)],
        capture_output=True, text=True,
    )
    assert rr.returncode == 0, rr.stdout + rr.stderr
    assert "Paket-bütünlüğü OK" in rr.stdout


def test_104_help_tum_girisleri_listeler():
    """aday-104 regresyonu: --help tüm case-girişlerini listeler.
    2026-11-18'de --exe/--nuitka case'e+menüye (5b/5c) eklenmiş ama
    help-heredoc'una eklenmemişti (kullanıcı-logu: 'neden listede yok')."""
    rr = subprocess.run([str(KOK / "pdf-chat.sh"), "--help"],
                        capture_output=True, text=True)
    assert rr.returncode == 0, rr.stderr
    cikti = rr.stdout
    for anahtar in ("--all-run", "--build", "--test", "--dogrula",
                    "--models", "--appimage", "--exe", "--nuitka",
                    "--run", "--shell", "--help"):
        assert anahtar in cikti, f"--help eksik: {anahtar}"
    # menü-5b/5c de hâlâ yerinde:
    shell = (KOK / "pdf-chat.sh").read_text(encoding="utf-8")
    assert "5b) Yalnızca Windows EXE (Docker+wine)" in shell
    assert "5c) Yalnızca Linux çalıştırılabilir (Docker+Nuitka)" in shell
