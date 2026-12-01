"""aday-107: Codespaces-bulut-derleme kiti (.devcontainer) — kullanıcı
istemi: "Actions kota-sınırlı; codespaces ile kendin düzenleyebilir misin".
GitHub-connector Arena'da yok (list_connector_tools: unsupported) → repo +
Codespace başlatma kullanıcıda (git push + 2 tık); benim-tarafım: devcontainer
kiti + akış-dokümantasyonu. Dürüst-sınır (pin'li): Codespaces=LINUX → yalnız
--exe (Docker+wine+PyInstaller, aday-100-imajı) yolu bulutta koşar; Nuitka+MSVC
gerçek-Windows Codespaces'te MÜMKÜN DEĞİL (çapraz-derleme-yok-gerçeği).
Free-tier: personal 120 core-hour + 15GB (2-core ≈ 60 saat/ay; kaynaklar
2026-billing-docs; son-söz GitHub-billing)."""
import json
import pathlib

KOK = pathlib.Path(__file__).resolve().parents[1]


def test_107_devcontainer_kiti():
    yerel = KOK / "scripts" / "devcontainer.json"
    assert yerel.is_file(), "scripts/devcontainer.json yok"
    d = json.loads(yerel.read_text(encoding="utf-8"))
    assert d["image"].startswith("mcr.microsoft.com/devcontainers/base:")
    assert any("docker-in-docker" in k for k in d["features"]), d["features"]
    assert isinstance(d["postCreateCommand"], str) and "apt-get" in d["postCreateCommand"]
    # .devcontainer kopyası ile birebir eşlik (snapshot-tuzası: aday-100-dersi)
    dd = KOK / ".devcontainer" / "devcontainer.json"
    if dd.is_file():
        assert dd.read_text(encoding="utf-8") == yerel.read_text(encoding="utf-8")


def test_107_readme_akis_pini():
    r = (KOK / "README.md").read_text(encoding="utf-8")
    for a in ("Codespaces", "docker-in-docker", "git push", "./pdf-chat.sh --exe"):
        assert a in r, f"README-akis-eksik: {a}"


def test_107_nuitka_codespace_durus_pini():
    """Dürüstlük-guard: Codespaces-bölümü Nuitka+MSVC vadetmemeli."""
    r = (KOK / "README.md").read_text(encoding="utf-8")
    assert "Nuitka+MSVC Codespaces'te yok" in r
