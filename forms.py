"""Checking what the user typed before anything is saved.

Each function returns (cleaned values, list of problems). All the checks
run, not just the first one that fails, so the user sees every problem at once.
No Kivy here either, so these can be tested on their own.
"""
from datetime import date

from money import to_pence
from storage import HEX_COLOUR

CURRENCIES = ["£", "$", "€", "¥", "₹"]


def check_transaction(kind, amount, description, tx_date, category_id):
    errors = []
    data = {"kind": kind, "description": description.strip(), "date": tx_date.strip(),
            "category_id": category_id, "amount": None}
    try:
        date.fromisoformat(data["date"])
    except ValueError:
        errors.append("Enter the date as YYYY-MM-DD, for example 2026-12-04.")
    if not data["description"]:
        errors.append("Add a short description.")
    elif len(data["description"]) > 80:
        errors.append("Keep the description under 80 characters.")
    try:
        data["amount"] = to_pence(amount)
    except ValueError as error:
        errors.append(str(error))
    if kind not in ("income", "expense"):
        errors.append("Choose money in or money out.")
    return data, errors


def check_category(name, colour, limit_text):
    errors = []
    name = name.strip()
    if not name or len(name) > 30:
        errors.append("Category names need to be 1–30 characters.")
    if not HEX_COLOUR.match(colour or ""):
        errors.append("Pick a colour.")
    limit = 0
    if limit_text.strip():
        try:
            limit = to_pence(limit_text)
        except ValueError as error:
            errors.append(f"Limit: {error}")
    return (name, colour, limit), errors


def check_settings(app_name, currency, theme, accent, budget_text):
    errors = []
    app_name = app_name.strip()
    if not app_name or len(app_name) > 24:
        errors.append("The app name needs to be 1–24 characters.")
    if currency not in CURRENCIES:
        errors.append("Pick a currency from the list.")
    if theme not in ("dark", "light"):
        errors.append("Pick light or dark.")
    accent = (accent or "").strip()
    if not HEX_COLOUR.match(accent):
        errors.append("The accent colour should look like #3ddc97.")
    budget = None
    try:
        budget = to_pence(budget_text)
    except ValueError as error:
        errors.append(f"Budget: {error}")
    values = {"app_name": app_name, "currency": currency, "theme": theme,
              "accent": accent.lower(), "monthly_budget": str(budget)}
    return values, errors
