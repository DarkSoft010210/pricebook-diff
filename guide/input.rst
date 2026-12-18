Input files
===========

The first line must contain the header. Each file may use a comma, semicolon or tab.
Fields containing the delimiter or a line break must be double-quoted. Double a quote
inside a quoted field. A newline inside a quoted field is part of the current record.

.. code-block:: text

   supplier;sku;variant;price;stock
   North;001;Warm;1 299,50;8
   North;001;Cool;1299.50;0
   South;001;Warm;1380;6

These are three separate products, even though each has SKU ``001``.

Columns
-------

.. list-table::
   :header-rows: 1
   :widths: 20 35 45

   * - Column
     - Other accepted names
     - Meaning
   * - ``sku``
     - ``артикул``
     - Required product code
   * - ``price``
     - ``цена``, ``price_rub``, ``цена_руб``
     - Positive amount with up to two decimals
   * - ``stock``
     - ``остаток``
     - Non-negative integer of at most nine digits
   * - ``supplier``
     - ``поставщик``
     - Optional supplier identifier
   * - ``variant``
     - ``вариант``
     - Optional product alternative, such as a size

Header matching ignores case and surrounding whitespace. Additional columns are
ignored in comparisons. Each header must be unique after alias conversion.

Keys are made of supplier, SKU and variant, in that order, using only columns present
in both files. Mismatched identity columns and empty key fields stop the comparison.
Whitespace runs become one space. Accents, case, punctuation and leading zeros stay
significant. Keep SKU columns as text when opening CSV files in spreadsheet applications.

Amounts and duplicates
----------------------

Use the same currency and units in both lists. The maximum amount is
``999999999999.99``. We accept ``1 299,50``, ``1299.5``, ``1,299.50`` and ``1.299,50``.
A single ambiguous separator with three trailing digits, such as ``1,299``, needs review.
Currency symbols, zero prices, negative numbers and fractional stock also need review.

Equal numeric duplicates produce a single group with all record numbers. If one record
has a different value or an invalid amount, that group needs review. We never choose a
duplicate by input order. Even an invalid item missing from the new full list still needs
review before removal.

Limits and troubleshooting
--------------------------

* Select UTF-8 (optional BOM) or Windows-1251 for **both** files. Convert a mixed pair first.
* Each input is limited to 2 MiB on disk and after decoding to UTF-8. At most 10,000
  non-empty data records, 40 columns and 300 characters per field including headers.
* All records must match their header width. Blank records are skipped but count
  towards record numbering. The header is record 1.
* A header-only export stops the comparison. A truncated but otherwise valid file can
  look like a short catalogue. Check the two record counts before using full mode.
* Export XLSX files to CSV first. This tool compares values and does not run formulas.
