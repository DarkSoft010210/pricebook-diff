"""Generate deterministic CSV pairs and compare Python and JavaScript output byte for byte."""

import csv
import hashlib
import io
import json
import random
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pricebook_diff import compare, to_csv  # noqa: E402

JS = """
import {compare,toCSV} from './docs/diff.mjs';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
const hash=data=>createHash("sha256").update(data).digest("hex");
for(const [before,after,mode] of JSON.parse(readFileSync(0,'utf-8'))) {
  const report=compare(before,after,mode);
  console.log(hash(JSON.stringify(report)), hash(toCSV(report)));
}
"""
rng = random.Random(3017)
PRICES = [
    "1.00",
    "0,01",
    "6 300,01",
    "12.200,50",
    "12,200.50",
    "0",
    "11.111",
    "-1",
    "12 345 678.90",
    "нет",
    "12\u00a0000",
    "=1+1",
    "999999999999.99",
    "99999999999999",
    "-",
    "5,3",
    "70",
]
QUANTITIES = ["12", "0", "1", "99", "", "N/A", "-1", "01", "999999999"]
SKUS = ["0001", "TZ-1", "tz-1", "К4", "=1+1", "@item", "No;12", "1,3", '<b>"X"</b>', "01", "Пять слов\nна двух строках"]


def sheet(count):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, delimiter=rng.choice([";", ",", "\t"]), lineterminator=rng.choice(["\n", "\r\n"]))
    writer.writerow(
        rng.choice([["sku", "price_rub", "stock", "variant", "note"], ["Артикул", "Цена", "Остаток", "Вариант", "Имя"]])
    )
    for _ in range(count):
        writer.writerow(
            [
                rng.choice(SKUS),
                rng.choice(PRICES),
                rng.choice(QUANTITIES),
                rng.choice(["A", "B"]),
                rng.choice(["", "Quoted note", "Text\nacross lines", "one,two"]),
            ]
        )
    return stream.getvalue()


def sha(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def main():
    pairs = [
        (sheet(rng.randrange(1, 35)), sheet(rng.randrange(1, 35)), rng.choice(["full", "patch"])) for _ in range(250)
    ]
    output = subprocess.run(
        ["node", "--input-type=module", "-e", JS],
        cwd=ROOT,
        input=json.dumps(pairs, ensure_ascii=False),
        encoding="utf-8",
        capture_output=True,
        check=True,
    )
    total = 0
    for i, ((before, after, mode), line) in enumerate(zip(pairs, output.stdout.splitlines(), strict=True)):
        result = compare(before, after, mode=mode)
        expected = [sha(json.dumps(result, ensure_ascii=False, separators=(",", ":"))), sha(to_csv(result))]
        if expected != line.split():
            raise SystemExit(f"Implementations disagree on pair {i}")
        total += len(result["rows"])
    print(f"Matched {len(pairs)} CSV pairs, {total} keys, both JSON and CSV.")


if __name__ == "__main__":
    main()
