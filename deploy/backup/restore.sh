#!/bin/sh
# Zaxira nusxadan tiklash (Docker'dagi `backup` xizmati ichida): restore.sh /backups/<fayl>.tar
# Baza va /storage arxivdagi holatga qaytadi. Avval hozirgi holat "-before-restore" nusxaga olinadi.
set -eu

archive="${1:?Fayl ko'rsatilmagan: restore.sh /backups/korxon-....tar}"
STORAGE_DIR=/storage
[ -f "$archive" ] || { echo "Fayl topilmadi: $archive" >&2; exit 1; }

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
tar -tf "$archive" | grep -qx 'db.dump' || { echo "Arxivda db.dump yo'q — bu Korxon zaxira nusxasi emas" >&2; exit 1; }
# Faqat db.dump va storage/ olinadi
tar -xf "$archive" -C "$work" db.dump
if tar -tf "$archive" | grep -q '^storage/'; then
    tar -xf "$archive" -C "$work" storage
fi

"$(dirname "$0")/backup.sh" before-restore

# Eski nusxani yangi kodli bazaga tiklaganda ortiqcha jadvallar qolmasin. O'chirish va tiklash
# bitta tranzaksiyada: biror qadam xato bersa, baza o'zgarmay qoladi.
cat > "$work/drop.sql" <<'SQL'
DO $$
DECLARE r record;
BEGIN
  FOR r IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' LOOP
    EXECUTE 'DROP TABLE IF EXISTS public.' || quote_ident(r.tablename) || ' CASCADE';
  END LOOP;
END $$;
SQL
pg_restore --no-owner --no-privileges -f "$work/restore.sql" "$work/db.dump"
psql -q -v ON_ERROR_STOP=1 --single-transaction -d "$PGDATABASE" -f "$work/drop.sql" -f "$work/restore.sql"

# Fayllar: papka (volume) o'zi qoladi, ichi almashtiriladi; egasi (backend foydalanuvchisi) saqlanadi
owner="$(stat -c '%u:%g' "$STORAGE_DIR")"
find "$STORAGE_DIR" -mindepth 1 -delete
if [ -d "$work/storage" ]; then
    cp -a "$work/storage/." "$STORAGE_DIR/"
    chown -R "$owner" "$STORAGE_DIR"
fi
echo "Tiklandi: $archive"
