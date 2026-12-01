"""aday-106: kullanıcı --test bulguları (2026-11-18, elma@armut) — üç-kök-
neden-yaması. (1) 9×FileNotFound: test_mounts yalnız src/tests/scripts/
pdf-chat.sh/Dockerfile/requirements.txt/requirements-optional.txt bağlıyordu;
testlerin okuduğu MANIFEST.sha256, Dockerfile.exe/.nuitka, requirements-exe/
dev.txt, LICENSE, THIRD_PARTY_NOTICES.md, README.md, dogrulama/, man/ imajda
COPY edilmediğinden konteynerde YOKTU (sandbox-koşumları bu yolu hiç
koşmıyordu — Docker yok). (2) fitz-testi sabit /home/user/pytest-tmp —
konteynerde dizin yok → FzErrorSystem; tmp_path ile taşınabilir. (3) 📋/⌕
glifleri src'ye sonradan girmişti; sandbox'ta DejaVu font YOK → glyph-testleri
hep SKIP (kör-nokta); ortam-kur artık fonts-dejavu-core+fontTools kurar ve
testler sandbox'ta da gerçek koşar."""
import pathlib
import re

KOK = pathlib.Path(__file__).resolve().parents[1]


def test_106_root_mount_yapisal_parite():
    """aday-106 (aday-110-güncellemesi): kalemi-kalem-mount asla yetmez
    (kullanıcı 2. koşumu: legacy/*, .dockerignore, .gitignore, ruff.toml
    EKSİK). Yapısal-parite: TÜM proje-kökü tek-mount → /app birebir
    workspace; manifest'teki HER girdi konteynerde var."""
    shell = (KOK / "pdf-chat.sh").read_text(encoding="utf-8")
    # yalnız test_mounts bloğu (dosya-geneli değil — çeviri-probe'unun
    # src/scripts mount'u meşru ve farklı bağlam)
    bas = shell.index("local test_mounts=(")
    son = shell.index(')', shell.index('"$DATA_ROOT:/data"', bas))
    blok = shell[bas:son]
    assert '-v "$ROOT:/app:ro"' in blok
    assert '"$DATA_ROOT:/data"' in blok
    # eski-kalemsel-mount'lar blokta KALMAMIŞ olmalı (parite artık kökten):
    for eski in ('-v "$ROOT/src:/app/src:ro"',
                 '-v "$ROOT/MANIFEST.sha256:/app/MANIFEST.sha256:ro"',
                 '-v "$ROOT/legacy:/app/legacy:ro"'):
        assert eski not in blok, eski


def test_106_testlerde_sabit_ev_dizini_yasak():
    """aday-106b: tests/ içinde sabit /home/user/... dosya-dizini KULLANIMI
    yasak (konteynerde yok). Dize-bağlamı-istisnaları (ör. TIKTOKEN_CACHE_DIR
    değeri, uploads yolu) ayrıntılı-listede-durur."""
    istisna = {
        ("test_runtime_log_fixes.py", "/home/user/uploads/"),
        ("test_aday91.py", "/home/user/tiktoken-test"),
    }
    for t in sorted((KOK / "tests").glob("*.py")):
        if t.name == "test_aday106.py":
            continue  # pin-kendisi: istisna-listesi verisini içerir
        docstring = False
        for i, ham in enumerate(t.read_text(encoding="utf-8").splitlines(), 1):
            if ham.count('"""') % 2 == 1:
                docstring = not docstring
                continue
            if docstring or ham.lstrip().startswith("#"):
                continue  # docstring/yorum içindeki metin kod-değil
            satir = ham
            if "/home/user" in satir and "__pycache__" not in satir:
                for (ad, on_ek) in istisna:
                    if t.name == ad and on_ek in satir:
                        break
                else:
                    raise AssertionError(f"{t.name}:{i} sabit /home/user: {satir.strip()}")
    # asıl-regresyon (aday-86 fitz): tmp_path kullanımını pini
    fitz_test = (KOK / "tests" / "test_aday86.py").read_text(encoding="utf-8")
    assert "dir=\"/home/user/pytest-tmp\"" not in fitz_test
    assert "tmp_path / \"netlestir-dnm.pdf\"" in fitz_test


def test_106_glif_yasaklari_kaynakta():
    """aday-106c: 📋 ve ⌕ yasak-kalıntıları kaynakta OLMAMALI (gerçek-guard:
    test_ui_glyphs; artık sandbox'ta da koşar — fonts-dejavu-core+fontTools)."""
    for p in sorted((KOK / "src").glob("*.py")):
        metin = p.read_text(encoding="utf-8")
        assert "📋" not in metin, p.name
        assert "⌕" not in metin, p.name
