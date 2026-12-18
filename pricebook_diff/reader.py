"""Parse a bounded CSV input without guessing ambiguous monetary separators."""

import csv
import io
import re
from dataclasses import dataclass

MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 10000
MAX_FIELDS = 40
MAX_CELL = 300
ALIASES = {
    "артикул": "sku",
    "sku": "sku",
    "цена": "price",
    "цена_руб": "price",
    "price_rub": "price",
    "price": "price",
    "остаток": "stock",
    "stock": "stock",
    "вариант": "variant",
    "variant": "variant",
    "поставщик": "supplier",
    "supplier": "supplier",
}


class InputError(ValueError):
    """The input cannot be reconciled without silently losing records."""


@dataclass
class Sheet:
    keys: tuple[str, ...]
    rows: dict[tuple[str, ...], list[dict]]
    count: int


def clean(value: str) -> str:
    return " ".join(value.split())


def cents(raw: str) -> int | None:
    text = clean(raw)
    if not text or len(text) > 30:
        return None
    if re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{3})+,[0-9]{1,2}", text):
        text = text.replace(".", "")
    elif re.fullmatch(r"[0-9]{1,3}(?:,[0-9]{3})+\.[0-9]{1,2}", text):
        text = text.replace(",", "")
    if not re.fullmatch(r"(?:[0-9]+|[0-9]{1,3}(?: [0-9]{3})+)(?:[.,][0-9]{1,2})?", text):
        return None
    whole, _, fraction = text.replace(" ", "").replace(",", ".").partition(".")
    value = int(whole) * 100 + int(fraction.ljust(2, "0"))
    return value if 0 < value <= 99_999_999_999_999 else None


def units(text: str) -> int | None:
    return int(text) if re.fullmatch(r"[0-9]{1,9}", text) else None


def _header(line: str) -> tuple[str, list[str]]:
    candidates = []
    for separator in (",", ";", "\t"):
        try:
            values = next(csv.reader([line], delimiter=separator, strict=True))
        except (csv.Error, StopIteration):
            continue
        labels = [clean(v).lower() for v in values]
        names = [ALIASES.get(label, label) for label in labels]
        if {"sku", "price", "stock"} <= set(names):
            candidates.append((separator, names, max(map(len, values))))
    if len(candidates) != 1:
        raise InputError("Expected sku, price and stock with one supported separator")
    sep, columns, width = candidates[0]
    if width > MAX_CELL:
        raise InputError("Header exceeds the field limit")
    if len(columns) > MAX_FIELDS or "" in columns or len(columns) != len(set(columns)):
        raise InputError("Empty, duplicate or excessive columns")
    return sep, columns


def read_sheet(text: str) -> Sheet:
    if len(text.encode("utf-8")) > MAX_BYTES or "\0" in text:
        raise InputError("File exceeds 2 MiB or contains a NUL byte")
    stream = io.StringIO(text.removeprefix("\ufeff"), newline="")
    try:
        sep, columns = _header(stream.readline())
        keys = tuple(k for k in ("supplier", "sku", "variant") if k in columns)
        sheet = Sheet(keys, {}, 0)
        reader = csv.reader(stream, delimiter=sep, strict=True)
        for record, cells in enumerate(reader, 2):
            if not cells or len(cells) == 1 and not cells[0].strip():
                continue
            if len(cells) != len(columns):
                raise InputError(f"Record {record} has the wrong number of fields")
            if sheet.count >= MAX_ROWS or any(len(cell) > MAX_CELL for cell in cells):
                raise InputError(f"Record {record} exceeds the row or field limit")
            raw = dict(zip(columns, map(clean, cells), strict=True))
            if not all(raw[k] for k in keys):
                raise InputError(f"Record {record} has an empty identity field")
            key = tuple(raw[k] for k in keys)
            row = {
                "record": record,
                "price": raw["price"],
                "stock": raw["stock"],
                "cents": cents(raw["price"]),
                "units": units(raw["stock"]),
            }
            sheet.rows.setdefault(key, []).append(row)
            sheet.count += 1
    except csv.Error as error:
        raise InputError("Invalid CSV quoting or oversized field") from error
    if not sheet.count:
        raise InputError("At least one data record is required")
    return sheet
