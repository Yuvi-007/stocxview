import json
import os
from typing import Any, Callable

from confluent_kafka import Producer
from dotenv import load_dotenv


load_dotenv()


def get_bootstrap_servers() -> str:
    return os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:29092")


def create_producer() -> Producer:
    return Producer(
        {
            "bootstrap.servers": get_bootstrap_servers(),
            "acks": "all",
            "enable.idempotence": True,
        }
    )


def delivery_callback(error: Any, message: Any) -> None:
    if error is not None:
        raise RuntimeError(f"Kafka delivery failed: {error}")


def publish_json(
    producer: Producer,
    topic: str,
    key: str,
    payload: dict[str, Any],
) -> None:
    producer.produce(
        topic,
        key=key.encode("utf-8"),
        value=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        on_delivery=delivery_callback,
    )
    producer.poll(0)


def flush_producer(producer: Producer) -> None:
    remaining = producer.flush(timeout=10)
    if remaining:
        raise RuntimeError(f"{remaining} Kafka message(s) could not be delivered")
