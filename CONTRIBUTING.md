# Contributing to Pricebook Diff

Small examples help most. For a parsing issue, open a [report](https://github.com/DarkSoft010210/pricebook-diff/issues/new?template=report.yml) with two **invented** inputs, the mode, and the result you expected. Public issues can be read by anyone. Omit customer files, supplier names, personal data and credentials.

Reports and pull requests in English or Russian are welcome.

## Verify a change

Run the following from the repository root. The test tools are optional. The installed CLI has no third-party dependencies.

```sh
python -m pip install pytest ruff
python -m pytest -q
ruff check pricebook_diff tests tools
node --test tests/diff.test.mjs
python tools/check_parity.py
```

Use Python 3.11+ and Node.js 22+ for the development checks. The parity script generates 250 repeatable file pairs, runs both implementations and compares the SHA-256 digests of the full JSON and CSV results. Keep matching and money rules in sync. Add a small regression case for each change.

### Browser check

```sh
python -m pip install playwright
python -m playwright install chromium
python tools/check_browser.py
```

An existing Chromium-based browser can be used instead of the browser download. Set `BROWSER_EXECUTABLE` to its executable path. The check serves the sample on the loopback interface and disables browser networking after the first page load. It exercises keyboard navigation, two languages, both viewports and the 10,000-row boundary.

### Translate the interface

`docs/locale/en.json` and `docs/locale/ru.json` use the same translation keys. Keep the keys stable, update both files and run the Node tests. Check that the labels still fit on a narrow phone and that the conflict dialog identifies the correct file and record.

### Build the guide

Use Python 3.13+ for the optional Sphinx tools.

```sh
python -m pip install -r guide/requirements.txt
python -m sphinx -W -b html guide _site
```

The browser files are under `docs/`. Sphinx reads `guide/` and never writes into the app. Please keep generated manuals, reports and real inputs out of commits.
