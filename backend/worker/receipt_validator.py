
from datetime import datetime
from decimal import Decimal, InvalidOperation


PRODUCT_TYPES = {
    "FOOD": 1,
    "HOUSEHOLD": 2,
    "OTHER": 3,
}

PAYMENT_TYPES = {"CASH", "CARD"}


def to_decimal(value):
    """Безопасно преобразует значение в Decimal."""
    if isinstance(value, bool) or value is None:
        return None

    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None

    if not result.is_finite():
        return None

    return result


def validate_receipt(data):
    """
    Проверяет чек и возвращает:
    (normalized_receipt, errors)

    Поддерживаемые поля товара:
    - ItemId или Id
    - ProductType или Type

    ProductType может быть FOOD, HOUSEHOLD, OTHER.
    Type может быть числом 1, 2 или 3.
    """

    errors = []

    if not isinstance(data, dict):
        return None, ["Чек должен быть объектом JSON"]

    required_fields = [
        "Id",
        "User",
        "OrganizationId",
        "InvoiceId",
        "CreatedAt",
        "CheckSum",
        "PaymentType",
        "Items",
    ]

    for field in required_fields:
        if field not in data:
            errors.append(f"Отсутствует обязательное поле {field}")

    if errors:
        return None, errors

    # Идентификатор чека
    check_id = data["Id"]

    if (
        isinstance(check_id, bool)
        or not isinstance(check_id, int)
        or check_id <= 0
    ):
        errors.append("Id: требуется положительное целое число")

    # Идентификатор пользователя
    user_id = data["User"]

    if (
        isinstance(user_id, bool)
        or not isinstance(user_id, int)
        or user_id <= 0
    ):
        errors.append("User: требуется положительное целое число")

    # Идентификатор организации
    organization_id = data["OrganizationId"]

    if (
        isinstance(organization_id, bool)
        or not isinstance(organization_id, int)
        or organization_id <= 0
    ):
        errors.append(
            "OrganizationId: требуется положительное целое число"
        )

    # Идентификатор накладной
    invoice_id = data["InvoiceId"]

    if (
        isinstance(invoice_id, bool)
        or not isinstance(invoice_id, int)
        or invoice_id <= 0
    ):
        errors.append("InvoiceId: требуется положительное целое число")

    # Дата создания чека
    created_at = data["CreatedAt"]

    if not isinstance(created_at, str):
        errors.append("CreatedAt: дата должна быть строкой")
    else:
        try:
            datetime.fromisoformat(created_at.replace("Z", "+00:00"))
        except ValueError:
            errors.append("CreatedAt: неверный формат даты")

    # Тип оплаты
    payment_type = data["PaymentType"]

    if (
        not isinstance(payment_type, str)
        or payment_type not in PAYMENT_TYPES
    ):
        errors.append(
            "PaymentType: допустимы только CASH или CARD"
        )

    # Итоговая сумма чека
    check_sum = to_decimal(data["CheckSum"])

    if check_sum is None or check_sum <= 0:
        errors.append("CheckSum: сумма должна быть положительным числом")

    # Товары
    source_items = data["Items"]
    normalized_items = []

    if not isinstance(source_items, list) or not source_items:
        errors.append("Items: должен быть непустой список")

    else:
        seen_item_ids = set()

        for index, item in enumerate(source_items):
            prefix = f"Items[{index}]"

            if not isinstance(item, dict):
                errors.append(f"{prefix}: ожидается объект")
                continue

            # Проверка обязательных полей.
            required_item_fields = [
                "Name",
                "Price",
                "Quantity",
                "Sum",
            ]

            missing = [
                field
                for field in required_item_fields
                if field not in item
            ]

            if "ItemId" not in item and "Id" not in item:
                missing.append("ItemId или Id")

            if "ProductType" not in item and "Type" not in item:
                missing.append("ProductType или Type")

            if missing:
                errors.append(
                    f"{prefix}: отсутствуют поля {', '.join(missing)}"
                )
                continue

            # Идентификатор товара: ItemId или Id.
            item_id = item.get("ItemId", item.get("Id"))

            if (
                isinstance(item_id, bool)
                or not isinstance(item_id, int)
                or item_id <= 0
            ):
                errors.append(
                    f"{prefix}.ItemId: требуется положительное целое число"
                )
                continue

            if item_id in seen_item_ids:
                errors.append(
                    f"{prefix}.ItemId: повторяется идентификатор {item_id}"
                )
                continue

            seen_item_ids.add(item_id)

            # Название товара.
            name = item["Name"]

            if not isinstance(name, str) or not name.strip():
                errors.append(
                    f"{prefix}.Name: название не должно быть пустым"
                )
                continue

            # Цена.
            price = to_decimal(item["Price"])

            if price is None or price <= 0:
                errors.append(
                    f"{prefix}.Price: цена должна быть положительным числом"
                )
                continue

            # Количество.
            quantity = to_decimal(item["Quantity"])

            if quantity is None or quantity <= 0:
                errors.append(
                    f"{prefix}.Quantity: количество должно быть "
                    "положительным числом"
                )
                continue

            # Сумма позиции.
            item_sum = to_decimal(item["Sum"])

            if item_sum is None or item_sum <= 0:
                errors.append(
                    f"{prefix}.Sum: сумма должна быть положительным числом"
                )
                continue

            # Проверка суммы позиции.
            expected_sum = price * quantity

            if expected_sum.quantize(Decimal("0.01")) != item_sum.quantize(
                Decimal("0.01")
            ):
                errors.append(
                    f"{prefix}: Sum не равна Price × Quantity"
                )
                continue

            # Категория: ProductType (строка) или Type (число).
            product_type = item.get(
                "ProductType",
                item.get("Type")
            )

            if isinstance(product_type, str):
                if product_type not in PRODUCT_TYPES:
                    errors.append(
                        f"{prefix}.ProductType: неизвестная категория "
                        f"{product_type}"
                    )
                    continue

                normalized_product_type = PRODUCT_TYPES[product_type]

            elif (
                isinstance(product_type, bool)
                or not isinstance(product_type, int)
                or product_type not in (1, 2, 3)
            ):
                errors.append(
                    f"{prefix}.ProductType: требуется FOOD, HOUSEHOLD, "
                    "OTHER или код 1, 2, 3"
                )
                continue

            else:
                normalized_product_type = product_type

            normalized_items.append({
                "item_id": item_id,
                "item_name": name.strip(),
                "item_price": price,
                "item_quantity": quantity,
                "item_sum": item_sum,
                "item_type": normalized_product_type,
            })

    # Проверка итоговой суммы чека.
    if check_sum is not None and normalized_items:
        items_total = sum(
            (item["item_sum"] for item in normalized_items),
            Decimal("0"),
        )

        if items_total.quantize(Decimal("0.01")) != check_sum.quantize(
            Decimal("0.01")
        ):
            errors.append(
                "CheckSum: итоговая сумма чека не равна сумме товаров"
            )

    if errors:
        return None, errors

    normalized_receipt = {
        "check_id": check_id,
        "user_id": user_id,
        "org_id": organization_id,
        "invoice_id": invoice_id,
        "created_at": datetime.fromisoformat(
            created_at.replace("Z", "+00:00")
        ),
        "check_sum": check_sum,
        "payment_type": payment_type,
        "items": normalized_items,
    }

    return normalized_receipt, []

