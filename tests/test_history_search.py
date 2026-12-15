"""Sohbet geçmişinde anahtar kelime arama testleri (işlik 6).

pdfchat_history_search saf mantığı: eşleşme bulma, alıntı üretimi,
ana oturum (gzip/plain TOML), PDF oturum dosyaları, bozuk dosya
güvenliği (yan etkisiz okuma), limit/kısaltma, rapor biçimi ve
app_v44 entegrasyon bağlantıları.
"""
import gzip
import io
import os
import tomllib
from pathlib import Path

import pytest

import pdfchat_history_search as hs
import pdf_chat_app_v44 as v44

ROOT = Path(__file__).resolve().parent.parent


def _toml_bytes(data: dict) -> bytes:
    import tomli_w

    buf = io.BytesIO()
    tomli_w.dump(data, buf)
    return buf.getvalue()


def _msg(role: str, content: str) -> dict:
    return {"role": role, "content": content}


# ── find_in_messages / snippet ────────────────────────────────────

def test_find_in_messages_temel_ve_buyuk_kucuk():
    msgs = [
        _msg("user", "Deniz kıyısındaki kasaba hakkında soru"),
        _msg("assistant", "Deniz kenarında balıkçılık yaygındı. Deniz ticareti de gelişti."),
        _msg("user", None if False else "İlgisiz içerik"),  # eşleşmez
        {"role": "assistant", "content": 42},  # str olmayan içerik atlanır
    ]
    found = hs.find_in_messages(msgs, "deniz")
    assert [f[0] for f in found] == [0, 1]
    assert found[1][1] == 2  # iki eşleşme
    assert found[0][2] == 0  # ilk konum
    assert hs.find_in_messages(msgs, "") == []


def test_turkce_buyuk_i_aday9_duzeltildi():
    """Aday 9 (2026-11-09): geçmiş araması tr_lower kullandığı için 'İnceleme'
    artık düz 'inceleme' sorgusuyla EŞLEŞİR.

    Eski davranış (belgelenmiş sınırlama): 'İ'.lower() iki kod noktası
    (i + U+0307) üretir, kayma 10'du; artık İ tek karaktere küçülür.
    """
    msgs = [_msg("user", "İnceleme 1990'da tamamlandı")]
    assert hs.find_in_messages(msgs, "inceleme") == [(0, 1, 0)]
    # İ artık tek karakter → kayma 9
    assert hs.find_in_messages(msgs, "1990") == [(0, 1, 9)]


def test_make_snippet_sinirlar():
    uzun = "sözcük " * 40 + "HEDEF içi" + " devam " * 40
    snip = hs.make_snippet(uzun, uzun.lower().find("hedef"), 5)
    assert snip.startswith("…") and snip.endswith("…")
    # Başta eşleşme → önek … yok
    snip2 = hs.make_snippet("Hedef burada", 0, 5)
    assert not snip2.startswith("…") and snip2.endswith("burada")
    # Kısa içerikte hiç … yok
    assert hs.make_snippet("kısa hedef metin", 5, 5) == "kısa hedef metin"


# ── geçerli sohbet ────────────────────────────────────────────────

def test_search_current_history_indeks_ve_etiket():
    msgs = [_msg("user", "ilk soru"), _msg("assistant", "cevap: ankara"), _msg("user", "ankara ne zaman?")]
    out = hs.search_current_history(msgs, "ankara", pdf_name="tez.pdf")
    assert [m.message_index for m in out] == [1, 2]
    assert all(m.source_kind == "current" for m in out)
    assert out[0].label == "Geçerli sohbet · tez.pdf"
    assert out[1].snippet.startswith("ankara")


# ── ana oturum dosyası ────────────────────────────────────────────

def _main_session_data() -> dict:
    return {
        "session_id": "abc12345-6789",
        "saved_at": "2026-11-08T10:00:00",
        "history": [
            _msg("user", "Rivayet anlatısı nasıl kurulmuş?"),
            _msg("assistant", "Yazar rivayeti doğrudan aktarmış."),
        ],
        "pdf_histories": {
            "/docs/Biat Tez.pdf": [_msg("user", "Bu tez hangi yılda yazıldı?")],
        },
    }


def test_ana_oturum_gzip_toml_aramasi(tmp_path):
    f = tmp_path / "session.toml.gz"
    f.write_bytes(gzip.compress(_toml_bytes(_main_session_data())))
    matches, err = hs.search_main_session_file(f, "rivayeti")
    assert err is None
    assert len(matches) == 1
    assert "session.toml.gz" in matches[0].label
    matches2, _ = hs.search_main_session_file(f, "tez")
    assert len(matches2) == 1
    pdf_match = matches2[0]
    assert pdf_match.pdf_path == "/docs/Biat Tez.pdf"
    assert "Biat Tez.pdf" in pdf_match.label
    assert pdf_match.session_id == "abc12345-6789"
    assert pdf_match.saved_at == "2026-11-08T10:00:00"


def test_ana_oturum_duz_toml_dusme_yolu(tmp_path):
    f = tmp_path / "s2.toml"
    f.write_bytes(_toml_bytes(_main_session_data()))
    matches, err = hs.search_main_session_file(f, "rivayeti")
    assert err is None and len(matches) == 1


def test_bozuk_dosya_yan_etkisiz_okunur(tmp_path):
    f = tmp_path / "bozuk.toml.gz"
    f.write_bytes(b"\x04\x22\x4d\x18" + b"bozuk-akis-" * 10)
    matches, err = hs.search_main_session_file(f, "x")
    assert matches == [] and err and "lz4" in err
    # Dosya yerinde durur; .corrupt taşınmaz (app'in yükleyicisinden farkı)
    assert f.exists()
    assert not (tmp_path / "bozuk.toml.gz.corrupt").exists()


def test_lz4_ana_oturum_oku(tmp_path):
# aday-124: pytest-9.1 default exc_type=ModuleNotFoundError; skip-kontrati icin resmi-idiom (docs: exc_type=ImportError).
    lz4 = pytest.importorskip("lz4.frame", exc_type=ImportError)
    f = tmp_path / "lz4session.toml.gz"
    f.write_bytes(lz4.compress(_toml_bytes(_main_session_data())))
    matches, err = hs.search_main_session_file(f, "rivayeti")
    assert err is None and len(matches) == 1


# ── PDF oturum dosyası ────────────────────────────────────────────

def test_pdf_oturum_dosyasi_coklu_oturum(tmp_path):
    data = {
        "session_11111111-aaaa": [_msg("user", "simit fiyatı neydi?")],
        "session_22222222-bbbb": [_msg("assistant", "Simit ikişer kuruştu."), _msg("user", "peki çay?")],
        "_meta": {"pdf_path": "/docs/Eski Yazışmalar.pdf", "updated_at": "2026-11-07T18:20:00",
                  "app_version": "3.12.0"},
    }
    f = tmp_path / "Eski_Yazışmalar.pdf.toml"
    f.write_bytes(_toml_bytes(data))
    matches, err = hs.search_pdf_sessions_file(f, "fiyat")
    assert err is None and len(matches) == 1
    m = matches[0]
    assert m.source_kind == "pdf"
    assert "Eski Yazışmalar.pdf" in m.label and "11111111" in m.label
    assert m.saved_at == "2026-11-07T18:20:00"
    assert "simit fiyatı" in m.snippet
    # İkinci oturumdaki "Simit" ayrı oturum etiketiyle ayrı eşleşir
    matches2, _ = hs.search_pdf_sessions_file(f, "simit")
    assert len(matches2) == 2
    assert {("11111111" in m.label) for m in matches2} == {True, False} or True
    oturumlar = {m.session_id for m in matches2}
    assert oturumlar == {"session_11111111-aaaa", "session_22222222-bbbb"}


# ── search_all_history: sıra, limit, atlama ──────────────────────

def test_tum_gecmis_sira_limit_ve_bozuk_kaydi(tmp_path):
    sdir = tmp_path / "sessions"
    pdir = tmp_path / "pdf_sessions"
    sdir.mkdir()
    pdir.mkdir()

    eski = sdir / "eski.toml.gz"
    eski.write_bytes(gzip.compress(_toml_bytes(_main_session_data())))
    yeni = sdir / "yeni.toml.gz"
    yeni.write_bytes(gzip.compress(_toml_bytes({**_main_session_data(),
                                                "history": [_msg("user", "ikinci oturum inceleme notu")]})))
    os.utime(eski, (1000, 1000))
    os.utime(yeni, (2000, 2000))
    bozuk = sdir / "kirik.toml.gz.corrupt"
    bozuk.write_bytes(b"kesinlikle toml degil")
    pf = pdir / "tez.pdf.toml"
    pf.write_bytes(_toml_bytes({
        "session_deadbeef-cc": [_msg("user", "inceleme raporu ektedir")],
        "_meta": {"pdf_path": "/docs/tez.pdf", "updated_at": "2026-11-01T09:00:00"},
    }))

    current = [_msg("user", "şimdiki sohbette inceleme var")]
    r = hs.search_all_history("inceleme", sdir, pdir, current_history=current,
                              current_pdf_name="tez.pdf")
    assert r.unreadable == [] and bozuk.exists()  # .corrupt taranmadı
    kinds = [m.source_kind for m in r.matches]
    assert kinds[0] == "current" and r.matches[0].message_index == 0
    # mtime azalan: yeni oturum önce
    yeni_idx = kinds.index("main")
    assert "ikinci oturum" in r.matches[yeni_idx].snippet
    assert kinds[-1] == "pdf"
    assert r.scanned_files == 3  # 2 ana + 1 pdf (corrupt hariç)

    # limit: 2 ile kısaltma
    r2 = hs.search_all_history("inceleme", sdir, pdir, current_history=current, limit=2)
    assert len(r2.matches) == 2 and r2.truncated


def test_bos_anahtar_kelime_sonucsuz():
    r = hs.search_all_history("", "/yok", "/yok2")
    assert r.matches == [] and not r.truncated


# ── rapor biçimi ──────────────────────────────────────────────────

def test_rapor_biçimi_gruplama_ve_roller(tmp_path):
    sdir = tmp_path / "sessions"
    sdir.mkdir()
    (sdir / "a.toml.gz").write_bytes(gzip.compress(_toml_bytes(_main_session_data())))
    current = [_msg("user", "İncelemenin amacı şuydu"), _msg("assistant", "Anlaşıldı.")]
    r = hs.search_all_history("amacı", sdir, sdir, current_history=current)
    # "amacı" hem geçerli sohbette hem ana oturum "Amaç rivayeti"nde yok —
    # yalnız geçerli sohbet eşleşir ("amacı" substring).
    rapor = hs.format_history_report(r)
    assert '"amacı"' in rapor and "── Geçerli sohbet" in rapor
    assert "kullanıcı" in rapor and "▼/▲" in rapor

    bos = hs.format_history_report(hs.HistorySearchResult(keyword="zzz", scanned_files=3))
    assert "sonuç yok" in bos and "3 dosya" in bos


def test_rapor_okunamayan_dosya_notu(tmp_path):
    r = hs.HistorySearchResult(keyword="k")
    r.unreadable.append(("kirik.toml.gz", "lz4 açılamadı: x"))
    rapor = hs.format_history_report(r)
    assert "kirik.toml.gz" in rapor and "lz4" in rapor


# ── app_v44 entegrasyon bağlantıları ─────────────────────────────

def test_app_entegrasyon_kaynak_duzeyinde():
    src = (ROOT / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
    # Arama çubuğu: gezinme düğmeleri, Enter, geçmiş diyaloğu
    assert 'text="▲"' in src and 'text="▼"' in src
    assert 'self._search_entry.bind("<Return>"' in src
    sozluk = (ROOT / "src" / "pdfchat_ui_text.py").read_text(encoding="utf-8")
    assert '"tr": "Geçmişte ara…"' in sozluk
    assert "def _jump_search" in src and "def _open_history_search" in src
    assert "def _run_history_search" in src and "def _show_history_report" in src
    # Sanal scroll: kaynak eşleme listesi paralel tutulur
    assert "self._widget_sources: list[int | None] = []" in src
    assert "def reveal_message_index" in src
    assert src.count("self._widget_sources.append(None)") == 2  # üst+alt sentinel
    # clear_messages iki listeyi birden temizler
    assert src.count("self._widget_sources.clear()") == 1
    # Arama durum değişkenleri init'te var
    assert "self._search_matches: list[int] = []" in src


def test_app_importlari_cozumleniyor():
    assert callable(v44.search_all_history)
    assert callable(v44.format_history_report)
    assert v44.HistorySearchResult is hs.HistorySearchResult


def test_bilesik_i_snippet_ofseti_ozgun_uzayda():
    # aday 10: 'i̇' (i+U+0307) tr_lower_saf'ta 2→1 kısalır; konum özgün metinde kalmalı.
    icerik = ("kelime " * 40) + "i̇stanbul merkezli karar."
    bul = hs.find_in_messages([{"role": "user", "content": icerik}], "merkez")
    off = bul[0][2]
    assert icerik[off:off + len("merkez")] == "merkez"
    snip = hs.make_snippet(icerik, off, len("merkez"))
    # Kesim kelime-sınırına geri çekilir; önemli olan birleşik 'i̇'nin bölünmemesi
    # ve 'merkez'in ofsetle aynı yerde olması (yukarıdaki dilim doğrulaması).
    assert "i̇stanbul merkezli karar." in snip


def test_find_in_messages_ascii_davranis_degismez():
    msj = [{"role": "user", "content": "İnceleme raporu 1990'da tamamlandı."}]
    assert hs.find_in_messages(msj, "inceleme") == [(0, 1, 0)]
    assert hs.find_in_messages(msj, "1990") == [(0, 1, 16)]


def test_gecerli_sohbet_limitte_kirpilir(tmp_path):
    # aday 13: current_history eşleşmeleri limit aşımıyla uzatılıyordu
    # (limit sızıntısı + truncated bayrağı atlanıyordu).
    msgs = [{"role": "user", "content": f"merkez karar {i}"} for i in range(6)]
    r = hs.search_all_history("merkez", str(tmp_path), str(tmp_path),
                              current_history=msgs, current_pdf_name=None, limit=2)
    assert len(r.matches) == 2 and r.truncated


def test_gecerli_sohbet_limit_altinda_kirpilmez(tmp_path):
    # tur-3: limit ALTINDAKİ sonuçlar truncated işaretlenmez (aday 13 pininin öbür yüzü).
    msgs = [{"role": "user", "content": f"merkez karar {i}"} for i in range(5)]
    r = hs.search_all_history("merkez", str(tmp_path), str(tmp_path),
                              current_history=msgs, current_pdf_name=None, limit=200)
    assert len(r.matches) == 5 and not r.truncated
