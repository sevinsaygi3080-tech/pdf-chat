#!/usr/bin/env bash
# Windows EXE duman testi: Docker imajı içinde xvfb + wine ile EXE'yi açar.
# Aday-191/200 standardı: günlükte "Zeyrek hazır" ve "Sistem veri preloader
# tamamlandı" satırları görünmeli. --gui-self-test ana döngüde bekler;
# zaman aşımı (124) kabuldür, diğer sıfır dışı kodlar hatadır.
# Kullanım: bash scripts/exe_duman.sh [CIKTI_KLASORU]
# Çıktı: exe_duman.log (uygulama günlüğü), exe_stdout.log, duman-ozet.txt.
set -Eeuo pipefail
KOK="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IMAGE=${PDFCHAT_EXE_IMAGI:-pdf-chat-exe-builder:dev}
if [[ -n "${1:-}" ]]; then
  CIKTI="$1"
  mkdir -p "$CIKTI"
else
  CIKTI=$(mktemp -d "${TMPDIR:-/tmp}/pdfchat-exe-duman.XXXXXX")
fi
CIKTI=$(cd "$CIKTI" && pwd)

if docker info >/dev/null 2>&1; then
  DOCKER=(docker)
elif command -v sudo >/dev/null 2>&1 && sudo -n docker info >/dev/null 2>&1; then
  DOCKER=(sudo docker)
else
  echo 'HATA: Docker erişilemiyor; EXE dumanı için çalışan Docker gerekli.' >&2
  exit 1
fi
if ! "${DOCKER[@]}" image inspect "$IMAGE" >/dev/null 2>&1; then
  echo "HATA: $IMAGE imajı yok. Önce ./pdf-chat.sh --exe koşun." >&2
  exit 1
fi
if [[ ! -f "$KOK/dist/pdfchat_exe/pdf-chat.exe" ]]; then
  echo 'HATA: dist/pdfchat_exe/pdf-chat.exe yok. Önce ./pdf-chat.sh --exe koşun.' >&2
  exit 1
fi
for lisans in \
  "$KOK/dist/pdfchat_exe/_internal/LICENSE" \
  "$KOK/dist/pdfchat_exe/_internal/THIRD_PARTY_NOTICES.md"; do
  if [[ ! -f "$lisans" ]]; then
    echo "HATA: EXE paketinde lisans bildirimi yok: ${lisans#"$KOK"/}" >&2
    exit 1
  fi
done

# İç betik: kullanıcı uid 1000 ile wine + xvfb koşar (adey-192: prefix
# 1000 sahipli; aday-200: xvfb imajda yok, root aşamasında kurulur).
cat > "$CIKTI/duman-kullanici.sh" <<'KULLANICI'
#!/usr/bin/env bash
set -u
export HOME=/tmp
export WINEPREFIX=/opt/wineprefix
export WINEDEBUG=-all
export XDG_RUNTIME_DIR=/duman/xdg
export PDFCHAT_DATA_DIR=/duman/user
export PDFCHAT_SYSTEM_DIR=/duman/system
export PDFCHAT_AUTO_DOWNLOAD=0
timeout --kill-after=15 600 xvfb-run -a \
  wine 'Z:\proje\dist\pdfchat_exe\pdf-chat.exe' --gui-self-test \
  > /duman/exe_stdout.log 2>&1
echo "$?" > /duman/duman_rc.txt
exit 0
KULLANICI
cat > "$CIKTI/duman-kok.sh" <<'KOK_SCRIPT'
#!/usr/bin/env bash
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq >/dev/null 2>&1
apt-get install -y -qq --no-install-recommends xvfb xauth >/dev/null 2>&1
mkdir -p /duman/user /duman/system /duman/xdg
chmod 700 /duman/xdg
rm -f /duman/user/logs/pdfchat.log /duman/duman_rc.txt /duman/exe_stdout.log
chown -R 1000:1000 /duman
exec setpriv --reuid=1000 --regid=1000 --clear-groups \
  bash /duman/duman-kullanici.sh
KOK_SCRIPT
chmod 755 "$CIKTI/duman-kullanici.sh" "$CIKTI/duman-kok.sh"

echo '══ EXE duman testi başlıyor (xvfb + wine) ══'
"${DOCKER[@]}" run --rm --init --user 0:0 \
  -v "$KOK:/proje:ro" -v "$CIKTI:/duman" \
  -w /proje "$IMAGE" bash /duman/duman-kok.sh

rc=$(cat "$CIKTI/duman_rc.txt" 2>/dev/null || true)
if [[ -z "$rc" ]]; then
  echo 'HATA: EXE dumanı çıkış kodunu yazmadı (duman_rc.txt yok).' >&2
  [[ ! -f "$CIKTI/exe_stdout.log" ]] || tail -n 40 "$CIKTI/exe_stdout.log" >&2
  exit 1
fi
if [[ "$rc" != 0 && "$rc" != 124 ]]; then
  echo "HATA: EXE beklenmeyen kodla çıktı: $rc" >&2
  [[ ! -f "$CIKTI/exe_stdout.log" ]] || tail -n 40 "$CIKTI/exe_stdout.log" >&2
  exit 1
fi
if [[ ! -f "$CIKTI/user/logs/pdfchat.log" ]]; then
  echo 'HATA: uygulama günlüğü yok (user/logs/pdfchat.log).' >&2
  [[ ! -f "$CIKTI/exe_stdout.log" ]] || tail -n 40 "$CIKTI/exe_stdout.log" >&2
  exit 1
fi
cp -f "$CIKTI/user/logs/pdfchat.log" "$CIKTI/exe_duman.log"
eksik=()
for iz in "Zeyrek hazır" "Sistem veri preloader tamamlandı"; do
  grep -qF -- "$iz" "$CIKTI/exe_duman.log" || eksik+=("$iz")
done
if (( ${#eksik[@]} )); then
  echo "HATA: EXE açılış günlüğünde beklenen satır yok: ${eksik[*]}" >&2
  tail -n 40 "$CIKTI/exe_duman.log" >&2
  exit 1
fi
{
  echo 'EXE dumanı OK'
  echo "rc=$rc"
  echo "günlük=$CIKTI/exe_duman.log"
} | tee "$CIKTI/duman-ozet.txt"
