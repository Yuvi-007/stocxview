#!/usr/bin/env bash
set -euo pipefail
export MSYS_NO_PATHCONV=1

cd "$(dirname "$0")/.."

TOPICS="stock-prices market-news market-news-dlq"
BUCKETS="bronze-raw silver-parquet spark-checkpoints"
TABLES=(stock_prices news_events sentiment_rollups daily_summaries)
EXPECTED=(40 12 10 5)

if [ ! -f .env ]; then
    echo ".env not found. Copy .env.example to .env first." >&2
    exit 1
fi
for key in POSTGRES_USER POSTGRES_PASSWORD POSTGRES_DB MINIO_ROOT_USER MINIO_ROOT_PASSWORD; do
    if ! grep -q "^${key}=" .env; then
        echo "$key is missing from .env" >&2
        exit 1
    fi
done

started=$(date +%s)

echo "==> Stopping Spark"
docker compose --profile stream stop spark

echo "==> Making sure PostgreSQL, MinIO and Kafka are healthy"
docker compose --profile core up -d --wait postgres minio kafka

echo "==> Emptying MinIO buckets"
docker compose --profile core exec -T minio sh -c '
    MC=$(command -v mc || command -v mcli)
    "$MC" alias set local http://localhost:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" > /dev/null || exit 1
    for b in '"$BUCKETS"'; do
        "$MC" mb --ignore-existing "local/$b" > /dev/null || exit 1
        "$MC" rm --recursive --force "local/$b" > /dev/null 2>&1
        echo "   - $b: $("$MC" ls --recursive "local/$b" | wc -l) objects"
    done'

echo "==> Recreating Kafka topics"
docker compose --profile core exec -T kafka sh -c '
    K=/opt/kafka/bin/kafka-topics.sh
    B=localhost:9092
    MATCH=""
    for t in '"$TOPICS"'; do MATCH="$MATCH -e $t"; done
    for t in '"$TOPICS"'; do "$K" --bootstrap-server "$B" --delete --if-exists --topic "$t" || exit 1; done
    for i in $(seq 1 30); do
        "$K" --bootstrap-server "$B" --list | grep -qx $MATCH || break
        sleep 1
    done
    for t in '"$TOPICS"'; do
        "$K" --bootstrap-server "$B" --create --if-not-exists --topic "$t" --partitions 1 --replication-factor 1 > /dev/null || exit 1
    done
    "$K" --bootstrap-server "$B" --list | grep -x $MATCH | sed "s/^/   - /"'

echo "==> Truncating and re-seeding PostgreSQL"
docker compose --profile core exec -T postgres sh -c '
    psql -v ON_ERROR_STOP=1 -q -U "$POSTGRES_USER" -d "$POSTGRES_DB" --single-transaction \
        -c "SET client_min_messages TO warning" \
        -c "TRUNCATE stock_prices, news_events, sentiment_rollups, daily_summaries RESTART IDENTITY" \
        -f /docker-entrypoint-initdb.d/01_seed_data.sql'

echo "==> Verifying row counts"
select_sql="SELECT $(printf '(SELECT count(*) FROM %s), ' "${TABLES[@]}")"
select_sql="${select_sql%, }"
counts=$(docker compose --profile core exec -T postgres sh -c "psql -v ON_ERROR_STOP=1 -tA -U \"\$POSTGRES_USER\" -d \"\$POSTGRES_DB\" -c '$select_sql'")
IFS='|' read -r -a actual <<< "$(echo "$counts" | tr -d '\r')"

failed=0
for i in "${!TABLES[@]}"; do
    status="ok"
    if [ "${actual[$i]}" != "${EXPECTED[$i]}" ]; then
        status="expected ${EXPECTED[$i]}"
        failed=1
    fi
    printf '   %-18s %4s  %s\n' "${TABLES[$i]}" "${actual[$i]}" "$status"
done
if [ "$failed" -ne 0 ]; then
    echo "Row counts do not match contracts/seed_data.sql" >&2
    exit 1
fi

echo "Demo reset complete in $(( $(date +%s) - started )) s. Start streaming with: docker compose --profile core --profile stream up -d"
