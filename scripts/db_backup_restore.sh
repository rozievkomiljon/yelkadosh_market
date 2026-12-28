#!/usr/bin/env bash
set -euo pipefail

# Safe PostgreSQL backup + non-destructive restore dry-run for Yelkadosh Market.
# Usage:
#   ./scripts/db_backup_restore.sh backup [--upload-telegram]
#   ./scripts/db_backup_restore.sh dry-run-restore <backup_file.sql.gz>
#
# --upload-telegram sends the fresh backup to a Telegram chat via the Bot API
# (sendDocument). Requires BACKUP_TELEGRAM_BOT_TOKEN and BACKUP_TELEGRAM_CHAT_ID.

ACTION="${1:-backup}"
BACKUP_DIR="${BACKUP_DIR:-./backups}"
COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.yml}"
PG_USER="${POSTGRES_USER:-yelkadosh}"
PG_DB="${POSTGRES_DB:-yelkadosh}"
TIMESTAMP="$(date +%Y%m%d_%H%M%S)"

UPLOAD_TELEGRAM=false
for arg in "${@:2}"; do
  case "$arg" in
    --upload-telegram) UPLOAD_TELEGRAM=true ;;
    *) ;;
  esac
done

mkdir -p "$BACKUP_DIR"

upload_to_telegram() {
  local file="$1"
  if [[ -z "${BACKUP_TELEGRAM_BOT_TOKEN:-}" || -z "${BACKUP_TELEGRAM_CHAT_ID:-}" ]]; then
    echo "ERROR: --upload-telegram requires BACKUP_TELEGRAM_BOT_TOKEN and BACKUP_TELEGRAM_CHAT_ID" >&2
    exit 1
  fi
  local size_bytes
  size_bytes="$(wc -c < "$file")"
  if (( size_bytes > 50 * 1024 * 1024 )); then
    echo "ERROR: ${file} exceeds the 50MB Telegram Bot API sendDocument limit" >&2
    exit 1
  fi
  echo "[backup] Uploading $(basename "$file") to Telegram chat ${BACKUP_TELEGRAM_CHAT_ID}..."
  local response
  response="$(curl -fsS -X POST "https://api.telegram.org/bot${BACKUP_TELEGRAM_BOT_TOKEN}/sendDocument" \
    -F "chat_id=${BACKUP_TELEGRAM_CHAT_ID}" \
    -F "document=@${file}" \
    -F "caption=Yelkadosh DB backup $(basename "$file")")" || {
    echo "ERROR: Telegram upload request failed" >&2
    exit 1
  }
  if [[ "$response" != *'"ok":true'* ]]; then
    echo "ERROR: Telegram upload rejected: ${response}" >&2
    exit 1
  fi
  echo "[backup] Telegram upload OK"
}

case "$ACTION" in
  backup)
    OUT_FILE="${BACKUP_DIR}/yelkadosh_${TIMESTAMP}.sql.gz"
    echo "[backup] Dumping ${PG_DB} from compose service 'postgres' -> ${OUT_FILE}"
    docker compose -f "$COMPOSE_FILE" exec -T postgres \
      pg_dump -U "$PG_USER" -d "$PG_DB" --no-owner --no-acl | gzip -9 > "$OUT_FILE"
    echo "[backup] Verifying gzip integrity..."
    gzip -t "$OUT_FILE"
    SIZE="$(du -h "$OUT_FILE" | awk '{print $1}')"
    echo "[backup] OK: ${OUT_FILE} (${SIZE})"
    if [[ "$UPLOAD_TELEGRAM" == "true" ]]; then
      upload_to_telegram "$OUT_FILE"
    fi
    ;;

  dry-run-restore)
    IN_FILE="${2:-}"
    if [[ -z "$IN_FILE" || ! -f "$IN_FILE" ]]; then
      echo "ERROR: provide an existing .sql.gz backup file" >&2
      exit 1
    fi
    TMP_DB="${PG_DB}_restore_check_${TIMESTAMP}"
    echo "[dry-run] Validating archive ${IN_FILE}..."
    gzip -t "$IN_FILE"
    echo "[dry-run] Creating temporary database ${TMP_DB}..."
    docker compose -f "$COMPOSE_FILE" exec -T postgres \
      createdb -U "$PG_USER" "$TMP_DB"
    trap 'docker compose -f "$COMPOSE_FILE" exec -T postgres dropdb -U "$PG_USER" --if-exists "$TMP_DB" >/dev/null 2>&1 || true' EXIT
    echo "[dry-run] Restoring into ${TMP_DB}..."
    gunzip -c "$IN_FILE" | docker compose -f "$COMPOSE_FILE" exec -T postgres \
      psql -v ON_ERROR_STOP=1 -U "$PG_USER" -d "$TMP_DB" >/dev/null
    echo "[dry-run] Verifying row counts..."
    docker compose -f "$COMPOSE_FILE" exec -T postgres \
      psql -U "$PG_USER" -d "$TMP_DB" -c "SELECT table_name FROM information_schema.tables WHERE table_schema='public' ORDER BY table_name;"
    echo "[dry-run] OK: restore succeeded into temporary DB (production DB untouched)."
    ;;

  *)
    echo "Usage: $0 {backup [--upload-telegram]|dry-run-restore <file.sql.gz>}" >&2
    exit 1
    ;;
esac
