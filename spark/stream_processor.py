from __future__ import annotations

import os
from pathlib import Path

import psycopg2
from psycopg2.extras import execute_values
from pyspark.sql import Column, DataFrame, SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import DoubleType, LongType, StringType, StructField, StructType

from sentiment_utils import load_alias_patterns, match_ticker, score_headline, sentiment_label

APP_DIR = Path(__file__).resolve().parent
KAFKA_BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
STARTING_OFFSETS = os.getenv("KAFKA_STARTING_OFFSETS", "earliest")
PRICES_TOPIC = os.getenv("KAFKA_PRICES_TOPIC", "stock-prices")
NEWS_TOPIC = os.getenv("KAFKA_NEWS_TOPIC", "market-news")
DLQ_TOPIC = os.getenv("KAFKA_NEWS_DLQ_TOPIC", "market-news-dlq")
ALIASES_PATH = os.getenv("ALIASES_PATH", str(APP_DIR / "contracts" / "aliases.json"))
CHECKPOINT_ROOT = os.getenv("SPARK_CHECKPOINT_ROOT", "s3a://spark-checkpoints")
BRONZE_ROOT = "s3a://bronze-raw"
SILVER_ROOT = "s3a://silver-parquet"
TRIGGER_INTERVAL = "10 seconds"

PRICE_SCHEMA = StructType(
    [
        StructField("ticker", StringType()),
        StructField("price", DoubleType()),
        StructField("volume", LongType()),
        StructField("timestamp", StringType()),
    ]
)

NEWS_SCHEMA = StructType(
    [
        StructField("url_hash", StringType()),
        StructField("headline", StringType()),
        StructField("source", StringType()),
        StructField("url", StringType()),
        StructField("published_at", StringType()),
    ]
)


def build_spark_session() -> SparkSession:
    return (
        SparkSession.builder.appName("StocXViewStreamProcessor")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.shuffle.partitions", "4")
        .config("spark.sql.parquet.outputTimestampType", "TIMESTAMP_MICROS")
        .config("spark.hadoop.fs.s3a.endpoint", os.getenv("MINIO_ENDPOINT", "http://minio:9000"))
        .config("spark.hadoop.fs.s3a.access.key", os.environ["MINIO_ROOT_USER"])
        .config("spark.hadoop.fs.s3a.secret.key", os.environ["MINIO_ROOT_PASSWORD"])
        .config("spark.hadoop.fs.s3a.path.style.access", "true")
        .config("spark.hadoop.fs.s3a.connection.ssl.enabled", "false")
        .config("spark.hadoop.fs.s3a.impl", "org.apache.hadoop.fs.s3a.S3AFileSystem")
        .config(
            "spark.hadoop.fs.s3a.aws.credentials.provider",
            "org.apache.hadoop.fs.s3a.SimpleAWSCredentialsProvider",
        )
        .getOrCreate()
    )


def pg_connect():
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "postgres"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        options="-c timezone=UTC",
    )


def pg_upsert(sql: str, rows: list[tuple]) -> None:
    if not rows:
        return
    conn = pg_connect()
    try:
        with conn, conn.cursor() as cur:
            execute_values(cur, sql, rows)
    finally:
        conn.close()


def read_topic(spark: SparkSession, topic: str) -> DataFrame:
    return (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", KAFKA_BOOTSTRAP)
        .option("subscribe", topic)
        .option("startingOffsets", STARTING_OFFSETS)
        .option("failOnDataLoss", "false")
        .load()
        .select(
            F.col("value").cast("string").alias("raw_payload"),
            F.col("timestamp").alias("kafka_ts"),
        )
    )


def with_date_partitions(df: DataFrame, ts_col: str) -> DataFrame:
    return (
        df.withColumn("year", F.date_format(F.col(ts_col), "yyyy"))
        .withColumn("month", F.date_format(F.col(ts_col), "MM"))
        .withColumn("day", F.date_format(F.col(ts_col), "dd"))
    )


def archive_raw(batch: DataFrame, folder: str) -> None:
    (
        with_date_partitions(batch.select("raw_payload", "kafka_ts"), "kafka_ts")
        .select(F.col("raw_payload").alias("value"), "year", "month", "day")
        .write.mode("append")
        .partitionBy("year", "month", "day")
        .text(f"{BRONZE_ROOT}/{folder}")
    )


def write_silver(df: DataFrame, folder: str, ts_col: str) -> None:
    (
        with_date_partitions(df, ts_col)
        .write.mode("append")
        .partitionBy("year", "month", "day")
        .parquet(f"{SILVER_ROOT}/{folder}")
    )


def process_prices(batch: DataFrame, batch_id: int) -> None:
    batch.persist()
    try:
        if batch.isEmpty():
            return
        archive_raw(batch, "stock-prices")
        prices = (
            batch.select(F.from_json("raw_payload", PRICE_SCHEMA).alias("p"))
            .select(
                F.col("p.ticker").alias("ticker"),
                F.round(F.col("p.price"), 2).alias("price"),
                F.col("p.volume").alias("volume"),
                F.to_timestamp(F.col("p.timestamp")).alias("timestamp"),
            )
            .where("ticker IS NOT NULL AND price IS NOT NULL AND volume IS NOT NULL AND timestamp IS NOT NULL")
            .dropDuplicates(["ticker", "timestamp"])
        )
        rows = [(r.ticker, r.price, r.volume, r.timestamp) for r in prices.collect()]
        if not rows:
            return
        write_silver(prices, "stock_prices", "timestamp")
        pg_upsert(
            """
            INSERT INTO stock_prices (ticker, price, volume, timestamp) VALUES %s
            ON CONFLICT (ticker, timestamp) DO UPDATE
            SET price = EXCLUDED.price, volume = EXCLUDED.volume
            """,
            rows,
        )
        print(f"[stock_prices batch {batch_id}] upserted {len(rows)} rows")
    finally:
        batch.unpersist()


def news_error_reason() -> Column:
    n = F.col("n")
    all_null = n.isNull() | (
        n.url_hash.isNull() & n.headline.isNull() & n.source.isNull() & n.url.isNull() & n.published_at.isNull()
    )
    return (
        F.when(all_null, F.lit("JSON_PARSE_ERROR"))
        .when(n.published_at.isNull() | F.to_timestamp(n.published_at).isNull(), F.lit("MISSING_TIMESTAMP"))
        .when(n.url_hash.isNull() | n.headline.isNull() | n.source.isNull() | n.url.isNull(), F.lit("SCHEMA_MISMATCH"))
    )


def process_news_quarantine(batch: DataFrame, batch_id: int) -> None:
    batch.persist()
    try:
        if batch.isEmpty():
            return
        archive_raw(batch, "market-news")
        bad = (
            batch.withColumn("n", F.from_json("raw_payload", NEWS_SCHEMA))
            .withColumn("error_reason", news_error_reason())
            .where(F.col("error_reason").isNotNull())
            .select(
                "raw_payload",
                "error_reason",
                F.date_format(F.current_timestamp(), "yyyy-MM-dd'T'HH:mm:ss'Z'").alias("failed_at"),
                "kafka_ts",
            )
        ).persist()
        count = bad.count()
        if count:
            payload = bad.select(F.to_json(F.struct("raw_payload", "error_reason", "failed_at")).alias("value"))
            (
                payload.write.format("kafka")
                .option("kafka.bootstrap.servers", KAFKA_BOOTSTRAP)
                .option("topic", DLQ_TOPIC)
                .save()
            )
            (
                with_date_partitions(bad, "kafka_ts")
                .drop("kafka_ts")
                .write.mode("append")
                .partitionBy("year", "month", "day")
                .json(f"{BRONZE_ROOT}/dlq")
            )
            print(f"[news_quarantine batch {batch_id}] routed {count} bad records to {DLQ_TOPIC}")
        bad.unpersist()
    finally:
        batch.unpersist()


def process_news(batch: DataFrame, batch_id: int) -> None:
    batch.persist()
    try:
        rows = [
            (r.url_hash, r.ticker, r.headline, r.source, r.url, r.sentiment_score, r.sentiment_label, r.published_at)
            for r in batch.collect()
        ]
        if not rows:
            return
        write_silver(batch, "news_events", "published_at")
        pg_upsert(
            """
            INSERT INTO news_events
                (url_hash, ticker, headline, source, url, sentiment_score, sentiment_label, published_at)
            VALUES %s
            ON CONFLICT (url_hash) DO UPDATE SET
                ticker = EXCLUDED.ticker,
                headline = EXCLUDED.headline,
                source = EXCLUDED.source,
                url = EXCLUDED.url,
                sentiment_score = EXCLUDED.sentiment_score,
                sentiment_label = EXCLUDED.sentiment_label,
                published_at = EXCLUDED.published_at
            """,
            rows,
        )
        print(f"[news_events batch {batch_id}] upserted {len(rows)} rows")
    finally:
        batch.unpersist()


def process_rollups(batch: DataFrame, batch_id: int) -> None:
    rows = [
        (r.ticker, r.window_start, r.window_end, float(r.avg_sentiment), int(r.article_count))
        for r in batch.collect()
    ]
    if not rows:
        return
    pg_upsert(
        """
        INSERT INTO sentiment_rollups (ticker, window_start, window_end, avg_sentiment, article_count)
        VALUES %s
        ON CONFLICT (ticker, window_start) DO UPDATE SET
            window_end = EXCLUDED.window_end,
            avg_sentiment = EXCLUDED.avg_sentiment,
            article_count = EXCLUDED.article_count
        """,
        rows,
    )
    print(f"[sentiment_rollups batch {batch_id}] upserted {len(rows)} windows")


def scored_news_stream(spark: SparkSession) -> DataFrame:
    pairs, default_ticker = load_alias_patterns(ALIASES_PATH)
    aliases = spark.sparkContext.broadcast(pairs)

    ticker_udf = F.udf(lambda text: match_ticker(text, aliases.value, default_ticker), StringType())
    score_udf = F.udf(score_headline, DoubleType())
    label_udf = F.udf(sentiment_label, StringType())

    return (
        read_topic(spark, NEWS_TOPIC)
        .withColumn("n", F.from_json("raw_payload", NEWS_SCHEMA))
        .where(news_error_reason().isNull())
        .select(
            "n.url_hash",
            "n.headline",
            "n.source",
            "n.url",
            F.to_timestamp("n.published_at").alias("published_at"),
        )
        .withWatermark("published_at", "10 minutes")
        .dropDuplicates(["url_hash"])
        .withColumn("ticker", ticker_udf("headline"))
        .withColumn("sentiment_score", score_udf("headline"))
        .withColumn("sentiment_label", label_udf("sentiment_score"))
    )


def start(df: DataFrame, name: str, handler, output_mode: str = "append"):
    return (
        df.writeStream.queryName(name)
        .outputMode(output_mode)
        .option("checkpointLocation", f"{CHECKPOINT_ROOT}/{name}/")
        .trigger(processingTime=TRIGGER_INTERVAL)
        .foreachBatch(handler)
        .start()
    )


def main() -> None:
    spark = build_spark_session()
    spark.sparkContext.setLogLevel("WARN")
    spark.sparkContext.addPyFile(str(APP_DIR / "sentiment_utils.py"))

    start(read_topic(spark, PRICES_TOPIC), "stock_prices", process_prices)
    start(read_topic(spark, NEWS_TOPIC), "news_quarantine", process_news_quarantine)
    start(scored_news_stream(spark), "news_events", process_news)

    rollups = (
        scored_news_stream(spark)
        .groupBy(F.window("published_at", "15 minutes", "5 minutes"), F.col("ticker"))
        .agg(F.avg("sentiment_score").alias("avg_sentiment"), F.count("*").alias("article_count"))
        .select(
            "ticker",
            F.col("window.start").alias("window_start"),
            F.col("window.end").alias("window_end"),
            "avg_sentiment",
            "article_count",
        )
    )
    start(rollups, "sentiment_rollups", process_rollups, output_mode="update")

    print(f"StocXView streaming started -> kafka={KAFKA_BOOTSTRAP}, checkpoints={CHECKPOINT_ROOT}")
    spark.streams.awaitAnyTermination()


if __name__ == "__main__":
    main()
