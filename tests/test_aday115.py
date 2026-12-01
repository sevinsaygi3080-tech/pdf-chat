# aday-115 pinleri — varlık-politikası: derleme-zamanı hazırlığı +
# çalışma-zamanı kontrolü (kullanıcı-kuralı, 2026-11-18).
# Ders-uyumu: pin yalnız belirli dosyaları okur (repo-geneli scan yok);
# test metni kural-cümlesini içinde BARINDIRMAZ (self-exclusion dersi,
# aday-112/106) — README literal'ini dosyadan okur.
import pathlib

KOK = pathlib.Path(__file__).resolve().parents[1]


def test_aday115_kural_readme_kayitli():
    readme = (KOK / "README.md").read_text(encoding="utf-8")
    duz = " ".join(readme.split())  # satır-sarmasına dayanıklı (wrap-dersi)
    assert "## aday-115" in readme
    assert "derleme zamanında hazır olmalı" in duz
    assert "varlığı kontrol edilebilmeli" in duz
    assert "Sessiz-çökme yasaktır" in duz


def test_statik_varlik_vendor_derleme_zamani():
    src = KOK / "src"
    # vendor varlıklar repoda fiziksel olarak mevcut (derlemeye girer)
    assert (src / "zeyrek_combined.py").is_file()
    assert (src / "resources" / "tr").is_dir()
    assert (src / "resources" / "ZEYREK_LICENSE.txt").is_file()
    app = (src / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    # vendor→pip→fallback zinciri sabit
    assert "import zeyrek_combined as _bundled_zeyrek" in app
    assert "import zeyrek as _external_zeyrek" in app
    assert "ZEYREK_AVAILABLE = bool(_ZEYREK_BACKENDS)" in app


def test_model_varliklari_calisma_zamani_kontrolu():
    app = (KOK / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    models = (KOK / "src" / "pdfchat_models.py").read_text(encoding="utf-8")
    # model-check akışı + indirme-politikası + ağ-yok akışı sabit
    assert "def _run_model_check(" in app
    assert '"NLTK punkt_tab"' in app and '"SpaCy xx_sent_ud_sm"' in app
    assert '"FastEmbed ONNX"' in app
    assert "AUTO_DOWNLOAD" in app and "YEREL_SENARYO" in app
    assert "ensure_spacy" in models and "NLTK_DATA" in models
