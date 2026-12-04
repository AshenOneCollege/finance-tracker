"""Tests for the app's logic (everything except the Kivy screens).

Run them with:  python -m pytest
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from csv_tools import parse_csv  # noqa: E402
from forms import check_category, check_settings, check_transaction  # noqa: E402
from money import format_money, to_pence  # noqa: E402
from reports import insight  # noqa: E402
from storage import Ledger  # noqa: E402


@pytest.fixture
def ledger(tmp_path):
    """A fresh, empty ledger for every test."""
    return Ledger(str(tmp_path / "test.db"))


def add(ledger, **overrides):
    data, errors = check_transaction(**{"kind": "expense", "amount": "12.50", "description": "Lunch",
                                        "tx_date": "2026-12-03", "category_id": None, **overrides})
    assert not errors
    ledger.add_transaction(data)


# ----- money -----

def test_amounts_are_stored_as_pence():
    assert to_pence("12.50") == 1250
    assert to_pence("£1,200") == 120000
    assert to_pence("0.1") == 10


@pytest.mark.parametrize("bad", ["", "abc", "-5", "0", "1.234", "nan", "inf"])
def test_bad_amounts_are_rejected(bad):
    with pytest.raises(ValueError):
        to_pence(bad)


def test_money_formatting():
    assert format_money(123456) == "£1,234.56"
    assert format_money(-500, "$") == "-$5.00"


# ----- form checks -----

def test_every_problem_is_reported_at_once():
    _, errors = check_transaction("spend", "lots", "", "04/12/2026", None)
    assert len(errors) == 4


def test_category_checks():
    assert check_category("Gym", "#123abc", "")[1] == []
    assert check_category("", "red", "abc")[1]


def test_unsafe_accent_colour_is_refused():
    _, errors = check_settings("Me", "£", "dark", "red;}<script>", "100")
    assert any("accent" in e for e in errors)


# ----- the ledger -----

def test_new_ledger_has_default_categories_and_settings(ledger):
    assert len(ledger.categories()) == 6
    assert ledger.settings()["app_name"] == "Lloyds finance tracker"


def test_add_edit_delete(ledger):
    add(ledger, amount="40")
    tx = ledger.transactions("2026-12")[0]
    assert tx["amount"] == 4000
    data, _ = check_transaction("expense", "9.99", "Dinner", "2026-12-03", None)
    ledger.update_transaction(tx["id"], data)
    assert ledger.transaction(tx["id"])["description"] == "Dinner"
    ledger.delete_transaction(tx["id"])
    assert ledger.transaction(tx["id"]) is None


def test_search_and_category_filters(ledger):
    food = next(c["id"] for c in ledger.categories() if c["name"] == "Food")
    add(ledger, description="Corner shop", category_id=food)
    add(ledger, description="Bus")
    assert len(ledger.transactions("2026-12", search="corner")) == 1
    assert len(ledger.transactions("2026-12", category=str(food))) == 1
    assert len(ledger.transactions("2026-12", category="none")) == 1


def test_deleting_a_category_keeps_its_transactions(ledger):
    food = next(c["id"] for c in ledger.categories() if c["name"] == "Food")
    add(ledger, category_id=food)
    ledger.delete_category(food)
    assert ledger.transactions("2026-12")[0]["category"] is None


def test_summary_and_budget_message(ledger):
    ledger.save_settings({"monthly_budget": "10000"})  # £100
    add(ledger, amount="150", tx_date="2025-01-10")     # a finished month, over budget
    s = ledger.summary("2025-01")
    assert s["spent"] == 15000 and s["left"] == -5000
    mood, text = insight(s, format_money)
    assert mood == "bad" and "£50.00" in text


def test_category_names_are_unique_ignoring_case(ledger):
    assert ledger.category_name_taken("food")
    assert not ledger.category_name_taken("Gym")


# ----- CSV -----

def test_csv_with_a_bad_row_imports_nothing(ledger):
    text = "date,description,amount,type,category\n2026-12-01,Corner shop,10,expense,Food\n2026-13-01,Oops,x,spend,\n"
    count, errors = ledger.import_csv(text)
    assert count == 0 and "Line 3" in errors[0]
    assert ledger.transactions("2026-12") == []


def test_csv_round_trip(ledger, tmp_path):
    ledger.import_csv("date,description,amount,type,category\n2026-12-01,Shop,10.00,expense,Snacks\n")
    out = tmp_path / "out.csv"
    ledger.export_csv(str(out))
    assert "2026-12-01,Shop,10.00,expense,Snacks" in out.read_text()


def test_missing_columns_are_reported():
    _, errors = parse_csv("date,amount\n2026-12-01,5\n")
    assert "missing" in errors[0]


def test_demo_data_only_loads_once(ledger):
    assert ledger.load_demo() > 0
    assert ledger.load_demo() == 0
