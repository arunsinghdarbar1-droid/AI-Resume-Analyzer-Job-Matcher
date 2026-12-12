"""Smoke test with Chrome, Playwright and a synthetic PDF."""
import shutil
import subprocess
import sys
from io import BytesIO
from time import sleep
from urllib.request import urlopen

from playwright.sync_api import sync_playwright
from reportlab.pdfgen.canvas import Canvas

url = "http://127.0.0.1:8765"
server = subprocess.Popen([sys.executable, "app.py"])
try:
    for _ in range(60):
        try:
            urlopen(url, timeout=1).close()
            break
        except OSError:
            sleep(0.5)
    assert server.poll() is None
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("google-chrome"))
        page = browser.new_page()
        page.goto(url)
        page.click("#sample")
        page.wait_for_selector("details")
        assert page.locator("details").count() == 7
        assert "line 1" in page.locator("details").first.inner_text()
        with page.expect_download() as download:
            page.click("#save")
        assert download.value.suggested_filename == "RoleLens-report.txt"
        data = BytesIO()
        canvas = Canvas(data)
        canvas.drawString(50, 750, "Python SQL Excel Power BI statistics")
        canvas.save()
        page.fill("#job", "")
        page.set_input_files("#file", dict(name="demo.pdf", mimeType="application/pdf",
                                           buffer=data.getvalue()))
        page.click("#run")
        page.wait_for_selector("details")
        assert "Data Analyst" in page.locator("summary").first.inner_text()
        page.set_viewport_size({"width": 390, "height": 800})
        assert page.evaluate("document.body.scrollWidth") <= 390
        browser.close()
        print("Sample, report download, PDF ranking and mobile width passed.")
finally:
    server.terminate()
    server.wait()
