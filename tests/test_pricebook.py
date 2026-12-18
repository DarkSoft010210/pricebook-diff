import csv
import io
import json
from pathlib import Path

import pytest

from pricebook_diff import InputError, compare, to_csv
from pricebook_diff.cli import main
from pricebook_diff.reader import cents, read_sheet

ROOT = Path(__file__).resolve().parents[1]
LEFT = ROOT / "docs" / "before.csv"
RIGHT = ROOT / "docs" / "after.csv"
HEADER = "sku;price;stock\n"
MINI = HEADER + "ab;3;0\n"


def example(**kwargs):
    return compare(LEFT.read_text(encoding="utf-8"), RIGHT.read_text(encoding="utf-8"), **kwargs)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1", 100),
        ("01.2", 120),
        ("0,01", 1),
        ("1,012.03", 101203),
        ("1.012,03", 101203),
        ("12 345 678,9", 1234567890),
        ("6\u202f399.30", 639930),
        ("999999999999.99", 99999999999999),
        ("0", None),
        ("12.345", None),
        ("1,000", None),
        ("-1", None),
        ("NaN", None),
        ("по запросу", None),
        ("1e2", None),
        ("1.234,5678", None),
        ("1234 5", None),
        ("1 23", None),
        ("=B4", None),
        ("1000000000000", None),
        ("", None),
        ("૧", None),
    ],
)
def test_money(text, expected):
    assert cents(text) == expected


def test_example_reconciles_every_record():
    report = example()
    assert report["summary"] == {"changed": 4, "added": 1, "removed": 1, "review": 2, "unchanged": 2, "omitted": 0}
    assert report["inputs"] == {"before": 9, "after": 10}
    assert len(report["rows"]) == 10
    for side in ("before", "after"):
        assert sum(len(row[side]) for row in report["rows"]) == report["inputs"][side]
    assert report["rows"][6]["flags"] == ["after_conflict"]
    assert report["rows"][1]["flags"] == ["stock", "sold_out"]
    assert report["rows"][5]["flags"] == ["stock", "restocked"]


def test_patch_does_not_remove_missing_skus():
    report = example(mode="patch")
    assert report["summary"]["removed"] == 0
    assert report["summary"]["omitted"] == 1
    assert [r["key"]["sku"] for r in report["rows"] if r["kind"] == "omitted"] == ["F08"]
    with pytest.raises(InputError, match="Mode"):
        compare(MINI, MINI, mode="auto")


def test_match_on_every_identity_column_without_collapsing_case_or_punctuation():
    text = "supplier;sku;variant;price;stock\n" + "\n".join(
        ["A;012-345;red;2;1", "B;012-345;red;2;3", "A;012-345;Red;4;1", "A;012345;red;4;1"]
    )
    report = compare(text, text.replace("B;012-345;red;2;3", "B;012-345;red;3;3"))
    assert report["summary"]["changed"] == 1
    assert report["summary"]["unchanged"] == 3
    assert report["rows"][1]["key"] == {"supplier": "B", "sku": "012-345", "variant": "red"}
    with pytest.raises(InputError, match="Identity"):
        compare(text, MINI)


def test_same_value_repeats_keep_audit_trail():
    result = compare(MINI, HEADER + "ab;3;0\nab;3,00;0\n")
    row = result["rows"][0]
    assert row["kind"] == "unchanged" and len(row["after"]) == 2 and row["after"][1]["record"] == 3


def test_invalid_missing_item_is_held():
    result = compare(HEADER + "ab;0;no\n", "sku,stock,price\nb,0,4")
    assert result["rows"][0]["kind"] == "review"
    assert result["rows"][0]["flags"] == ["before_invalid_price", "before_invalid_stock"]


def test_multiline_quoted_values_and_records():
    left = '\ufeff"sku","stock","price","name"\r\n"A;""B",1,"1,20","First\nitem"\r\n\r\nC,2,12,test'
    right = 'артикул\tЦЕНА\tостаток\n"A;""B"\t1.20\t1\nC\t12\t3'
    report = compare(left, right)
    assert report["rows"][0]["key"]["sku"] == 'A;"B'
    assert report["rows"][1]["before"][0]["record"] == 4
    rows = list(csv.reader(io.StringIO(to_csv(report).lstrip("\ufeff")), delimiter=";"))
    assert rows[1][0] == 'A;"B' and rows[2][-1] == "3"


@pytest.mark.parametrize(
    "bad",
    [
        "",
        HEADER,
        HEADER + "a;b",
        HEADER + ";;3",
        HEADER + 'a;"10;3',
        "sku;stock;price;price_rub\nk;1;3;3",
        HEADER + "x" * 301 + ";2;1",
        "sku;stock;price;" + "z" * 301 + "\na;1;2;x",
        "sku;price;stock;\na;2;1;a",
        HEADER + "x;2;1;\0",
        "a,b,c\nx,3,1",
        "variant;sku;price;stock\n;a;1;2",
        "sku;stock;price\n" + ("1;1;1\n" * 10001),
        "sku;stock;price\n" + ("у" * 1048576),
        "supplier;price;stock;sku\n;a;2;3",
    ],
)
def test_structurally_broken_input_is_not_a_mass_removal(bad):
    with pytest.raises(InputError, match="after"):
        compare(MINI, bad)


def test_non_ascii_whitespace_is_collapsed_but_a_bom_inside_an_id_is_not_stripped():
    old = HEADER + " P\u0085\u00a0Q ;5;0\n\ufeffZ;1;2"
    new = HEADER + "P Q;5;0\nZ;1;2"
    report = compare(old, new)
    assert [row["kind"] for row in report["rows"]] == ["unchanged", "removed", "added"]


def test_csv_does_not_emit_spreadsheet_expressions_or_pick_a_conflicting_value():
    text = HEADER + "=1+1;2;0\n@id;3;2\n@id;4;2"
    rows = list(csv.reader(io.StringIO(to_csv(compare(MINI, text)).lstrip("\ufeff")), delimiter=";"))
    assert rows[2][0] == "'=1+1"
    assert rows[3][0] == "'@id" and rows[3][-3:] == ["3 4", "", ""]


def test_keys_remain_ordered_and_decimal_rounding_is_never_required():
    data = read_sheet("Поставщик,Артикул,Вариант,Цена,Остаток\nA,001,red,0.07,0\nA,001,blue,3.10,1")
    assert data.keys == ("supplier", "sku", "variant")
    assert data.rows[("A", "001", "red")][0]["cents"] == 7


def test_cli_writes_new_files_and_reports_changes(tmp_path):
    out = tmp_path / "audit.json"
    assert main([str(LEFT), str(RIGHT), "--check", "-o", str(out)]) == 1
    before = out.read_bytes()
    assert json.loads(before) == example()
    with pytest.raises(SystemExit) as failure:
        main([str(RIGHT), str(LEFT), "-o", str(out)])
    assert failure.value.code == 2 and out.read_bytes() == before
    assert main([str(LEFT), str(LEFT), "--check", "--format", "csv", "-o", str(tmp_path / "file.csv")]) == 0


def test_legacy_encoding_opt_in_and_structural_error_leaves_no_output(tmp_path):
    source = tmp_path / "legacy.csv"
    source.write_bytes("Артикул;Цена;Остаток\nД-1;50;5".encode("cp1251"))
    out = tmp_path / "output.csv"
    with pytest.raises(SystemExit) as error:
        main([str(source), str(source), "-o", str(out)])
    assert error.value.code == 2 and not out.exists()
    assert main([str(source), str(source), "--encoding", "cp1251", "--format", "csv", "-o", str(out)]) == 0
    assert "Д-1;unchanged;" in out.read_text(encoding="utf-8-sig")
