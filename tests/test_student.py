"""Condiciones adicionales a las pruebas visibles, con servicios reales."""
from dataclasses import replace
from datetime import date
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from app.errors import PermissionError, ValidationError
from app.services import create_transaction
from app.store import SESSIONS, store
from .conftest import graphql
from .test_visible import CREATE, SERIES, transaction_input


def test_single_day_includes_boundary_and_excludes_future_movements(client: TestClient) -> None:
    payload = graphql(client, "admin-empresa-a", SERIES, {
        "accountId": "account-a-bank",
        "fromDate": "2026-11-02",
        "toDate": "2026-11-02",
    })
    assert "errors" not in payload
    series = payload["data"]["accountFinancialSeries"]
    assert series["openingBalance"] == "1500.00"
    assert series["closingBalance"] == "1400.00"
    assert series["points"] == [{
        "date": "2026-11-02", "totalIncome": "0.00",
        "totalExpense": "100.00", "net": "-100.00", "balance": "1400.00",
    }]


def test_writes_require_account_permission_and_reject_foreign_or_closed_accounts(client: TestClient) -> None:
    original = tuple(store.transactions)
    for account_id in ("account-b-private", "account-a-closed", "missing"):
        payload = graphql(client, "admin-empresa-a", CREATE, {
            "input": dict(transaction_input(), accountId=account_id),
        })
        assert payload["data"] is None
        assert payload["errors"][0]["message"] == "Cuenta no disponible"
    write_only = replace(SESSIONS["admin-empresa-a"], permissions=frozenset({"transactions.write"}))
    with pytest.raises(PermissionError, match="^Permiso insuficiente$"):
        create_transaction(store, write_only, account_id="account-a-bank",
                           transaction_date=date(2026, 11, 7), transaction_type="INCOME",
                           amount_text="10.00", idempotency_key="write-only")
    assert tuple(store.transactions) == original


def test_concurrent_retries_normalize_amount_and_keys_are_scoped_by_company(client: TestClient) -> None:
    def send(amount: str):
        return create_transaction(store, SESSIONS["admin-empresa-a"],
            account_id="account-a-bank", transaction_date=date(2026, 11, 7),
            transaction_type="income", amount_text=amount, idempotency_key="normalized")

    initial_count = len(store.transactions)
    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(send, ["100.0", "100.00"] * 8))
    assert len({result.id for result in results}) == 1
    assert all(result.amount == Decimal("100.00") for result in results)
    assert len(store.transactions) == initial_count + 1
    # Same company, another account cannot reuse this key.
    with pytest.raises(ValidationError, match="otros datos"):
        store.create_transaction(account_id="account-a-cash", transaction_date=date(2026, 11, 7),
            transaction_type="INCOME", amount=Decimal("100"), idempotency_key="normalized")
    # Another company may use the key independently.
    other = graphql(client, "admin-empresa-b", CREATE, {"input": dict(
        transaction_input(key="normalized", amount="100.00"), accountId="account-b-private")})
    assert "errors" not in other
    assert other["data"]["createTransaction"]["id"] != results[0].id
    different_key = graphql(client, "admin-empresa-a", CREATE, {"input":
        transaction_input(key="another-key", amount="100.00")})
    assert "errors" not in different_key
    assert different_key["data"]["createTransaction"]["id"] != results[0].id
    assert len(store.transactions) == initial_count + 3
