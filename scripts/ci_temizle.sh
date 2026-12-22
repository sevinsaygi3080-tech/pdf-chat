#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p ci-sonuclari
# Yalnız eski basetemp-* klasörlerini sil; kilit dosyasına ve loglara dokunma.
find ci-sonuclari -maxdepth 1 -type d -name 'basetemp-*' -mtime +0 -print -exec rm -rf {} +
echo "CI geçici klasör temizliği tamamlandı."
