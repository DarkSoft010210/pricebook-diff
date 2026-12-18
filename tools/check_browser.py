"""Run an optional local, offline-after-load check against a real Chromium browser."""

import json
import os
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

DOCS = Path(__file__).resolve().parents[1] / "docs"


class Static(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".mjs": "text/javascript"}

    def log_message(self, *args):
        pass


def submit(page, before: bytes, after: bytes):
    if not page.is_visible("#upload"):
        page.click("#open")
    for field, data in [("left", before), ("right", after)]:
        page.set_input_files("#" + field, {"name": field + ".csv", "mimeType": "text/csv", "buffer": data})
    page.click("#submit")


def verify(browser, url, width):
    context = browser.new_context(viewport={"width": width, "height": 810})
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto(url + "?filter=review&lang=en")
    page.wait_for_selector("#rows button")
    page.evaluate("document.fonts.ready")
    context.set_offline(True)
    assert page.inner_text("h1") == "Compare price lists"
    assert page.locator("#rows tr").count() == 2
    first = page.locator("#rows button").first
    first.focus()
    page.keyboard.press("Enter")
    assert page.inner_text("#detail-title") == "P07"
    assert page.locator("#originals tbody tr").count() == 3
    page.keyboard.press("Escape")
    assert first.evaluate("el => el === document.activeElement")
    page.click("#lang")
    assert page.inner_text("h1") == "Сверка прайсов"
    base = b"sku,price,stock\n"
    old = base + b"".join(f"P{i:05},7,10\n".encode() for i in range(10_000))
    updated = old.replace(b"P09999,7,10", b"P09999,7.99,0")
    submit(page, old, updated)
    page.wait_for_selector("#upload", state="hidden")
    assert page.locator("#rows tr").count() == 25
    page.fill("#query", "P09999")
    assert page.locator("#rows tr").count() == 1
    assert "Закончился" in page.inner_text("#rows")
    assert page.evaluate("location.search") == ""
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    with TemporaryDirectory() as temp:
        dest = Path(temp) / "report.json"
        with page.expect_download() as downloaded:
            page.click("#json")
        downloaded.value.save_as(dest)
        result = json.loads(dest.read_bytes())
        assert len(result["rows"]) == 10_000
        assert result["summary"]["changed"] == 1 and result["summary"]["unchanged"] == 9999
        assert result["rows"][-1]["after"][0]["cents"] == 799
    submit(page, old, updated + b"P10000,7,1\n")
    page.wait_for_function("document.querySelector('#error').textContent.includes('10 000')")
    page.keyboard.press("Escape")
    assert page.inner_text("#rows button") == "P09999"
    assert not errors, errors[:2]
    context.close()
    print(f"{width}px: keyboard, two locales, 10,000 rows, filtered export and failed import passed offline")


def main():
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Static, directory=str(DOCS))) as http:
        server = threading.Thread(target=http.serve_forever, daemon=True)
        server.start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=os.getenv("BROWSER_EXECUTABLE"))
                for width in (1280, 360):
                    verify(browser, f"http://127.0.0.1:{http.server_port}/", width)
                browser.close()
        finally:
            http.shutdown()
            server.join(5)


if __name__ == "__main__":
    main()
