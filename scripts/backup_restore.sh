#!/usr/bin/env bash
set -euo pipefail

ACTION="${1:-}"
TARGET_DIR="${2:-./backups}"
CONTAINER_NAME="${POSTGRES_CONTAINER:-bigsummarizer-postgres}"
PG_USER="${POSTGRES_USER:-bigsummarizer}"
PG_DB="${POSTGRES_DB:-bigsummarizer}"

if [ "$ACTION" = "backup" ]; then
  mkdir -p "$TARGET_DIR"
  TS=$(date -u +"%Y%m%dT%H%M%SZ")
  SQL_OUT="$TARGET_DIR/bigsummarizer_${TS}.sql"
  STORAGE_OUT="$TARGET_DIR/storage_${TS}.tar.gz"

  docker exec "$CONTAINER_NAME" pg_dump -U "$PG_USER" -d "$PG_DB" > "$SQL_OUT"
  tar -czf "$STORAGE_OUT" storage/
  echo "Backup created: $SQL_OUT and $STORAGE_OUT"
elif [ "$ACTION" = "restore" ]; then
  SQL_IN="${2:?Usage: $0 restore <dump.sql> [storage.tar.gz]}"
  STORAGE_IN="${3:-}"

  docker exec -i "$CONTAINER_NAME" psql -U "$PG_USER" -d "$PG_DB" < "$SQL_IN"
  if [ -n "$STORAGE_IN" ] && [ -f "$STORAGE_IN" ]; then
    tar -xzf "$STORAGE_IN" -C .
  fi
  echo "Restore completed from $SQL_IN"
else
  echo "Usage: $0 {backup [target_dir]|restore <dump.sql> [storage.tar.gz]}"
  exit 1
fi
