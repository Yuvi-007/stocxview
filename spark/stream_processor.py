from __future__ import annotations

import os
from datetime import datetime, timezone

import psycopg2
from dotenv import load_dotenv
from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import DoubleType, StringType, StructField, StructType

from sentiment_utils import score_headline

load_dotenv()


def utc_now_iso() -> str:
    """Return current time formatted as UTC ISO-8601."""
    return datetime.now(timezone.utc).isoformat()


def build_spark_session() -> SparkSession:
    """Create a SparkSession configured for UTC and isolated checkpointing."""
    app_name = os.getenv("SPARK_APP_NAME", "StocXViewStreamProcessor")
    checkpoint_root = os.getenv("SPARK_CHECKPOINT_DIR", "/tmp/stocxview-checkpoints")
    os.makedirs(checkpoint_root, exist_ok=True)

    return (
        SparkSession.builder.appName(app_name)
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.streaming.checkpointLocation", checkpoint_root)
        .getOrCreate()
    )


def get_input_schema() -> StructType:
    """Define expected streaming record fields with UTC event timestamp."""
    return StructType(
        [
            StructField("symbol", StringType(), nullable=True),
            StructField("headline", StringType(), nullable=True),
            StructField("price", DoubleType(), nullable=True),
            StructField("event_time_utc", StringType(), nullable=True),
        ]
    )


def process_batch(df, batch_id: int) -> None:
    """Score headlines in a micro-batch and attach UTC processing timestamp."""
    if df.rdd.isEmpty():
        print(f"[batch {batch_id}] empty batch at {utc_now_iso()}")
        return

    score_udf = F.udf(lambda text: float(score_headline(text)[0]), DoubleType())
    label_udf = F.udf(lambda text: str(score_headline(text)[1]), StringType())

    enriched = (
        df.withColumn("sentiment_score", score_udf(F.col("headline")))
        .withColumn("sentiment_label", label_udf(F.col("headline")))
        .withColumn("processed_at_utc", F.lit(utc_now_iso()))
    )
    rows = enriched.collect()
    print(f"[batch {batch_id}] processed {len(rows)} rows at {utc_now_iso()}")

    if os.getenv("ENABLE_POSTGRES_UPSERT", "false").strip().lower() == "true":
        upsert_rows_to_postgres(rows)


# --- PASTE THE TWO NEW FUNCTIONS RIGHT HERE (ABOVE def main()) ---

def build_kafka_stream(spark: SparkSession):
    """Read live messages from Kafka using settings from .env."""
    bootstrap = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
    topic = os.getenv("KAFKA_TOPIC_MARKET", "market-ticks")
    starting_offsets = os.getenv("KAFKA_STARTING_OFFSETS", "latest")

    raw_df = (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", bootstrap)
        .option("subscribe", topic)
        .option("startingOffsets", starting_offsets)
        .load()
    )

    return (
        raw_df.selectExpr("CAST(value AS STRING) AS json_payload")
        .select(F.from_json(F.col("json_payload"), get_input_schema()).alias("data"))
        .select("data.*")
    )


def upsert_rows_to_postgres(rows) -> None:
    """Save or update scored rows in PostgreSQL using .env credentials."""
    if not rows:
        return

    conn = psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "postgres"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        dbname=os.getenv("POSTGRES_DB", "stocxview"),
        user=os.getenv("POSTGRES_USER", "postgres"),
        password=os.getenv("POSTGRES_PASSWORD", ""),
    )
    sql = """
        INSERT INTO stream_sentiment (
            symbol, headline, price, event_time_utc, sentiment_score, sentiment_label, processed_at_utc
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (symbol, event_time_utc)
        DO UPDATE SET
            headline = EXCLUDED.headline,
            price = EXCLUDED.price,
            sentiment_score = EXCLUDED.sentiment_score,
            sentiment_label = EXCLUDED.sentiment_label,
            processed_at_utc = EXCLUDED.processed_at_utc;
    """
    payload = [
        (
            r["symbol"],
            r["headline"],
            r["price"],
            r["event_time_utc"],
            r["sentiment_score"],
            r["sentiment_label"],
            r["processed_at_utc"],
        )
        for r in rows
    ]
    with conn:
        with conn.cursor() as cur:
            cur.executemany(sql, payload)
    conn.close()


def main() -> None:
    stream_mode = os.getenv("STREAM_MODE", "rate").strip().lower()
    kafka_bootstrap = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "")
    pg_host = os.getenv("POSTGRES_HOST", "localhost")
    pg_port = os.getenv("POSTGRES_PORT", "5432")
    _ = (kafka_bootstrap, pg_host, pg_port)

    spark = build_spark_session()
    spark.sparkContext.setLogLevel("WARN")

    schema = get_input_schema()
    sample_rows = [
        ("RELIANCE", "Strong profit and bullish rally", 2950.0, utc_now_iso()),
        ("TCS", "Sharp drop after weak guidance", 3810.5, utc_now_iso()),
    ]
    sample_df = spark.createDataFrame(sample_rows, schema=schema)
    process_batch(sample_df, batch_id=0)

    if stream_mode == "sample":
        spark.stop()
        return

    if stream_mode == "kafka":
        source_df = build_kafka_stream(spark)
        checkpoint_subdir = "kafka_stream"
    else:
        source_df = (
            spark.readStream.format("rate")
            .option("rowsPerSecond", int(os.getenv("SPARK_RATE_ROWS_PER_SEC", "1")))
            .load()
            .select(
                F.lit("NIFTY").alias("symbol"),
                F.lit("Market steady with strong growth").alias("headline"),
                F.lit(24000.0).alias("price"),
                F.date_format(F.col("timestamp"), "yyyy-MM-dd'T'HH:mm:ss.SSS'Z'").alias("event_time_utc"),
            )
        )
        checkpoint_subdir = "rate_stream"

    checkpoint_path = os.path.join(
        os.getenv("SPARK_CHECKPOINT_DIR", "/tmp/stocxview-checkpoints"),
        checkpoint_subdir,
    )

    query = (
        source_df.writeStream.outputMode("update")
        .option("checkpointLocation", checkpoint_path)
        .foreachBatch(process_batch)
        .start()
    )
    query.awaitTermination(timeout=5)
    query.stop()
    spark.stop()



if __name__ == "__main__":
    main()