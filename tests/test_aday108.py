"""aday-108: mingw-w64 C/C++ çapraz-derleme adımı — kullanıcı-kararı
("bunu kullanalım", 2026-11-18). Kanıt-zinciri (sandbox, gerçek-araçlar):
native/merhaba.c → x86_64-w64-mingw32-gcc → PE32+ (MZ) → wine koşumu rc=0.
Docker-yolu: Dockerfile.mingw + scripts/mingw_derle_ic.sh + --mingw.
GİZLİ-BULGU (bu-adayda-yakalandı): etkileşimli menüde 5b/5c echo'ları vardı
ama case-dalları YOKTU ('Geçersiz seçim' derdi) — menü↔case-parite pini
bu sınıfı kalıcı kapatır (aday-102/104 ile aynı kök: parçalı-ekleme)."""
import pathlib
import shutil
import subprocess

KOK = pathlib.Path(__file__).resolve().parents[1]


def test_108_dockerfile_mingw_pini():
    s = (KOK / "Dockerfile.mingw").read_text(encoding="utf-8")
    assert "FROM debian:bookworm-slim" in s
    assert "gcc-mingw-w64-x86-64" in s
    assert "g++-mingw-w64-x86-64" in s
    assert 'CMD ["bash", "scripts/mingw_derle_ic.sh"]' in s
    # kapsam-dürüstlüğü: ana-GUI yollarının yerine geçmez notu
    assert "--exe" in s and "--nuitka" in s


def test_108_shell_mingw_yolu():
    s = (KOK / "pdf-chat.sh").read_text(encoding="utf-8")
    assert "mingw_derle() {" in s
    assert "--mingw) prepare; mingw_derle ;;" in s
    assert "pdf-chat-mingw-builder:dev" in s
    assert "Dockerfile.mingw" in s
    assert "dist/mingw" in s
    rr = subprocess.run(["bash", "-n", str(KOK / "pdf-chat.sh")],
                        capture_output=True, text=True)
    assert rr.returncode == 0, rr.stderr
    # aday-110: kök-mount her şeyi kapsar (native dahil — kalemsel-mount yok)
    assert '-v "$ROOT:/app:ro"' in s


def test_108_menu_case_paritesi():
    """Menüde listelenen HER seçim case-dallarında olmalı (5b/5c-bulgusu)."""
    s = (KOK / "pdf-chat.sh").read_text(encoding="utf-8")
    import re
    etiketler = re.findall(r"echo '(\d+[a-z]?)\)", s)
    assert {"5b", "5c", "5d"} <= set(etiketler), etiketler
    bas = s.index("read -r -p 'Seçim: '")
    son = s.index("*) echo 'Geçersiz seçim.'", bas)
    case = s[bas:son]
    for et in etiketler:
        assert re.search(rf"(?<![\dA-Za-z]){re.escape(et)}\)", case), \
            f"menü {et}) için case-dalı yok"


def test_108_native_fixture():
    f = KOK / "native" / "merhaba.c"
    assert f.is_file()
    icerik = f.read_text(encoding="utf-8")
    assert "pdf-chat yerel yardimci" in icerik
    ic = (KOK / "scripts" / "mingw_derle_ic.sh").read_text(encoding="utf-8")
    assert "x86_64-w64-mingw32-gcc" in ic and "x86_64-w64-mingw32-g++" in ic


def test_108_gercek_derleme_varsa():
    cc = shutil.which("x86_64-w64-mingw32-gcc")
    if not cc:
        import pytest
        pytest.skip("mingw-w64 yok; Docker-yolu kullanıcıda (--mingw)")
    dst = KOK.parent / "aday108-smoke" / "q108"
    dst.mkdir(parents=True, exist_ok=True)
    exe = dst / "merhaba.exe"
    rr = subprocess.run([cc, "-O2", "-o", str(exe),
                         str(KOK / "native" / "merhaba.c")],
                        capture_output=True, text=True)
    assert rr.returncode == 0, rr.stderr
    assert exe.read_bytes()[:2] == b"MZ"     # PE imzası
