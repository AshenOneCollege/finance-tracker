"""Fills the app with three months of made-up transactions so there's something to look at."""
import calendar
import random
from datetime import date

EXPENSES = [
    # description, category, lowest £, highest £, roughly how many per month
    ("Meal deal", "Food", 3.50, 4.50, 10),
    ("Weekly food shop", "Food", 18, 32, 4),
    ("Takeaway", "Food", 9, 18, 2),
    ("Bus ticket", "Transport", 2, 2, 12),
    ("Train to town", "Transport", 4.20, 7.80, 2),
    ("Phone contract", "Bills", 12, 12, 1),
    ("Music subscription", "Bills", 11.99, 11.99, 1),
    ("Gym membership", "Bills", 19.99, 19.99, 1),
    ("Cinema", "Fun", 8, 13, 1),
    ("Game on sale", "Fun", 6, 25, 1),
    ("New drumsticks", "Shopping", 9, 14, 0.4),
    ("PC parts", "Shopping", 25, 70, 0.5),
    ("Clothes", "Shopping", 15, 40, 0.7),
]


def load_demo_data(conn, months=3, seed=7):
    rng = random.Random(seed)  # same seed = same "random" data every time
    categories = {row["name"]: row["id"] for row in conn.execute("SELECT id, name FROM categories")}
    today = date.today()
    rows = []

    for back in range(months):
        # Step back `back` months from this one, wrapping round the year if needed
        year, month = today.year, today.month - back
        while month < 1:
            month += 12
            year -= 1
        first = date(year, month, 1)
        # This month only goes up to today; older months use every day
        last_day = today.day if back == 0 else calendar.monthrange(year, month)[1]

        def random_day():
            return first.replace(day=rng.randint(1, last_day)).isoformat()

        for pay_day in (1, 15):
            if pay_day <= last_day:
                rows.append((first.replace(day=pay_day).isoformat(), "Wages – part-time job",
                             rng.randint(300, 360) * 100, "income", None))

        for description, category, low, high, per_month in EXPENSES:
            count = int(per_month) + (1 if rng.random() < per_month % 1 else 0)
            count = round(count * last_day / 31) if back == 0 else count
            for _ in range(count):
                pence = round(rng.uniform(low, high) * 100)
                rows.append((random_day(), description, pence, "expense", categories.get(category)))

    conn.executemany(
        "INSERT INTO transactions (date, description, amount, kind, category_id) VALUES (?, ?, ?, ?, ?)",
        rows,
    )
    conn.commit()
    return len(rows)
