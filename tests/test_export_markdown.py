import pdf_chat_app_v44 as app


def test_markdown_export_preserves_answer_sources_and_context_metadata():
    exported = app._chat_history_to_markdown(
        [
            {"role": "user", "content": "Soru", "sources": [99]},
            {
                "role": "assistant",
                "content": "Yanıt",
                "sources": [2, 4],
                "confidence": "yüksek",
                "model": "model-a",
                "ts": "10:30",
                "response_num": 7,
            },
        ],
        pdf_name="deneme.pdf",
        pdf_pages=12,
        session_id="session-123",
        provider="groq",
        model="model-current",
        exported_at="2026-12-01 10:00",
    )

    assert "Oturum: session\\-123" in exported
    assert "Etkin PDF (dışa aktarım anı): deneme\\.pdf" in exported
    assert "Etkin PDF sayfa sayısı: 12" in exported
    assert "groq / model\\-current" in exported
    assistant_section = exported.split("### Asistan", 1)[1]
    assert "**Aday sayfalar (kayıttaki kaynaklar):** 2, 4" in assistant_section
    assert "99" not in exported
    assert "model: model\\-a" in assistant_section
    assert "Etiket: YÜKSEK · doğrulama değil" in assistant_section
    assert "Kaynak alıntıları dışa aktarılmaz" in exported
    assert "kaynak PDF adına bağlamıyorsa bu eşleme üretilemez" in exported


def test_markdown_export_escapes_untrusted_metadata_and_source_refs():
    exported = app._chat_history_to_markdown(
        [{
            "role": "assistant",
            "content": "Yanıt",
            "sources": ["3] [tıkla](javascript:alert(1))"],
        }],
        pdf_name="rapor\n# Sahte başlık <script>",
        pdf_pages=1,
        session_id="sid\n## Sahte oturum",
        provider="groq",
        model="model",
        exported_at="şimdi\n---",
    )

    assert "\n# Sahte başlık" not in exported
    assert "\n## Sahte oturum" not in exported
    assert "<script>" not in exported
    assert "&lt;script&gt;" in exported
    assert "3\\] \\[tıkla\\]\\(javascript:alert\\(1\\)\\)" in exported
    assert "[tıkla](" not in exported


def test_markdown_export_includes_notes_and_highlights():
    exported = app._chat_history_to_markdown(
        [{"role": "user", "content": "Soru"}],
        pdf_name="deneme.pdf", pdf_pages=3, session_id="sid",
        provider="groq", model="model", exported_at="şimdi",
        notes=[{"sayfa": 2, "metin": "önemli <script>", "not": "yorum metni"},
               {"sayfa": 4, "metin": "başka vurgu", "belge": "diger.pdf"}],
    )

    assert "## Notlar ve vurgular" in exported
    assert '- S.2 — "önemli &lt;script&gt;" — yorum metni' in exported
    assert '- diger\\.pdf · S.4 — "başka vurgu"' in exported
    assert "<script>" not in exported


def test_txt_export_includes_notes_and_highlights(monkeypatch, tmp_path):
    import contextlib

    monkeypatch.setattr(app, "DATA_DIR", tmp_path)
    app._not_ekle(tmp_path, "deneme.pdf", 2, "vurgu metni", "not metni")

    class _Lock:
        def acquire(self, *args):
            return contextlib.nullcontext()

    class _Model:
        def get(self):
            return "model-x"

    class _Dummy:
        history = [{"role": "user", "content": "Soru"}]
        session_id = "sid"
        provider = "groq"
        model_var = _Model()
        active_pdf_path = "/belgeler/deneme.pdf"
        pdfs = {"/belgeler/deneme.pdf": {"name": "deneme.pdf", "pages": 3}}
        _not_kimligi = app.App._not_kimligi

        def _set_status(self, *args, **kwargs):
            pass

    yol = tmp_path / "sohbet.txt"
    monkeypatch.setattr(app, "lock_mgr", _Lock())
    monkeypatch.setattr(app.filedialog, "asksaveasfilename", lambda **kw: str(yol))
    app.App._export(_Dummy())

    text = yol.read_text(encoding="utf-8")
    assert "[SİZ]\nSoru" in text
    assert "Notlar ve vurgular" in text
    assert "[S.2] vurgu metni — not metni" in text


def test_txt_export_includes_all_pdf_notes(monkeypatch, tmp_path):
    import contextlib

    monkeypatch.setattr(app, "DATA_DIR", tmp_path)
    app._not_ekle(tmp_path, "deneme.pdf", 2, "vurgu bir", "not bir")
    app._not_ekle(tmp_path, "diger.pdf", 1, "vurgu iki", "not iki")

    class _Lock:
        def acquire(self, *args):
            return contextlib.nullcontext()

    class _Model:
        def get(self):
            return "model-x"

    class _Dummy:
        history = [{"role": "user", "content": "Soru"}]
        session_id = "sid"
        provider = "groq"
        model_var = _Model()
        active_pdf_path = "/belgeler/deneme.pdf"
        pdfs = {
            "/belgeler/deneme.pdf": {"name": "deneme.pdf", "pages": 3, "text": "bir"},
            "/belgeler/diger.pdf": {"name": "diger.pdf", "pages": 2, "text": "iki"},
        }
        _not_kimligi = app.App._not_kimligi

        def _set_status(self, *args, **kwargs):
            pass

    yol = tmp_path / "tum-notlar.txt"
    monkeypatch.setattr(app, "lock_mgr", _Lock())
    monkeypatch.setattr(app.filedialog, "asksaveasfilename", lambda **kw: str(yol))
    app.App._export(_Dummy())

    text = yol.read_text(encoding="utf-8")
    assert "[deneme.pdf · S.2] vurgu bir — not bir" in text
    assert "[diger.pdf · S.1] vurgu iki — not iki" in text


def test_txt_export_shows_document_name_when_multiple_pdfs_loaded(monkeypatch, tmp_path):
    import contextlib

    monkeypatch.setattr(app, "DATA_DIR", tmp_path)
    app._not_ekle(tmp_path, "deneme.pdf", 2, "vurgu", "not")

    class _Lock:
        def acquire(self, *args):
            return contextlib.nullcontext()

    class _Model:
        def get(self):
            return "model-x"

    class _Dummy:
        history = [{"role": "user", "content": "Soru"}]
        session_id = "sid"
        provider = "groq"
        model_var = _Model()
        active_pdf_path = "/belgeler/deneme.pdf"
        pdfs = {
            "/belgeler/deneme.pdf": {"name": "deneme.pdf", "pages": 3, "text": "bir"},
            "/belgeler/diger.pdf": {"name": "diger.pdf", "pages": 2, "text": "iki"},
        }
        _not_kimligi = app.App._not_kimligi

        def _set_status(self, *args, **kwargs):
            pass

    yol = tmp_path / "tek-not.txt"
    monkeypatch.setattr(app, "lock_mgr", _Lock())
    monkeypatch.setattr(app.filedialog, "asksaveasfilename", lambda **kw: str(yol))
    app.App._export(_Dummy())

    text = yol.read_text(encoding="utf-8")
    assert "[deneme.pdf · S.2] vurgu — not" in text
