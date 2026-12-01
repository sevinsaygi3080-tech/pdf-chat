#!/bin/sh
# aday-108: konteyner-içi derleme döngüsü — native/ ağacındaki her .c/.cpp
# kaynağını Windows .exe'ye çevirir (hedef: dist/mingw/).
# Kullanıcı-yüzü: ./pdf-chat.sh --mingw (Docker bu betiği çalıştırır).
set -e
mkdir -p dist/mingw
sayi=0
for f in native/*.c native/*.cpp; do
  [ -f "$f" ] || continue
  ad=$(basename "$f"); ad="${ad%.*}"
  case "$f" in
    *.c)   CC=x86_64-w64-mingw32-gcc ;;
    *.cpp) CC=x86_64-w64-mingw32-g++ ;;
  esac
  echo "-- $f -> dist/mingw/$ad.exe"
  "$CC" -O2 -o "dist/mingw/$ad.exe" "$f"
  sayi=$((sayi+1))
done
echo "DERLENDI: $sayi arac"
