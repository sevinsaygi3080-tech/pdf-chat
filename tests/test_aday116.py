# aday-116 pinleri — Nuitka dist-adı gerçeği + rename-dansı (repo-foldu).
# Kök-görüş: Nuitka standalone dist-klasörünü ana-modül-adından üretir
# (pdf_chat_app_v44.dist); --output-filename yalnız binary-adı. aday-101'in
# beklenen-yol kontrolü ilk gerçek başarılı derlemede yanlış-fail vuracaktı;
# Codespace-seansında (Copilot) Dockerfile.nuitka CMD rename-dansı ve
# pdf-chat.sh -x kontrolü ile düzeltildi — buraya birebir fold edildi.
# Ders-uyumu: pin yamayla BİRLİKTE evrilir; yalnız iki dosyaya bakar.
import pathlib

KOK = pathlib.Path(__file__).resolve().parents[1]


def test_dockerfile_cmd_rename_dansi():
    s = (KOK / "Dockerfile.nuitka").read_text(encoding="utf-8")
    assert "rm -rf dist/nuitka/pdf-chat-nuitka.dist" in s
    assert "mv dist/nuitka/pdf_chat_app_v44.dist dist/nuitka/pdf-chat-nuitka.dist" in s
    # build çekirdeği duruyor (aday-113 apt + aday-114 stamp ile uyumlu)
    assert "gcc libc6-dev patchelf ccache" in s
    assert "mv" in s.split("CMD", 1)[1]  # rename CMD içinde


def test_script_beklenen_yol_exe_kontrolu():
    s = (KOK / "pdf-chat.sh").read_text(encoding="utf-8")
    assert 'local exe="$ROOT/dist/nuitka/pdf-chat-nuitka.dist/pdf-chat-nuitka"' in s
    assert '[[ -x "$exe" ]]' in s
    # eski -f kontrolü kalktı
    assert '[[ -f "$ROOT/dist/nuitka' not in s
    # aday-114 stamp mekanizması duruyor
    assert "builder_imaji() {" in s
    assert 'builder_imaji "$nk_image"' in s


def test_eski_pin_kontrolu_dosya_uyumu():
    # test_aday101'in yol-string pini hâlâ geçerli (string scriptte yaşıyor)
    s = (KOK / "pdf-chat.sh").read_text(encoding="utf-8")
    assert "dist/nuitka/pdf-chat-nuitka.dist/pdf-chat-nuitka" in s
