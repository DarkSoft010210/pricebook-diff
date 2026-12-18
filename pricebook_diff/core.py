"""Reconcile rows with the same supplier, stock keeping unit and variant."""

import csv
import io
from collections import Counter

from .reader import InputError, read_sheet

KINDS = ("changed", "added", "removed", "review", "unchanged", "omitted")


def _problems(rows: list[dict]) -> list[str]:
    problems = []
    if any(row["cents"] is None for row in rows):
        problems.append("invalid_price")
    if any(row["units"] is None for row in rows):
        problems.append("invalid_stock")
    if len({(row["cents"], row["units"]) for row in rows}) > 1:
        problems.append("conflict")
    return problems


def classify(before: list[dict], after: list[dict], mode: str) -> tuple[str, list[str]]:
    issues = [
        f"{side}_{reason}" for side, records in [("before", before), ("after", after)] for reason in _problems(records)
    ]
    if issues:
        return "review", issues
    if not before:
        return "added", []
    if not after:
        return ("removed" if mode == "full" else "omitted"), []
    a, b = before[0], after[0]
    flags = []
    if a["cents"] != b["cents"]:
        flags.append("price_up" if b["cents"] > a["cents"] else "price_down")
    if a["units"] != b["units"]:
        flags.append("stock")
        if b["units"] == 0:
            flags.append("sold_out")
        elif a["units"] == 0:
            flags.append("restocked")
    return ("changed" if flags else "unchanged"), flags


def compare(before: str, after: str, *, mode: str = "full") -> dict:
    """Compare two decoded CSV strings. Prices are compared in integer minor units."""
    if mode not in ("full", "patch"):
        raise InputError("Mode must be full or patch")
    sheets = []
    for name, text in (("before", before), ("after", after)):
        try:
            sheets.append(read_sheet(text))
        except InputError as error:
            raise InputError(f"{name}: {error}") from error
    a, b = sheets
    if a.keys != b.keys:
        raise InputError("Identity columns differ. Use the same supplier and variant columns on both sides")
    rows = []
    for key in dict.fromkeys([*a.rows, *b.rows]):
        left, right = a.rows.get(key, []), b.rows.get(key, [])
        kind, flags = classify(left, right, mode)
        rows.append(
            {"key": dict(zip(a.keys, key, strict=True)), "kind": kind, "flags": flags, "before": left, "after": right}
        )
    counts = Counter(row["kind"] for row in rows)
    return {
        "schema": "pricebook-diff/v1",
        "mode": mode,
        "keys": list(a.keys),
        "inputs": {"before": a.count, "after": b.count},
        "summary": {name: counts[name] for name in KINDS},
        "rows": rows,
    }


def _cell(value: str) -> str:
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value


def _fields(group: list[dict]) -> list[str]:
    numbers = " ".join(str(item["record"]) for item in group)
    values = {(item["cents"], item["units"]) for item in group}
    if len(values) != 1 or any(part is None for part in next(iter(values))):
        return [numbers, "", ""]
    amount, stock = next(iter(values))
    return [numbers, f"{amount // 100}.{amount % 100:02d}", str(stock)]


def to_csv(report: dict) -> str:
    """Return all keys. Leave ambiguous amounts blank, retaining record numbers for review."""
    output = io.StringIO(newline="")
    writer = csv.writer(output, delimiter=";", lineterminator="\n")
    writer.writerow(
        [
            *report["keys"],
            "kind",
            "flags",
            "before_records",
            "before_price",
            "before_stock",
            "after_records",
            "after_price",
            "after_stock",
        ]
    )
    for row in report["rows"]:
        writer.writerow(
            [
                *(_cell(row["key"][k]) for k in report["keys"]),
                row["kind"],
                "|".join(row["flags"]),
                *_fields(row["before"]),
                *_fields(row["after"]),
            ]
        )
    return "\ufeff" + output.getvalue()
