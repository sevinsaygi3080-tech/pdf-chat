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
