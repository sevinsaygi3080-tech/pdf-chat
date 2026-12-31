"""Oturum başlığı/etiketleri kaydı, birleştirme ve aramada eşleşme testleri."""
from __future__ import annotations

import io
from pathlib import Path

import pdf_chat_app_v44 as app
import pdfchat_history_search as hs
import pdfchat_oturum_meta as meta
import tomli_w
from pdfchat_oturum_veri import oturum_dosyasini_birlestir


def _toml(data: dict) -> bytes:
    buf = io.BytesIO()
    tomli_w.dump(data, buf)
    return buf.getvalue()


def _pdf(path: Path) -> Path:
    path.write_bytes(b"%PDF-1.4 test")
    return path


def test_etiket_normalize_tekrari_ve_siniri():
    assert meta.etiketleri_ayristir("Deniz, deniz; İnceleme\n  yeni  etiket ") == [
        "Deniz", "İnceleme", "yeni etiket"]
    assert meta.etiketleri_ayristir(["a", "A", "b", None, "c"]) == ["a", "b", "c"]
    cok = ", ".join(f"etiket{i}" for i in range(20))
    assert len(meta.etiketleri_ayristir(cok)) == meta.ETIKET_SINIRI
    assert meta.baslik_normalize("  " + "x" * 200) == "x" * meta.BASLIK_UZUNLUGU
    assert meta.etiketleri_ayristir(123) == []


def test_meta_guncelle_oku_temizle_sil():
    veri: dict = {}
    anahtar = "session_abc"
    meta.oturum_meta_guncelle(veri, anahtar, baslik="  Deniz  ticareti ",
                               etiketler="Tarih, deniz")
    assert meta.oturum_basligi_oku(veri, anahtar) == "Deniz ticareti"
    assert meta.oturum_etiketleri_oku(veri, anahtar) == ["Tarih", "deniz"]

    meta.oturum_meta_guncelle(veri, anahtar, baslik="")
    assert meta.oturum_basligi_oku(veri, anahtar) == ""
    assert veri["_meta"]["session_titles"][anahtar] == ""
    assert meta.oturum_etiketleri_oku(veri, anahtar) == ["Tarih", "deniz"]

    meta.oturum_meta_sil(veri, anahtar)
    assert meta.oturum_etiketleri_oku(veri, anahtar) == []
    assert veri["_meta"] == {}


def test_birlestir_temizlenen_degerleri_geri_getirmez():
    disk = {"session_titles": {"session_1": ""},
            "session_tags": {"session_1": []}}
    gelen = {"session_titles": {"session_1": "Eski başlık"},
             "session_tags": {"session_1": ["eski", "etiket"]}}
    basliklar, etiketler = meta.oturum_meta_birlestir(disk, gelen)
    assert basliklar == {"session_1": ""}
    assert etiketler == {"session_1": []}


def test_birlestir_etiket_sinirini_uygular_ve_gecersizi_atar():
    disk = {"session_tags": {"session_1": [f"d{i}" for i in range(10)]}}
    gelen = {"session_tags": {"session_1": [f"g{i}" for i in range(10)],
                             "session_2": ["silinmis"]},
             "session_titles": {"session_2": "Yok"}}
    basliklar, etiketler = meta.oturum_meta_birlestir(
        disk, gelen, {"session_1"})
    assert "session_2" not in basliklar
    assert "session_2" not in etiketler
    assert len(etiketler["session_1"]) == meta.ETIKET_SINIRI


def test_meta_birlestir_baslik_disk_etiket_birlesim():
    disk = {"session_titles": {"session_1": "Disk başlığı"},
            "session_tags": {"session_1": ["ortak", "disk"]}}
    gelen = {"session_titles": {"session_1": "Gelen başlık"},
             "session_tags": {"session_1": "gelen, ORTAK"}}
    basliklar, etiketler = meta.oturum_meta_birlestir(disk, gelen)
    assert basliklar == {"session_1": "Disk başlığı"}
    assert etiketler == {"session_1": ["ortak", "disk", "gelen"]}


def test_arama_baslik_ve_etiket_eslesmesi(tmp_path):
    f = tmp_path / "tez.pdf.toml"
    f.write_bytes(_toml({
        "session_11111111-aaaa": [
            {"role": "user", "content": "İçerikte geçmeyen bir kelime var."},
        ],
        "_meta": {
            "pdf_path": "/docs/tez.pdf", "updated_at": "2026-12-01T10:00:00",
            "session_titles": {"session_11111111-aaaa": "Deniz ticareti"},
            "session_tags": {"session_11111111-aaaa": ["liman", "İhracat"]},
        },
    }))
    baslik_m, err = hs.search_pdf_sessions_file(f, "deniz")
    assert err is None and len(baslik_m) == 1
    assert baslik_m[0].role == "oturum"
    assert baslik_m[0].session_title == "Deniz ticareti"
    assert "Başlık: Deniz ticareti" in baslik_m[0].snippet
    assert "Deniz ticareti" in baslik_m[0].label

    etiket_m, err = hs.search_pdf_sessions_file(f, "ihracat")
    assert err is None and len(etiket_m) == 1
    assert etiket_m[0].role == "oturum"
    assert etiket_m[0].session_tags == ("liman", "İhracat")
    assert "Etiket: İhracat" in etiket_m[0].snippet
    assert "#liman" in etiket_m[0].label

    icerik_m, err = hs.search_pdf_sessions_file(f, "kelime")
    assert err is None and len(icerik_m) == 1
    assert icerik_m[0].role == "user"
    assert icerik_m[0].session_title == "Deniz ticareti"


def test_meta_kaydet_sakla_sil_ve_yedek_birlestir(tmp_path, monkeypatch):
    pdf = _pdf(tmp_path / "oturum.pdf")
    sid = "20261231_120000_eeee6666"
    app.save_pdf_session(str(pdf), sid, [{"role": "user", "content": "ilk"}])
    assert app.update_pdf_session_meta(str(pdf), sid, baslik="Liman notları",
                                       etiketler="ekonomi, deniz")

    app.save_pdf_session(str(pdf), sid,
                         app.load_pdf_session(str(pdf), sid) +
                         [{"role": "assistant", "content": "ikinci"}])
    hedef = Path(app._get_pdf_session_path(str(pdf)))
    veri = app._pdf_oturum_verisini_oku(str(hedef))
    anahtar = app._session_key(sid)
    assert veri["_meta"]["session_titles"][anahtar] == "Liman notları"
    assert veri["_meta"]["session_tags"][anahtar] == ["ekonomi", "deniz"]

    # Yedekten birleştirme başlığı ve etiketleri korur; etiketleri birleştirir.
    yedek_veri = {
        "_meta": {
            "pdf_path": str(pdf),
            "session_titles": {anahtar: "Eski başlık"},
            "session_tags": {anahtar: ["deniz", "arşiv"]},
        },
        anahtar: [{"role": "user", "content": "ilk"}],
    }
    assert oturum_dosyasini_birlestir(hedef, _toml(yedek_veri))
    veri2 = app._pdf_oturum_verisini_oku(str(hedef))
    assert veri2["_meta"]["session_titles"][anahtar] == "Liman notları"
    assert veri2["_meta"]["session_tags"][anahtar] == ["ekonomi", "deniz", "arşiv"]

    assert app.delete_session_from_pdf(str(pdf), sid)
    veri3 = app._pdf_oturum_verisini_oku(str(hedef))
    assert anahtar not in veri3["_meta"].get("session_titles", {})
    assert anahtar not in veri3["_meta"].get("session_tags", {})
    assert anahtar not in veri3


def test_meta_olmayan_oturum_guncellenemez(tmp_path):
    pdf = _pdf(tmp_path / "yok.pdf")
    assert app.update_pdf_session_meta(str(pdf), "olmayan", baslik="x") is False
