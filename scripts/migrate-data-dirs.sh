#!/usr/bin/env bash
# pdf-chat AppImage veri düzeni geçişi (tek yol):
#   ~/.local/share/pdf-chat/{user,system} → ~/.local/share/pdf-chat/data/{user,system}
#
# Kurallar:
#   - Best-effort: her koşulda 0 ile çıkar; başarısızlık yalnız uyarıdır,
#     uygulama açılışı asla engellenmez (AppRun "|| true" ile çağırır).
#   - Veri asla silinmez; hedef doluysa eski klasör zaman damgalı
#     yedek adına taşınır.
#   - Eski dizinler yoksa hiçbir şey yapmaz (idempotent).
base="${XDG_DATA_HOME:-${HOME:-/nonexistent}/.local/share}/pdf-chat"
[[ -d "$base/user" || -d "$base/system" ]] || exit 0
if ! mkdir -p -- "$base/data"; then
  echo "Uyarı: $base/data oluşturulamadı; veri düzeni geçişi bu koşuda atlandı." >&2
  exit 0
fi
migrate_one() { # <eski> <yeni>
  old="$1" new="$2"
  if [ ! -e "$new" ]; then
    if mv -- "$old" "$new"; then
      echo "Taşındı: $old → $new"
      return 0
    fi
  elif [ -z "$(ls -A -- "$new" 2>/dev/null)" ]; then
    if rmdir -- "$new" 2>/dev/null && mv -- "$old" "$new"; then
      echo "Taşındı: $old → $new"
      return 0
    fi
  else
    backup="$base/data/$(basename -- "$old").eski-duzen-yedegi-$(date +%Y%m%d-%H%M%S)"
    if mv -- "$old" "$backup"; then
      echo "Çakışma: eski veri korundu → $backup (etkin dizin: $new)"
      return 0
    fi
  fi
  echo "Uyarı: $old taşınamadı; olduğu gibi bırakıldı." >&2
  return 0
}
migrate_one "$base/user" "$base/data/user"
migrate_one "$base/system" "$base/data/system"
exit 0
