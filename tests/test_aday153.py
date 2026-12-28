"""aday-153: etkin veri klasörü etiketi + eski kök göçü (ezmesiz, tek soru).

Kapsam: toolbar kısa yolu; eski kök listesi; ozet hesabı; kopyalama
(var olan ezilmez, düz-metin anahtar yalnız keyring, hedef ayara düz metin
yazılmaz); açılış sorusu tek kez ve migration_done sonrası sessiz.
"""

import pathlib

import pytest

import pdf_chat_app_v44 as v44
from test_kutuphane import GUI, _kur


@pytest.fixture()
def unwrap(monkeypatch, tmp_path):
    app = _kur(monkeypatch, tmp_path)
    yield app
    app.destroy()


def _ayar_yaz(yol: pathlib.Path, metin: str) -> None:
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(metin, encoding="utf-8")


# ── Toolbar etiketi ────────────────────────────────────────────────

@GUI
def test_153_toolbar_veri_klasoru_etiketi_var(unwrap):
    metin = unwrap.tb_data_dir.cget("text")
    assert metin.strip() != ""
    assert len(metin) <= 48
    # Etiket yerleşmiş ve görünür olmalı; üst çubukta 0 genişliğe sıkışmamalı.
    assert unwrap.tb_data_dir.winfo_manager() != ""
    assert unwrap.tb_data_dir.winfo_ismapped()
    assert unwrap.tb_data_dir.winfo_width() > 1
    # Kaynakta etiket ve ipucu bağlı.
    src = pathlib.Path(v44.__file__).read_text(encoding="utf-8")
    assert "self.tb_data_dir" in src
    assert "_veri_yolu_ipucu_goster" in src
    assert "_veri_yolu_ipucu_gizle" in src


class _SahtePencere:
    def __init__(self, baslik: str) -> None:
        self.baslik = baslik

    def title(self, yeni: str | None = None):
        if yeni is None:
            return self.baslik
        self.baslik = yeni
        return yeni


class _SahteEtiket:
    def __init__(self, metin: str) -> None:
        self.metin = metin

    def cget(self, anahtar: str):
        assert anahtar == "text"
        return self.metin


def test_153_ipucu_tam_yol_gosterir_ve_cift_enter_basligi_bozmaz(monkeypatch, tmp_path):
    monkeypatch.setattr(v44, "DATA_DIR", str(tmp_path / "veri"))
    pencere = _SahtePencere("PDF Chat - Baslik")
    etiket = _SahteEtiket("~/veri")
    # Tek giriş: tam yol görünür.
    v44._veri_yolu_ipucu_goster(pencere, etiket)
    assert pencere.baslik == str(tmp_path / "veri")
    # Leave olmadan ikinci giriş eski başlığı ezmez.
    v44._veri_yolu_ipucu_goster(pencere, etiket)
    v44._veri_yolu_ipucu_gizle(pencere)
    assert pencere.baslik == "PDF Chat - Baslik"


def test_153_kisa_veri_yolu():
    ev = str(pathlib.Path.home())
    assert v44._kisa_veri_yolu(ev) == "~"
    uzun = str(pathlib.Path(ev) / "buyuk" / ("klasor-adi" * 5))
    kisa = v44._kisa_veri_yolu(uzun)
    assert kisa.startswith("…")
    assert len(kisa) <= 48


# ── Eski kök listesi ──────────────────────────────────────────────

def test_153_eski_kokler_etkini_dislar(monkeypatch):
    monkeypatch.setattr(v44.Path, "home", classmethod(lambda cls: pathlib.Path("/ev")) if False else None, raising=False) if False else None
    gercek_home = pathlib.Path.home
    monkeypatch.setattr(pathlib.Path, "home", classmethod(lambda cls: pathlib.Path("/ev")))
    kokler = v44._eski_veri_kokleri("/ev/.config/pdf-chat/data/user")
    adlar = [str(k) for k in kokler]
    assert "/ev/.config/pdf-chat/data/user" not in adlar
    assert "/ev/.local/share/pdf-chat/data/user" in adlar
    assert "/ev/pdf-chat-data/user" in adlar
    monkeypatch.setattr(pathlib.Path, "home", classmethod(lambda cls: gercek_home()))


# ── Özet ──────────────────────────────────────────────────────────

def test_153_ozet_ayar_ve_eksik_pdf(tmp_path, monkeypatch):
    aktif = tmp_path / "aktif"
    eski = tmp_path / "eski"
    aktif.mkdir(); (aktif / "pdf").mkdir()
    (aktif / "pdf" / "var.pdf").write_bytes(b"PDF")
    (aktif / "settings.toml").write_text('provider = "groq"\n', encoding="utf-8")
    eski.mkdir(); (eski / "pdf").mkdir()
    (eski / "pdf" / "var.pdf").write_bytes(b"ESKI")
    (eski / "pdf" / "yeni.pdf").write_bytes(b"PDF")
    _ayar_yaz(eski / "settings.toml", 'provider = "nvidia"\ntheme = "light"\n')
    monkeypatch.setattr(v44, "_load_api_key_secure", lambda p, d: "")
    pdf_adlari, _saglayicilar, ayar_var = v44._eksikler(eski, aktif)
    assert ayar_var is True  # theme aktifte yok
    assert pdf_adlari == ["yeni.pdf"]


def test_153_kopya_ezmez_ve_anahtari_keyringe_tasi(tmp_path, monkeypatch):
    aktif = tmp_path / "aktif"
    eski = tmp_path / "eski"
    aktif.mkdir(); (aktif / "pdf").mkdir()
    (aktif / "pdf" / "var.pdf").write_text("AKTIF", encoding="utf-8")
    (aktif / "settings.toml").write_text('provider = "groq"\n', encoding="utf-8")
    eski.mkdir(); (eski / "pdf").mkdir()
    (eski / "pdf" / "var.pdf").write_text("ESKI", encoding="utf-8")
    (eski / "pdf" / "yeni.pdf").write_text("YENI", encoding="utf-8")
    eski_anahtar = "-".join(("ESKI", "DUZ", "METIN"))
    _ayar_yaz(eski / "settings.toml",
              f'provider = "nvidia"\nnvidia_key = "{eski_anahtar}"\ntheme = "light"\n')
    kaydedilen: dict[str, str] = {}

    def sahte_kaydet(provider, key):
        kaydedilen[provider] = key
        return True

    def sahte_yukle(provider, ayar):
        # Hedef ayarda anahtar yoksa boş (keyring henüz boş sayılır).
        if provider in kaydedilen:
            return kaydedilen[provider]
        return ayar.get(f"{provider}_key", "") if isinstance(ayar.get(f"{provider}_key"), str) else ""

    monkeypatch.setattr(v44, "_save_api_key_secure", sahte_kaydet)
    monkeypatch.setattr(v44, "_load_api_key_secure", sahte_yukle)
    rapor = v44._eski_veriyi_kopyala(eski, aktif)
    assert (aktif / "pdf" / "var.pdf").read_text(encoding="utf-8") == "AKTIF"
    assert (aktif / "pdf" / "yeni.pdf").read_text(encoding="utf-8") == "YENI"
    assert rapor["pdf"] == ["yeni.pdf"]
    assert rapor["anahtar"] == ["nvidia"]
    assert kaydedilen.get("nvidia") == eski_anahtar
    hedef_metin = (aktif / "settings.toml").read_text(encoding="utf-8")
    assert eski_anahtar not in hedef_metin
    assert 'provider = "groq"' in hedef_metin  # hedef ayarın değeri ezilmedi
    assert "theme" in hedef_metin  # eksik ayar eklendi
    assert "nvidia_key_source" in hedef_metin


def test_153_kopya_hedef_anahtarini_ezmez(tmp_path, monkeypatch):
    aktif = tmp_path / "aktif"
    eski = tmp_path / "eski"
    aktif.mkdir()
    (aktif / "settings.toml").write_text(
        'nvidia_key_source = "keyring"\n', encoding="utf-8")
    eski.mkdir()
    _ayar_yaz(eski / "settings.toml", 'nvidia_key = "ESKI"\n')
    kaydedilen: dict[str, str] = {}

    monkeypatch.setattr(v44, "_save_api_key_secure",
                        lambda p, k: kaydedilen.update({p: k}) or True)
    monkeypatch.setattr(v44, "_load_api_key_secure",
                        lambda p, d: "AKTIF-ANAHTAR" if p == "nvidia" else "")
    v44._eski_veriyi_kopyala(eski, aktif)
    assert kaydedilen == {}  # eski düz metin keyring'e yazılmadı
    hedef = (aktif / "settings.toml").read_text(encoding="utf-8")
    assert "ESKI" not in hedef.replace("AKTIF-ANAHTAR", "")


def test_153_kopya_ic_anahtar_sizdirmaz_ve_promptlari_getirir(tmp_path, monkeypatch):
    aktif = tmp_path / "aktif"
    eski = tmp_path / "eski"
    aktif.mkdir()
    eski.mkdir()
    (aktif / "settings.toml").write_text('provider = "groq"\n', encoding="utf-8")
    ic_anahtar = "-".join(("IC", "SIZINTI"))
    _ayar_yaz(eski / "settings.toml",
              'custom_system_prompt = "eski prompt"\n'
              '[pdf_system_prompts]\n"/eski/a.pdf" = "pdf prompt"\n'
              f'[cohere]\napi_key = "{ic_anahtar}"\nmodel = "command-a"\n')
    kaydedilen: dict[str, str] = {}

    monkeypatch.setattr(v44, "_save_api_key_secure",
                        lambda p, k: kaydedilen.update({p: k}) or True)
    monkeypatch.setattr(v44, "_load_api_key_secure", lambda p, d: "")
    rapor = v44._eski_veriyi_kopyala(eski, aktif)
    hedef = (aktif / "settings.toml").read_text(encoding="utf-8")
    assert ic_anahtar not in hedef
    assert "eski prompt" in hedef
    assert "pdf prompt" in hedef
    assert kaydedilen.get("cohere") == "IC-SIZINTI"
    assert "cohere" in rapor["anahtar"]


# ── Açılış sorusu tek kez ─────────────────────────────────────────

@GUI
def test_153_acilis_sorusu_tek_kez_ve_sessiz(unwrap, monkeypatch, tmp_path):
    eski = tmp_path / "eski"
    eski.mkdir()
    (eski / "settings.toml").write_text('provider = "groq"\n', encoding="utf-8")
    monkeypatch.setattr(v44, "_eski_veri_kokleri", lambda aktif: [eski])
    monkeypatch.setattr(v44, "DATA_DIR", str(tmp_path / "aktif"))
    (tmp_path / "aktif").mkdir(exist_ok=True)
    sorular = {"s": 0}

    def sahte_yesno(*_a, **_k):
        sorular["s"] += 1
        return False  # hayır de; ikinci soru (bir daha sorma?) de hayır sayılır

    monkeypatch.setattr(v44.messagebox, "askyesno", sahte_yesno)
    # migration_done yok: hayır de; not kaydedilir ve ikinci çağrı sessiz olur.
    unwrap._eski_veri_tasima_sor()
    ilk = sorular["s"]
    assert ilk == 1  # decline tek sorudur; ikinci soru yok
    assert unwrap._settings.get("aday153_migration_done") is True
    unwrap._eski_veri_tasima_sor()
    assert sorular["s"] == ilk  # ikinci çağrı sessiz (guard)


@GUI
def test_153_migration_done_sonrasi_sessiz(unwrap, monkeypatch, tmp_path):
    eski = tmp_path / "eski"
    eski.mkdir()
    (eski / "settings.toml").write_text('provider = "groq"\n', encoding="utf-8")
    monkeypatch.setattr(v44, "_eski_veri_kokleri", lambda aktif: [eski])
    monkeypatch.setattr(v44, "DATA_DIR", str(tmp_path / "aktif"))
    (tmp_path / "aktif").mkdir(exist_ok=True)
    unwrap._settings["aday153_migration_done"] = True
    cagrildi = []

    def sahte_yesno(*_a, **_k):
        cagrildi.append(1)
        return True

    monkeypatch.setattr(v44.messagebox, "askyesno", sahte_yesno)
    unwrap._eski_veri_tasima_sor()
    assert cagrildi == []  # sorulmaz


@GUI
def test_153_declined_copy_marks_done_and_saves(unwrap, monkeypatch, tmp_path):
    """Regression: decline must set + save aday153_migration_done (one ask only)."""
    eski = tmp_path / "eski"
    eski.mkdir()
    (eski / "settings.toml").write_text('provider = "groq"\n', encoding="utf-8")
    monkeypatch.setattr(v44, "_eski_veri_kokleri", lambda aktif: [eski])
    monkeypatch.setattr(v44, "DATA_DIR", str(tmp_path / "aktif"))
    (tmp_path / "aktif").mkdir(exist_ok=True)
    monkeypatch.setattr(v44, "_load_api_key_secure", lambda p, d: "")
    saved = {}

    def sahte_save(data):
        saved.update(data)
        return True

    monkeypatch.setattr(v44, "save_settings", sahte_save)
    sorular = {"s": 0}

    def sahte_yesno(*_a, **_k):
        sorular["s"] += 1
        return False

    monkeypatch.setattr(v44.messagebox, "askyesno", sahte_yesno)
    unwrap._settings.pop("aday153_migration_done", None)
    unwrap._aday153_soruldu = False
    unwrap._eski_veri_tasima_sor()
    assert sorular["s"] == 1
    assert unwrap._settings.get("aday153_migration_done") is True
    assert saved.get("aday153_migration_done") is True


@GUI
def test_153_two_roots_each_gets_own_question(unwrap, monkeypatch, tmp_path):
    """Review: two old roots -> two independent yes/no questions, one final save."""
    aktif = tmp_path / "aktif2"
    aktif.mkdir(exist_ok=True)
    kokler = []
    for ad in ("eski1", "eski2"):
        kok = tmp_path / ad
        kok.mkdir()
        (kok / "settings.toml").write_text('provider = "groq"\n', encoding="utf-8")
        kokler.append(kok)
    monkeypatch.setattr(v44, "_eski_veri_kokleri", lambda a: kokler)
    monkeypatch.setattr(v44, "DATA_DIR", str(aktif))
    monkeypatch.setattr(v44, "_load_api_key_secure", lambda p, d: "")
    monkeypatch.setattr(v44, "load_settings", lambda: {})
    saved = {}

    def sahte_save(data):
        saved.update(data)
        return True

    monkeypatch.setattr(v44, "save_settings", sahte_save)
    yanitlar = iter([True, False])
    sorulan = []

    def sahte_yesno(_baslik, metin="", **_k):
        sorulan.append(metin)
        return next(yanitlar)

    monkeypatch.setattr(v44.messagebox, "askyesno", sahte_yesno)
    kopyalanan = []

    def sahte_kopyala(eski, aktif_yol):
        kopyalanan.append(str(eski))
        return {"pdf": [], "anahtar": []}

    monkeypatch.setattr(v44, "_eski_veriyi_bir_kokten_kopyala", sahte_kopyala)
    unwrap._settings.pop("aday153_migration_done", None)
    unwrap._aday153_soruldu = False
    unwrap._eski_veri_tasima_sor()
    assert len(sorulan) == 2
    assert kopyalanan == [str(kokler[0])]
    assert unwrap._settings.get("aday153_migration_done") is True
    assert saved.get("aday153_migration_done") is True
