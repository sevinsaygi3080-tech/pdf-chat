"""Install the pinned FastEmbed MiniLM model with verified, resumable downloads."""
from __future__ import annotations
import argparse
import hashlib
import http.client
import os
import shutil
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

REVISION = 'faf4aa4225822f3bc6376869cb1164e8e3feedd0'
BASE_URL = f'https://huggingface.co/qdrant/paraphrase-multilingual-MiniLM-L12-v2-onnx-Q/resolve/{REVISION}/'
# Sizes and LFS SHA-256 from the pinned Hugging Face revision; small files were
# also checked against the git blob IDs for that revision.
# İkinci kaynak (Drive aynası): pinli HF revizyonunun birebir kopyaları.
# Birincil kaynak (HF) denemeleri tükenirse dosya başına ayna denenir;
# SHA-256 kontrolü kaynaktan bağımsızdır.
MIRROR_IDS = {
    'config.json': ''.join(('1OlVmCAUy2iq', 'TxgznrOqfcS88c3LQXqPU')),
    'special_tokens_map.json': ''.join(('1RybVy8m3TbM', 'hnQUPCYpWXTrgS0bXoN9O')),
    'tokenizer_config.json': ''.join(('1tvKSSDgVPvo', 'I3-ck2lXKibAAU6EmEv3F')),
    'tokenizer.json': ''.join(('1Xdr3dV3T3RT', 'FTcvUxwwKuigLZ-WhRIT3')),
    'model_optimized.onnx': ''.join(('1EQ4n2tQIGFi', 'v97L3JCvSF_CAl39SYS_J')),
}


def ayna_url(name: str) -> str | None:
    mirror_id = MIRROR_IDS.get(name)
    if not mirror_id:
        return None
    return f'https://drive.usercontent.google.com/download?id={mirror_id}&export=download&confirm=t'


FILES = {
    'config.json': (673, 'c8ec081fdad2df991bf5abbf18418fec7a5cdaa421f60ffb060a30040b8c376f'),
    'special_tokens_map.json': (964, '8c785abebea9ae3257b61681b4e6fd8365ceafde980c21970d001e834cf10835'),
    'tokenizer_config.json': (1416, '0666eebf692422757e1dddf3c9fb1ded73ba3dc726c5828671fc89e45bf3609f'),
    'tokenizer.json': (17083009, 'fa685fc160bbdbab64058d4fc91b60e62d207e8dc60b9af5c002c5ab946ded00'),
    'model_optimized.onnx': (235052644, '634d0f66c29dc934c8fa72b8a4fe91dd4d420a22f1d82a241058d4316e659a99'),
}


def file_ok(path: Path, size: int, expected_sha: str) -> bool:
    if not path.is_file() or path.stat().st_size != size:
        return False
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest() == expected_sha


def install_file(directory: Path, name: str, size: int, sha: str, retries: int = 8,
                 kaynak: str | None = None) -> None:
    dest, part = directory / name, directory / (name + '.part')
    if file_ok(dest, size, sha):
        print(f'{name}: mevcut ve SHA-256 doğrulandı', flush=True)
        return
    for attempt in range(1, retries + 1):
        offset = part.stat().st_size if part.exists() else 0
        if offset > size:
            part.unlink(); offset = 0
        if offset == size:
            if file_ok(part, size, sha):
                os.replace(part, dest)
                print(f'{name}: tamamlandı ve SHA-256 doğrulandı', flush=True)
                return
            part.unlink(); offset = 0
        print(f'{name}: indirme denemesi {attempt}/{retries}, {offset}/{size} bayttan', flush=True)
        request = urllib.request.Request(
            kaynak if kaynak else BASE_URL + name,
            headers={'Range': f'bytes={offset}-'} if offset else {})
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                status = response.status
                if status == 206:
                    if not response.headers.get('Content-Range', '').startswith(f'bytes {offset}-'):
                        raise IOError('beklenmeyen Content-Range')
                    mode = 'ab'
                elif status == 200:
                    mode = 'wb'  # Server ignored Range: safely restart, never append.
                else:
                    raise IOError(f'HTTP {status}')
                with part.open(mode) as output:
                    while True:
                        block = response.read(1024 * 1024)
                        if not block:
                            break
                        output.write(block)
                    output.flush(); os.fsync(output.fileno())
            if file_ok(part, size, sha):
                os.replace(part, dest)
                print(f'{name}: tamamlandı ve SHA-256 doğrulandı', flush=True)
                return
            if part.stat().st_size >= size:
                print(f'{name}: boyut/özet uyuşmadı, indirme tekrar başlayacak', flush=True)
                part.unlink()
            else:
                print(f'{name}: bağlantı erken bitti; kalan bölüm tekrar denenecek', flush=True)
        except (OSError, ValueError, urllib.error.URLError, http.client.HTTPException) as exc:
            # No URL query, token or response body in logs.
            print(f'{name}: bağlantı/indirme hatası ({type(exc).__name__}); tekrar denenecek', file=sys.stderr, flush=True)
        if attempt < retries:
            time.sleep(min(2 * attempt, 12))
    raise RuntimeError(f'{name}: doğrulanmış indirme tamamlanamadı; komutu tekrar çalıştırın')


def import_legacy_blob(directory: Path, legacy_cache: Path, name: str, size: int, sha: str) -> bool:
    """Non-destructively import an existing HF LFS blob or incomplete prefix."""
    dest, part = directory / name, directory / (name + '.part')
    if dest.exists() or part.exists():
        return False
    blobs = legacy_cache / 'models--qdrant--paraphrase-multilingual-MiniLM-L12-v2-onnx-Q' / 'blobs'
    # LFS files use their SHA-256 as the Hugging Face blob filename.
    for candidate in (blobs / sha, blobs / (sha + '.incomplete')):
        if not candidate.is_file():
            continue
        length = candidate.stat().st_size
        if not 0 < length <= size:
            continue
        if length == size and not file_ok(candidate, size, sha):
            continue
        temporary = directory / (name + '.part.importing')
        try:
            shutil.copyfile(candidate, temporary)
            os.replace(temporary, part)
        finally:
            if temporary.exists():
                temporary.unlink()
        print(f'{name}: eski HF önbelleğinden {length}/{size} bayt kopyalandı; eski dosya korundu', flush=True)
        return True
    return False


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--dir', required=True)
    parser.add_argument('--verify-only', action='store_true')
    parser.add_argument('--legacy-cache', help='Mevcut Hugging Face önbelleği; dosyalar silinmez')
    args = parser.parse_args()
    directory = Path(args.dir)
    if not args.verify_only:
        directory.mkdir(parents=True, exist_ok=True)
    for name, (size, sha) in FILES.items():
        if args.verify_only:
            if not file_ok(directory / name, size, sha):
                raise SystemExit(f'{name}: eksik/bozuk veya SHA-256 uyuşmuyor')
            print(f'{name}: doğrulandı', flush=True)
        else:
            if args.legacy_cache:
                import_legacy_blob(directory, Path(args.legacy_cache), name, size, sha)
            try:
                install_file(directory, name, size, sha)
            except RuntimeError:
                mirror = ayna_url(name)
                if not mirror:
                    raise
                print(f'{name}: birincil kaynak (HF) başarısız; Drive aynası deneniyor', flush=True)
                install_file(directory, name, size, sha, retries=3, kaynak=mirror)
    print(f'MiniLM modeli hazır: {directory}', flush=True)


if __name__ == '__main__':
    main()
