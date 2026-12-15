$ErrorActionPreference = 'Continue'
Set-Location (Split-Path -Parent $PSScriptRoot)

$Topics = @('stock-prices', 'market-news', 'market-news-dlq')
$Buckets = @('bronze-raw', 'silver-parquet', 'spark-checkpoints')
$Expected = [ordered]@{ stock_prices = 40; news_events = 12; sentiment_rollups = 10; daily_summaries = 5 }

function Assert-Success([string]$Step) {
    if ($LASTEXITCODE -ne 0) { throw "$Step failed with exit code $LASTEXITCODE" }
}

if (-not (Test-Path '.env')) { throw '.env not found. Copy .env.example to .env first.' }
$EnvKeys = Get-Content '.env' | Where-Object { $_ -match '^\s*[A-Z_]+=' } | ForEach-Object { ($_ -split '=', 2)[0].Trim() }
foreach ($Key in 'POSTGRES_USER', 'POSTGRES_PASSWORD', 'POSTGRES_DB', 'MINIO_ROOT_USER', 'MINIO_ROOT_PASSWORD') {
    if ($EnvKeys -notcontains $Key) { throw "$Key is missing from .env" }
}

$Started = Get-Date

Write-Host '==> Stopping Spark'
docker compose --profile stream stop spark
Assert-Success 'Stopping Spark'

Write-Host '==> Making sure PostgreSQL, MinIO and Kafka are healthy'
docker compose --profile core up -d --wait postgres minio kafka
Assert-Success 'Starting core services'

Write-Host '==> Emptying MinIO buckets'
$MinioScript = 'set -f; MC=$(command -v mc || command -v mcli); ' +
    '$MC alias set local http://localhost:9000 $MINIO_ROOT_USER $MINIO_ROOT_PASSWORD > /dev/null || exit 1; ' +
    "for b in $($Buckets -join ' '); do " +
    '$MC mb --ignore-existing local/$b > /dev/null || exit 1; ' +
    '$MC rm --recursive --force local/$b > /dev/null 2>&1; ' +
    'echo ''   -'' $b: $($MC ls --recursive local/$b | wc -l) objects; done'
docker compose --profile core exec -T minio sh -c $MinioScript
Assert-Success 'Emptying MinIO buckets'

Write-Host '==> Recreating Kafka topics'
$TopicList = $Topics -join ' '
$TopicMatch = ($Topics | ForEach-Object { "-e $_" }) -join ' '
$KafkaScript = 'K=/opt/kafka/bin/kafka-topics.sh; B=localhost:9092; ' +
    "for t in $TopicList; do `$K --bootstrap-server `$B --delete --if-exists --topic `$t || exit 1; done; " +
    "for i in `$(seq 1 30); do `$K --bootstrap-server `$B --list | grep -qx $TopicMatch || break; sleep 1; done; " +
    "for t in $TopicList; do `$K --bootstrap-server `$B --create --if-not-exists --topic `$t --partitions 1 --replication-factor 1 > /dev/null || exit 1; done; " +
    "`$K --bootstrap-server `$B --list | grep -x $TopicMatch | sed 's/^/   - /'"
docker compose --profile core exec -T kafka sh -c $KafkaScript
Assert-Success 'Recreating Kafka topics'

Write-Host '==> Truncating and re-seeding PostgreSQL'
$PsqlBase = 'psql -v ON_ERROR_STOP=1 -q -U $POSTGRES_USER -d $POSTGRES_DB'
$SeedScript = "$PsqlBase --single-transaction -c 'SET client_min_messages TO warning' -c 'TRUNCATE stock_prices, news_events, sentiment_rollups, daily_summaries RESTART IDENTITY' -f /docker-entrypoint-initdb.d/01_seed_data.sql"
docker compose --profile core exec -T postgres sh -c $SeedScript
Assert-Success 'Re-seeding PostgreSQL'

Write-Host '==> Verifying row counts'
$CountSql = ($Expected.Keys | ForEach-Object { "(SELECT count(*) FROM $_)" }) -join ', '
$Counts = docker compose --profile core exec -T postgres sh -c "$PsqlBase -tA -c 'SELECT $CountSql'"
Assert-Success 'Counting rows'

$Actual = "$Counts".Trim() -split '\|'
$Failed = $false
$Index = 0
foreach ($Table in $Expected.Keys) {
    $Count = [int]$Actual[$Index]
    $Status = if ($Count -eq $Expected[$Table]) { 'ok' } else { $Failed = $true; "expected $($Expected[$Table])" }
    Write-Host ('   {0,-18} {1,4}  {2}' -f $Table, $Count, $Status)
    $Index++
}
if ($Failed) { throw 'Row counts do not match contracts/seed_data.sql' }

Write-Host ('Demo reset complete in {0:N1} s. Start streaming with: docker compose --profile core --profile stream up -d' -f ((Get-Date) - $Started).TotalSeconds)
