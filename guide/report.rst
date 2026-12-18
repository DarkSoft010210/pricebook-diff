Use the report
==============

Command line
------------

To use the command outside the source directory, install the downloaded wheel in a
Python 3.11+ environment. The wheel contains the Python package and entry point.
The sample files and browser interface are in the source archive and web ZIP.

.. code-block:: console

   $ python -m pip install --no-index --no-deps pricebook_diff-1.0.0-py3-none-any.whl
   $ pricebook-diff old.csv new.csv --mode patch --format json --output diff.json --check

Both input paths are required. The defaults are ``--mode full``, ``--encoding utf-8-sig``,
``--format json`` and standard output. Use ``--encoding cp1251`` for legacy files.
The parent directory for ``--output`` must exist. Choose a fresh name each time.

.. list-table::
   :header-rows: 1

   * - Exit status
     - Meaning
   * - 0
     - Report created. With ``--check``, no changed, new, removed or unresolved items.
   * - 1
     - Only with ``--check``. Inspect the completed report before continuing.
   * - 2
     - Invalid arguments, malformed input, unreadable file or output error.

In patch mode, omitted items alone do not trigger status 1.

Python
------

.. code-block:: python

   from pathlib import Path
   from pricebook_diff import compare, to_csv

   before = Path("docs/before.csv").read_text(encoding="utf-8-sig")
   after = Path("docs/after.csv").read_text(encoding="utf-8-sig")
   report = compare(before, after, mode="patch")
   review = [row for row in report["rows"] if row["kind"] == "review"]
   assert [row["key"]["sku"] for row in review] == ["P07", "T09"]
   assert to_csv(report).startswith("\ufeffsku;")

The API accepts decoded strings. Structural errors raise ``pricebook_diff.InputError``.
Handle those separately from a completed report containing unresolved items.

JSON contract
-------------

Schema ``pricebook-diff/v1`` includes ``mode``, ordered ``keys``, input record counts
in ``inputs``, group counts in ``summary`` and the list of groups in ``rows``. Rows retain
the order of the first file followed by new keys in the second file.

Each row holds ``key``, ``kind``, ``flags`` and all source observations in ``before`` and
``after``. Each observation contains a logical ``record`` number, cleaned text for
``price`` and ``stock``, integer ``cents`` and integer ``units``. An invalid number is
represented by JSON ``null`` in its parsed field.

* ``added``, ``removed``, ``omitted`` and ``unchanged`` have no extra flags.
* A ``changed`` row can have ``price_up``, ``price_down`` and ``stock``. The stock
  flag may be followed by ``sold_out`` or ``restocked``.
* A ``review`` row has one or more reasons. Each starts with ``before_`` or ``after_``
  and ends with ``invalid_price``, ``invalid_stock`` or ``conflict``.

CSV contract
------------

CSV uses UTF-8 with a BOM, a semicolon delimiter and a decimal point. It includes
one record per key with kind, pipe-separated flags and source record numbers for both
files. Price and stock are blank for a missing or unresolved side. Use JSON for the
individual observations.

To avoid interpreting product codes as spreadsheet expressions, a leading ``=``, ``+``,
``-`` or ``@`` in an identity field is prefixed with an apostrophe in CSV. JSON retains
the original character. Both exports include the **whole** comparison, even while
the browser displays a filtered page.
