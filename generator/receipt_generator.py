import argparse
import json
import random
import time
import urllib.error
import urllib.request

from datetime import datetime
from kafka import KafkaProducer


# Настройки Kafka
KAFKA_BOOTSTRAP_SERVERS = "localhost:9092"
KAFKA_TOPIC = "receipts-topic"

# Адрес FastAPI
API_URL = "http://127.0.0.1:8000"

# Существующие пользователь и накладная
USER_ID = 1001
INVOICE_ID = 1001
INVOICE_TYPE = 2
INVOICE_SUM = 5000.00

# Начальный номер нового чека
CHECK_ID_START = 6001

# Список товаров
PRODUCTS = [
    {"name": "Молоко 1 л", "type": "FOOD"},
    {"name": "Хлеб пшеничный", "type": "FOOD"},
    {"name": "Сыр российский", "type": "FOOD"},
    {"name": "Чай черный", "type": "FOOD"},
    {"name": "Кофе молотый", "type": "FOOD"},
    {"name": "Мыло хозяйственное", "type": "HOUSEHOLD"},
    {"name": "Шампунь", "type": "HOUSEHOLD"},
    {"name": "Блокнот", "type": "OTHER"},
    {"name": "Ручка шариковая", "type": "OTHER"},
]

PRODUCT_TYPES = {
    "FOOD": 1,
    "HOUSEHOLD": 2,
    "OTHER": 3,
}


def api_get(endpoint: str):
    """Получает данные из FastAPI."""

    url = f"{API_URL}{endpoint}"

    request = urllib.request.Request(
        url,
        headers={"Accept": "application/json"},
    )

    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return json.loads(response.read().decode("utf-8"))

    except urllib.error.URLError as error:
        raise RuntimeError(
            f"Не удалось подключиться к API: {error}"
        ) from error


def select_organization() -> dict:
    """Загружает организации и предлагает выбрать одну."""

    organizations = api_get("/api/organizations/")

    if not organizations:
        raise RuntimeError("В базе данных нет организаций.")

    print("\nДоступные организации:")
    print("-" * 50)

    for index, organization in enumerate(organizations, start=1):
        print(
            f"{index}. {organization['org_name']} "
            f"(ID: {organization['org_id']}, "
            f"{organization['legal_form']})"
        )

    print("-" * 50)

    while True:
        choice = input("Выберите номер организации: ").strip()

        try:
            selected_index = int(choice)
        except ValueError:
            print("Введите число из списка.")
            continue

        if 1 <= selected_index <= len(organizations):
            organization = organizations[selected_index - 1]

            print(
                f"\nВыбрана организация: "
                f"{organization['org_name']}"
            )

            return organization

        print("Организации с таким номером нет.")


def generate_item(item_id: int) -> dict:
    """Генерирует товарную позицию."""

    product = random.choice(PRODUCTS)

    price_kopecks = random.randint(5000, 500000)
    quantity = random.randint(1, 4)
    sum_kopecks = price_kopecks * quantity

    return {
        "Id": item_id,
        "Name": product["name"],
        "Price": round(price_kopecks / 100, 2),
        "Quantity": float(quantity),
        "Sum": round(sum_kopecks / 100, 2),
        "Type": PRODUCT_TYPES[product["type"]],
    }


def generate_receipt(check_id: int, organization: dict) -> dict:
    """Генерирует чек для выбранной организации."""

    items_count = random.randint(2, 5)

    items = [
        generate_item(check_id * 100 + index)
        for index in range(1, items_count + 1)
    ]

    check_sum = round(
        sum(item["Sum"] for item in items),
        2,
    )

    return {
        "Id": check_id,
        "User": USER_ID,
        "OrganizationId": organization["org_id"],
        "Organization": organization["org_name"],
        "LegalForm": organization["legal_form"],
        "InvoiceId": INVOICE_ID,
        "InvoiceType": INVOICE_TYPE,
        "InvoiceSum": INVOICE_SUM,
        "PaymentType": random.choice(["CASH", "CARD"]),
        "CheckSum": check_sum,
        "CreatedAt": datetime.now().astimezone().isoformat(
            timespec="seconds"
        ),
        "Items": items,
    }


def create_kafka_producer() -> KafkaProducer:
    """Создаёт Kafka Producer."""

    return KafkaProducer(
        bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS,
        key_serializer=lambda key: str(key).encode("utf-8"),
        value_serializer=lambda value: json.dumps(
            value,
            ensure_ascii=False,
        ).encode("utf-8"),
        acks="all",
        retries=5,
    )


def main():
    parser = argparse.ArgumentParser(
        description="Генератор чеков для KKT-Analytics"
    )

    parser.add_argument(
        "--count",
        type=int,
        default=5,
        help="Количество генерируемых чеков",
    )

    parser.add_argument(
        "--interval",
        type=float,
        default=1.0,
        help="Интервал между отправками чеков в секундах",
    )

    args = parser.parse_args()

    if args.count <= 0:
        parser.error("Количество чеков должно быть больше нуля.")

    if args.interval < 0:
        parser.error("Интервал не может быть отрицательным.")

    print("=" * 50)
    print("ГЕНЕРАТОР ЧЕКОВ KKT-ANALYTICS")
    print("=" * 50)

    # Получаем выбранную организацию
    organization = select_organization()

    # Подключаемся к Kafka
    producer = create_kafka_producer()

    try:
        for index in range(args.count):
            check_id = CHECK_ID_START + index

            receipt = generate_receipt(
                check_id=check_id,
                organization=organization,
            )

            future = producer.send(
                KAFKA_TOPIC,
                key=receipt["Id"],
                value=receipt,
            )

            metadata = future.get(timeout=10)

            print(f"\nЧек № {receipt['Id']} отправлен")
            print(f"Организация: {receipt['Organization']}")
            print(f"ID организации: {receipt['OrganizationId']}")
            print(f"Сумма: {receipt['CheckSum']} руб.")
            print(f"Тип оплаты: {receipt['PaymentType']}")
            print(f"Количество товаров: {len(receipt['Items'])}")
            print(f"Kafka partition: {metadata.partition}")
            print(f"Kafka offset: {metadata.offset}")

            if index < args.count - 1:
                time.sleep(args.interval)

        producer.flush()

        print("\nГенерация завершена.")
        print(f"Отправлено чеков: {args.count}")
        print(f"Организация: {organization['org_name']}")

    finally:
        producer.close()


if __name__ == "__main__":
    main()
