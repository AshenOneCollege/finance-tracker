"""Working out the numbers for the dashboard."""
import calendar
from datetime import date

TRANSACTIONS_QUERY = """
    SELECT t.id, t.date, t.description, t.amount, t.kind, t.category_id,
           c.name AS category, c.colour, c.monthly_limit
    FROM transactions t
    LEFT JOIN categories c ON c.id = t.category_id
"""


def insight(s, fmt):
    """The one-line message under the budget bar. Returns (mood, text) or None.

    fmt is the function that turns pence into money text, e.g. £12.50.
    """
    if not s["spent"] or not s["month_percent"]:
        return None
    if s["left"] < 0:
        return "bad", f"You've gone over budget by {fmt(-s['left'])}."
    if s["month_percent"] == 100:
        return "good", f"Month finished {fmt(s['left'])} under budget. Nice."
    if s["budget_percent"] > s["month_percent"] + 10:
        return "warn", (f"You've used {s['budget_percent']}% of your budget and {s['month_percent']}% "
                        "of the month has gone. Spending is running a bit fast.")
    return "good", f"On track: {s['budget_percent']}% of your budget used, {s['month_percent']}% of the month gone."


def month_summary(conn, month, budget):
    """Everything the dashboard needs for one month (month looks like '2026-12')."""
    rows = conn.execute(
        TRANSACTIONS_QUERY + " WHERE substr(t.date, 1, 7) = ? ORDER BY t.date DESC, t.id DESC",
        (month,),
    ).fetchall()

    year, month_number = map(int, month.split("-"))
    days_in_month = calendar.monthrange(year, month_number)[1]

    income = spent = 0
    daily = [0] * days_in_month
    categories = {}

    for row in rows:
        if row["kind"] == "income":
            income += row["amount"]
            continue
        spent += row["amount"]
        daily[int(row["date"][8:10]) - 1] += row["amount"]
        name = row["category"] or "Uncategorised"
        cat = categories.setdefault(name, {
            "name": name,
            "colour": row["colour"] or "#8a8f98",
            "limit": row["monthly_limit"] or 0,
            "spent": 0,
        })
        cat["spent"] += row["amount"]

    # Show categories that have a limit even if nothing has been spent in them yet
    for cat in conn.execute("SELECT name, colour, monthly_limit FROM categories WHERE monthly_limit > 0"):
        categories.setdefault(cat["name"], {
            "name": cat["name"], "colour": cat["colour"], "limit": cat["monthly_limit"], "spent": 0,
        })

    category_list = sorted(categories.values(), key=lambda c: c["spent"], reverse=True)
    for cat in category_list:
        cat["percent"] = min(100, round(cat["spent"] / cat["limit"] * 100)) if cat["limit"] else None
        cat["over"] = bool(cat["limit"]) and cat["spent"] > cat["limit"]

    # How far through the month are we? Used to say if spending is on track.
    today = date.today()
    if (year, month_number) == (today.year, today.month):
        days_gone, highlight = today.day, today.day - 1
    elif (year, month_number) < (today.year, today.month):
        days_gone, highlight = days_in_month, None
    else:
        days_gone, highlight = 0, None

    return {
        "rows": rows,
        "recent": rows[:5],
        "income": income,
        "spent": spent,
        "net": income - spent,
        "budget": budget,
        "left": budget - spent,
        "budget_percent": min(100, round(spent / budget * 100)) if budget else 0,
        "month_percent": round(days_gone / days_in_month * 100),
        "categories": category_list,
        "daily": daily,
        "highlight": highlight,
        "biggest_day": max(range(days_in_month), key=lambda i: daily[i]) if spent else None,
    }
