import json
import logging
import signal
import time

from kafka import KafkaConsumer
from kafka.structs import TopicPartition, OffsetAndMetadata
from sqlalchemy import text

from backend.api.database import SessionLocal
from backend.worker.receipt_validator import validate_receipt

KAFKA_BOOTSTRAP_SERVERS = "localhost:9092"
KAFKA_TOPIC = "receipts-topic"
KAFKA_GROUP_ID = "kkt-receipt-validator"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)

logger = logging.getLogger("receipt-consumer")

running = True

def stop_consumer(signum, frame):
    global running
    running = False
    logger.info("Получен сигнал остановки")

def save_invalid_receipt(raw_data, errors):
    """Сохраняет чек, который не прошёл проверку."""

    with SessionLocal() as db:
        db.execute(
            text("""
                INSERT INTO invalid_receipts (raw_data, errors)
                VALUES (
                    CAST(:raw_data AS JSONB),
                    CAST(:errors AS JSONB)
                )
            """),
            {
                "raw_data": json.dumps(raw_data, ensure_ascii=False),
                "errors": json.dumps(errors, ensure_ascii=False),
            },
        )
        db.commit()

def save_valid_receipt(receipt):
    """Сохраняет чек и его товары одной транзакцией."""

    with SessionLocal() as db:
        # Проверяем, не сохранён ли этот чек ранее.
        existing = db.execute(
            text("""
                SELECT 1
                FROM checks
                WHERE check_id = :check_id
            """),
            {"check_id": receipt["check_id"]},
        ).first()

        if existing:
            logger.warning(
                "Чек %s уже существует. Повторная запись пропущена.",
                receipt["check_id"],
            )
            return "duplicate"

        db.execute(
            text("""
                INSERT INTO checks (
                    check_id,
                    created_at,
                    check_sum,
                    user_id,
                    org_id,
                    invoice_id,
                    payment_type
                )
                VALUES (
                    :check_id,
                    :created_at,
                    :check_sum,
                    :user_id,
                    :org_id,
                    :invoice_id,
                    :payment_type
                )
            """),
            {
                key: receipt[key]
                for key in [
                    "check_id", "created_at", "check_sum",
                    "user_id", "org_id", "invoice_id",
                    "payment_type",
                ]
            },
        )

        for item in receipt["items"]:
            db.execute(
                text("""
                    INSERT INTO items (
                        item_id,
                        item_name,
                        item_price,
                        item_type,
                        item_quantity,
                        item_sum,
                        check_id
                    )
                    VALUES (
                        :item_id,
                        :item_name,
                        :item_price,
                        :item_type,
                        :item_quantity,
                        :item_sum,
                        :check_id
                    )
                """),
                {
                    **item,
                    "check_id": receipt["check_id"],
                },
            )

        db.commit()

    return "saved"

def process_message(message):
    """Проверяет JSON и сохраняет результат в PostgreSQL."""

    try:
        raw_text = message.value.decode("utf-8")
        raw_data = json.loads(raw_text)

    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        logger.error(
            "Получено некорректное JSON-сообщение: %s",
            error
        )

        save_invalid_receipt(
            message.value.decode("utf-8", errors="replace"),
            ["Некорректный JSON: " + str(error)]
        )

        return "invalid"

    receipt, errors = validate_receipt(raw_data)

    if errors:
        save_invalid_receipt(raw_data, errors)

        logger.warning(
            "Чек отклонён. Ошибки: %s",
            "; ".join(errors)
        )

        return "invalid"

    return save_valid_receipt(receipt)
def main():
    global running

    signal.signal(signal.SIGINT, stop_consumer)
    signal.signal(signal.SIGTERM, stop_consumer)

    consumer = KafkaConsumer(
        KAFKA_TOPIC,
        bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS,
        group_id=KAFKA_GROUP_ID,
        auto_offset_reset="earliest",
        enable_auto_commit=False,
        consumer_timeout_ms=1000,
    )

    logger.info("Приёмник запущен")
    logger.info("Kafka: %s", KAFKA_BOOTSTRAP_SERVERS)
    logger.info("Топик: %s", KAFKA_TOPIC)
    logger.info("Группа: %s", KAFKA_GROUP_ID)

    saved = 0
    invalid = 0
    duplicates = 0

    try:
        while running:
            records = consumer.poll(timeout_ms=1000)

            for partition, messages in records.items():
                for message in messages:
                    try:
                        result = process_message(message)

                        if result == "saved":
                            saved += 1
                        elif result == "invalid":
                            invalid += 1
                        elif result == "duplicate":
                            duplicates += 1

                        # Фиксируем offset только после успешной
                        # обработки и сохранения результата.
                        consumer.commit({
                            TopicPartition(message.topic, message.partition):
                                OffsetAndMetadata(message.offset + 1, "")
                        })

                    except Exception:
                        logger.exception(
                            "Ошибка обработки сообщения "
                            "partition=%s offset=%s. "
                            "Offset не подтверждён.",
                            message.partition,
                            message.offset,
                        )
                        running = False
                        break

                if not running:
                    break

    finally:
        consumer.close()

        logger.info("Приёмник остановлен")
        logger.info("Новых корректных чеков: %s", saved)
        logger.info("Некорректных чеков: %s", invalid)
        logger.info("Повторных чеков: %s", duplicates)

if __name__ == "__main__":
    main()