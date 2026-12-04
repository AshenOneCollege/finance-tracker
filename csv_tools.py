"""Reading and writing transactions as CSV files (the kind spreadsheets open)."""
import csv
import io
from datetime import date

from money import pence_to_plain, to_pence

COLUMNS = ["date", "description", "amount", "type", "category"]


def parse_csv(text):
    """Check every row of a CSV file.

    Returns (good_rows, errors). If there are any errors the caller should
    import nothing, so you never end up with half a file in your ledger.
    """
    reader = csv.DictReader(io.StringIO(text))
    headers = [h.strip().lower() for h in (reader.fieldnames or [])]
    missing = [c for c in COLUMNS if c not in headers]
    if missing:
        return [], [f"The file is missing these columns: {', '.join(missing)}."]
    reader.fieldnames = headers

    rows, errors = [], []
    for line_number, raw in enumerate(reader, start=2):  # line 1 is the header
        row = {key: (value or "").strip() for key, value in raw.items() if key}
        if not any(row.values()):
            continue  # skip blank lines

        problems = []
        try:
            date.fromisoformat(row["date"])
        except ValueError:
            problems.append(f"date '{row['date']}' should look like 2026-12-04")
        if not row["description"]:
            problems.append("description is empty")
        try:
            amount = to_pence(row["amount"])
        except ValueError as error:
            problems.append(str(error).rstrip(".").lower())
            amount = None
        kind = row["type"].lower()
        if kind not in ("income", "expense"):
            problems.append(f"type '{row['type']}' should be income or expense")

        if problems:
            errors.append(f"Line {line_number}: " + "; ".join(problems) + ".")
        else:
            rows.append({
                "date": row["date"],
                "description": row["description"][:80],
                "amount": amount,
                "kind": kind,
                "category": row["category"],
            })

    if not rows and not errors:
        errors.append("The file doesn't have any transactions in it.")
    return rows, errors


def build_csv(rows):
    """Turn database rows into CSV text that can be imported again later."""
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(COLUMNS)
    for row in rows:
        writer.writerow([
            row["date"], row["description"], pence_to_plain(row["amount"]),
            row["kind"], row["category"] or "",
        ])
    return out.getvalue()
