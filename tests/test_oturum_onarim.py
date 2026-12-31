"""Oturum TOML doğrulama ve güvenli onarım testleri."""
from __future__ import annotations

import tomllib

import pdfchat_oturum_onarim as onarim
from pdfchat_oturum_veri import oturum_dosyasini_yaz


def _oturum_yaz(yol):
    return oturum_dosyasini_yaz(yol, {
        '_meta': {
            'pdf_path': '/ornek/kitap.pdf',
            'doc_id': 'pdf-ornek',
            'schema_version': 1,
            'session_revisions': {},
        },
        'session_s1': [
            {'role': 'user', 'content': 'kimliksiz'},
            {'id': 'msg-a', 'rev': 0, 'role': 'user', 'content': 'revsiz'},
            {'id': 'msg-a', 'rev': 1, 'role': 'assistant', 'content': 'tekrar'},
            {'id': 'msg-b', 'rev': 1, 'role': 'user', 'content': 'silinmis'},
        ],
        '_tombstones': {
            'session_s1': {'msg-b': 0, 'msg-yetim': 4},
            'session_bos': {'msg-eski': 3},
        },
    })


def test_oturum_dogrulama_raporlar_onarim_guvenli_duzeltir(tmp_path):
    yol = tmp_path / 'doc.toml'
    assert _oturum_yaz(yol)
    ham = yol.read_bytes()

    okundu, degisti, sorunlar = onarim.dosyayi_islem(yol, onar=False)
    assert okundu and not degisti and sorunlar
    assert yol.read_bytes() == ham

    okundu, degisti, sorunlar = onarim.dosyayi_islem(yol, onar=True)
    assert okundu and degisti and sorunlar
    yedek = tmp_path / 'doc.toml.onarim-yedek'
    assert yedek.read_bytes() == ham

    with open(yol, 'rb') as f:
        veri = tomllib.load(f)
    assert veri['_meta']['schema_version'] == 2
    mesajlar = veri['session_s1']
    assert len(mesajlar) == 3
    assert len({m['id'] for m in mesajlar}) == 3
    assert all(m['id'] and m['rev'] >= 1 for m in mesajlar)
    assert 'msg-b' not in {m['id'] for m in mesajlar}
    assert veri['_tombstones']['session_s1']['msg-b'] >= 1
    assert veri['_tombstones']['session_bos']['msg-eski'] == 3
    assert veri['_meta']['session_revisions']['session_s1'] >= 1
    assert veri['_meta']['session_revisions']['session_bos'] == 3


def test_oturum_onarim_ileri_sema_ve_bozuk_dosyayi_bicimlemez(tmp_path):
    ileri = tmp_path / 'ileri.toml'
    ileri.write_text(
        '[_meta]\nschema_version = 3\napp_version = "gelecek"\n',
        encoding='utf-8')
    once = ileri.read_bytes()
    okundu, degisti, sorunlar = onarim.dosyayi_islem(ileri, onar=True)
    assert okundu and not degisti
    assert any('ileri şema' in s for s in sorunlar)
    assert ileri.read_bytes() == once

    bozuk = tmp_path / 'bozuk.toml'
    bozuk.write_text('bozuk toml {', encoding='utf-8')
    once_b = bozuk.read_bytes()
    okundu, degisti, sorunlar = onarim.dosyayi_islem(bozuk, onar=True)
    assert not okundu and not degisti and sorunlar
    assert bozuk.read_bytes() == once_b


def test_oturum_komutu_dry_run_ve_onarim_exit_kodlari(tmp_path):
    yol = tmp_path / 'doc.toml'
    assert _oturum_yaz(yol)
    assert onarim.main(['--oturum-dogrula', '--oturum-dizini', str(tmp_path)]) == 1
    assert onarim.main(['--oturum-onar', '--oturum-dizini', str(tmp_path)]) == 0
    assert onarim.main(['--oturum-dogrula', '--oturum-dizini', str(tmp_path)]) == 0
