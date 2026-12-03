#!/bin/sh
# Korxon zaxira nusxasi (Docker'dagi `backup` xizmati ichida ishlaydi).
#
#   backup.sh now       — bitta nusxa: /backups/korxon-<vaqt>.tar
#   backup.sh --daily   — har kuni BACKUP_TIME da nusxa, BACKUP_KEEP_DAYS kundan eskisini o'chiradi
#
# Arxiv: db.dump (pg_dump -Fc) + storage/ (biriktirilgan fayllar) — `make backup` bilan bir xil,
# shuning uchun lokal nusxani serverga tiklash va aksincha mumkin.
# Ulanish: PGHOST, PGUSER, PGPASSWORD, PGDATABASE (docker-compose.yml'da beriladi).
set -eu

BACKUP_DIR=/backups
STORAGE_DIR=/storage
BACKUP_TIME="${BACKUP_TIME:-03:00}"
BACKUP_KEEP_DAYS="${BACKUP_KEEP_DAYS:-14}"

log() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*"; }

# $1 — nom qo'shimchasi (masalan, before-restore). Xato bo'lsa 1 qaytaradi, chala arxiv qolmaydi.
backup_once() {
    stamp="$(date +%Y%m%d-%H%M%S)"
    target="$BACKUP_DIR/korxon-$stamp${1:+-$1}.tar"
    work="$(mktemp -d)"
    mkdir -p "$BACKUP_DIR"
    # busybox tar bitta -C ni tushunadi: storage'ni havola orqali qo'shamiz (-h — havolani ochadi)
    ln -s "$STORAGE_DIR" "$work/storage"
    if pg_dump -Fc --no-owner -f "$work/db.dump" "$PGDATABASE" &&
        tar -chf "$target.part" -C "$work" db.dump storage &&
        mv "$target.part" "$target"; then
        rm -rf "$work"
        log "Zaxira nusxa: $target ($(du -h "$target" | cut -f1))"
    else
        rm -rf "$work" "$target.part"
        log "XATO: zaxira nusxa yaratilmadi" >&2
        return 1
    fi
}

cleanup() {
    find "$BACKUP_DIR" -maxdepth 1 -name 'korxon-*.tar' -mtime "+$BACKUP_KEEP_DAYS" | while read -r old; do
        rm -f "$old" && log "Eski nusxa o'chirildi: $old"
    done
}

seconds_until() {
    now="$(date +%s)"
    next="$(date -d "$1" +%s)"  # bugun, shu soatda
    [ "$next" -le "$now" ] && next=$((next + 86400))
    echo $((next - now))
}

case "${1:-}" in
    --daily)
        [ -d "$STORAGE_DIR" ] || mkdir -p "$STORAGE_DIR"
        log "Kunlik zaxira: har kuni $BACKUP_TIME da ($(date +%Z)), $BACKUP_KEEP_DAYS kun saqlanadi"
        while true; do
            sleep "$(seconds_until "$BACKUP_TIME")"
            backup_once || true
            cleanup || true
        done
        ;;
    now | "")
        backup_once
        ;;
    *)
        backup_once "$1"  # nom qo'shimchasi bilan (restore.sh: before-restore)
        ;;
esac
