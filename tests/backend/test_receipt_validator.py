
from decimal import Decimal

import pytest

from backend.worker.receipt_validator import validate_receipt


@pytest.fixture
def valid_receipt():
    return {
        "Id": 900001,
        "User": 1001,
        "OrganizationId": 1001,
        "InvoiceId": 1001,
        "CreatedAt": "2026-12-09T10:00:00+03:00",
        "CheckSum": 150.00,
        "PaymentType": "CARD",
        "Items": [
            {
                "Id": 90000101,
                "Name": "Тестовый товар",
                "Price": 50.00,
                "Quantity": 3.0,
                "Sum": 150.00,
                "Type": 1,
            }
        ],
    }


def test_valid_receipt(valid_receipt):
    normalized, errors = validate_receipt(valid_receipt)

    assert errors == []
    assert normalized is not None
    assert normalized["check_id"] == 900001
    assert normalized["payment_type"] == "CARD"
    assert normalized["items"][0]["item_id"] == 90000101
    assert normalized["items"][0]["item_type"] == 1
    assert normalized["items"][0]["item_sum"] == Decimal("150.0")


def test_invalid_payment_type(valid_receipt):
    valid_receipt["PaymentType"] = ["CARD"]

    normalized, errors = validate_receipt(valid_receipt)

    assert normalized is None
    assert any("PaymentType" in error for error in errors)


def test_invalid_product_type(valid_receipt):
    valid_receipt["Items"][0]["Type"] = {"code": 1}

    normalized, errors = validate_receipt(valid_receipt)

    assert normalized is None
    assert any("ProductType" in error for error in errors)


def test_incorrect_item_sum(valid_receipt):
    valid_receipt["Items"][0]["Sum"] = 100.00

    normalized, errors = validate_receipt(valid_receipt)

    assert normalized is None
    assert any("Sum" in error for error in errors)


def test_missing_required_field(valid_receipt):
    del valid_receipt["InvoiceId"]

    normalized, errors = validate_receipt(valid_receipt)

    assert normalized is None
    assert any("InvoiceId" in error for error in errors)


def test_duplicate_item_ids(valid_receipt):
    duplicate_item = valid_receipt["Items"][0].copy()
    valid_receipt["Items"].append(duplicate_item)
    valid_receipt["CheckSum"] = 300.00

    normalized, errors = validate_receipt(valid_receipt)

    assert normalized is None
    assert any("повторяется" in error for error in errors)

