Pricebook Diff
==============

Check a supplier update before it reaches your shop. Compare a previous CSV with a new one
and inspect price, stock and identity conflicts. The comparison never edits your files.

`Try the English sample <https://darksoft010210.github.io/pricebook-diff/?lang=en>`_
or :doc:`read the Russian guide <ru>`.

Choose the right mode
---------------------

**Full list** works when the supplier sends its entire catalogue. An item missing from
the new file is marked ``removed``. Check that the file is complete before acting on that flag.

**Patch** works when only selected products have been updated. A missing item is marked
``omitted``. Retain the old values. An explicit stock of zero still counts as a change.

Try a real comparison locally
-----------------------------

Download the `source archive or wheel <https://github.com/DarkSoft010210/pricebook-diff/releases/tag/v1.0.0>`_.
With Python 3.11 or newer, run the following command at the root of the extracted source tree.

.. code-block:: console

   $ python -m pricebook_diff docs/before.csv docs/after.csv --mode patch --format csv

In this fictional sample, ``T01`` drops from 12,400 to 11,800, ``P02`` sells out and ``F08``
is omitted. The supplier sent two prices for ``P07``. Check records 8 and 9 of the new file.
``T09`` needs a numeric price. Review both before importing any changes.

To serve the browser app from the same directory, start a loopback server and visit
`the local page <http://127.0.0.1:8000/?lang=en>`_. Stop the server with Ctrl+C.

.. code-block:: console

   $ python -m http.server 8000 --bind 127.0.0.1 --directory docs

The app loads the interface, sample files and font from this server. Your selected CSV
contents stay in the tab. Searches and local filenames do not appear in the share URL.
Downloaded reports may contain supplier data. Treat them like the original CSV files.

.. toctree::
   :maxdepth: 2

   input
   report
   ru
