# Pricebook Diff

**[Сверить два CSV](https://darksoft010210.github.io/pricebook-diff/) · [Open in English](https://darksoft010210.github.io/pricebook-diff/?lang=en) · [Download](https://github.com/DarkSoft010210/pricebook-diff/releases/latest)**

Поставщик прислал новый прайс. Какие цены выросли, что закончилось и где в выгрузке противоречивые данные? Откройте [две спорные позиции](https://darksoft010210.github.io/pricebook-diff/?filter=review) и нажмите на `P07`. У него две разные цены в одном файле. В отчёте останутся номера обеих записей.

Если поставщик прислал только изменения, выберите **Только обновления**. Пропущенный артикул `F08` сохранится. Оба режима готовят отчёт для проверки. Исходные файлы и магазин остаются без изменений.

[Руководство на русском](guide/ru.rst) · [Файл до](docs/before.csv) · [Файл после](docs/after.csv)

## Compare a supplier update

Check the price and stock of each SKU before importing a new catalogue. Compare two complete snapshots or keep missing items during a partial update. Inspect conflicting records side by side, then export the entire report as CSV or JSON.

- Use the **browser** in English or Russian. Selected files stay in the tab. Processing works offline once the page, samples and fonts have loaded.
- Use the **CLI** with Python 3.11 or newer. It has no runtime dependencies. The Python and JavaScript implementations use the same report format and integer minor units.
- Use one currency and one unit of measure per comparison. The tool does not convert currencies, edit the catalogue or contact suppliers.

### Run locally

From the repository root, no installation is needed for either command.

```sh
python -m pricebook_diff docs/before.csv docs/after.csv --mode patch --format csv
python -m http.server 8000 --bind 127.0.0.1 --directory docs
```

Open [the local app](http://127.0.0.1:8000/?lang=en). To use the command outside this directory, download the wheel from [the release](https://github.com/DarkSoft010210/pricebook-diff/releases/tag/v1.0.0) and install it in your Python environment.

```sh
python -m pip install --no-index --no-deps pricebook_diff-1.0.0-py3-none-any.whl
pricebook-diff before.csv after.csv --mode full --check --output report.json
```

The second command expects your two CSV files. Choose a new output name on each run. Exit status `0` means success, `1` with `--check` means a change or an issue needs attention, and `2` means invalid input or an I/O error.

### Prepare two files

| Column | Meaning |
| --- | --- |
| `sku` | Product code. Case, punctuation and leading zeros matter. |
| `price` or `price_rub` | Positive price such as `1299`, `1299.50` or `1 299,50`. |
| `stock` | Whole units, including zero. |
| `supplier` and `variant` | Optional parts of the key. Use the same key columns in both files. |

Use commas, semicolons or tabs. Russian header aliases are supported. Select UTF-8 or Windows-1251 for both files. Each file can contain up to 10,000 data records, 40 columns and 300 characters per field within 2 MiB. [Input rules and examples](guide/input.rst)

### Read the sample

| Result | Full | Patch | What to check |
| --- | ---: | ---: | --- |
| Changed | 4 | 4 | `T01` drops from 12,400 to 11,800. `P02` sells out. |
| Added | 1 | 1 | `P10` is new. |
| Removed | 1 | 0 | `F08` is missing from a complete snapshot. Confirm before removal. |
| Omitted | 0 | 1 | The same SKU keeps its old values in a partial update. |
| Review | 2 | 2 | `P07` has conflicting prices. `T09` has a text price. |
| Unchanged | 2 | 2 | Numeric formatting alone does not count as a price change. |

![Russian comparison view showing all ten synthetic products and the two rows requiring review](docs/preview.png)

### Embed in a Python script

```python
from pricebook_diff import compare

old = "sku;price;stock\n001;10;2\n002;5;3"
new = "sku;price;stock\n001;11;0"
result = compare(old, new, mode="patch")
assert result["summary"]["changed"] == 1
assert result["summary"]["omitted"] == 1
assert result["rows"][0]["flags"] == ["price_up", "stock", "sold_out"]
```

[Report fields and flags](guide/report.rst) · [Tests and contributions](CONTRIBUTING.md) · [Changes](CHANGELOG.md)

The code and examples in this project use the [MIT license](LICENSE). The bundled Manrope font retains its [SIL Open Font License](docs/fonts/OFL.txt). All sample products and prices are fictional.
