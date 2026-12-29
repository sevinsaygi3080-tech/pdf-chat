"""aday-112: GUI provider-buton satırına 4. buton — "Open" (OpenRouter).
Kullanıcı-istemi: "groq ollama ve cohere butonlarının yanına open diye".
Yama: 4-kolonlu-grid + btn_open (_switch("openrouter")) + _switch'in
buton-vurgu bloğunun 4-butonlu-döngüye evrimi (renk-eşdeğerliği kanıtlı:
groq=C['accent']=#7C6AF7, ollama=C['green']=#38D9A9, cohere=#6366f1,
openrouter=#f59e0b). ANAHTAR-HİÇBİR-KODDA-HARD-CODE-DEĞİL: kullanıcı
Open-sekmesine yapıştırır → keyring/settings (aday-90t-politikası) veya
OPENROUTER_API_KEY env."""
import pathlib

KOK = pathlib.Path(__file__).resolve().parents[1]


def test_112_btn_open_pini():
    s = (KOK / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    assert 'text="Open",' in s
    assert 'command=lambda: self._switch("openrouter")' in s
    assert "self.btn_open = ctk.CTkButton(" in s
    assert 'self.btn_open.grid(row=0, column=3, sticky="ew", padx=(3, 0))' in s
    assert "pf.grid_columnconfigure((0, 1, 2, 3, 4, 5), weight=1)" in s   # aday-132: +NV; +Particle


def test_112_bes_saglayici_dugme_yazilari_pini():
    """0c46df6: ikonlar kaldirildi; bes dugme kisa yaziyla pinlenir. Kenar 340."""
    s = (KOK / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    for yazi, komut in (
        ("Groq", 'command=lambda: self._switch("groq")'),
        ("Ollama", 'command=lambda: self._switch("ollama")'),
        ("Cohere", 'command=lambda: self._switch("cohere")'),
        ("Open", 'command=lambda: self._switch("openrouter")'),
        ("NV", 'command=lambda: self._switch("nvidia")'),
    ):
        assert f'text="{yazi}",' in s
        assert komut in s
    # eski ikonlu yazilar geri gelmemeli (kesik yazi regresyonu)
    for eski in ("⚡ Groq", "☁ Ollama", "✦ Cohere"):
        assert f'text="{eski}"' not in s
    assert "SIDEBAR_WIDTH: int = 340" in (KOK / "src" / "pdfchat_app_config.py").read_text(encoding="utf-8")


def test_112_switch_dongusu_4_buton():
    s = (KOK / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    assert '("openrouter", self.btn_open)' in s
    # eski 3-dallı-if blokları kalkmış olmalı (vurgu-artık-döngüde):
    assert "elif p == \"cohere\":" not in s
    # PROVIDERS renkleri (aday-109) buton-vurgusuna kaynak:
    assert 'fg_color=pv["color"], hover_color=pv["color_h"],' in s


def test_112_anahtar_hard_code_yasak():
    """Kullanıcı-anahtarı KAYNAĞA GİRMEZ (aday-109-ilkesi; KVKK/EULA-kapsamı)."""
    s = (KOK / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    assert "sk-or-v1-" not in s.replace('placeholder": "sk-or-v1-..."', "")
    import subprocess
    rr = subprocess.run(
        ["grep", "-rl", "--include=*.py", "--include=*.sh", "--include=*.md",
         "--include=*.json", "--include=*.toml", "sk-or-v1-29525707194718ab",
         str(KOK)], capture_output=True, text=True)
    # pin-kendisi hariç (scan-dizesi-literali; aday-106 self-exclusion dersi)
    kalan = [sat for sat in rr.stdout.splitlines()
             if "test_aday112.py" not in sat]
    assert kalan == [], kalan
