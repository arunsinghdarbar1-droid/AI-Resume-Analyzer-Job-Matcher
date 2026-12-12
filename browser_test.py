"""Local-only synthetic data. Exercise both the server and portable build."""
import shutil
import subprocess
import sys
from io import BytesIO
from pathlib import Path
from time import sleep
from urllib.request import urlopen

from docx import Document
from playwright.sync_api import sync_playwright
from reportlab.pdfgen.canvas import Canvas

lines = ['Demo User', 'Data Analyst', 'demo@example.com', 'City: Indore',
         'Education', 'B.Tech AI and ML', 'Skills', 'Python, SQL, Excel, Power BI, statistics',
         'Projects', 'Built a sales dashboard.']
pdf, word = BytesIO(), BytesIO()
canvas = Canvas(pdf)
doc = Document()
for i,line in enumerate(lines):
    if line=='Projects':
        canvas.showPage()
    canvas.drawString(50,750-i*20,line)
    doc.add_paragraph(line)
canvas.save()
doc.save(word)


def check(browser, url):
    page = browser.new_page()
    page.set_default_timeout(10000)
    page.on("pageerror", lambda e: print("Page error", e))
    page.on("console", lambda m: print("Browser:",m.text[:300]) if m.type in ("error","warning") else None)
    page.goto(url)
    assert page.is_visible("#auth")
    page.click('#toggle')
    page.fill('#person','Example Tester')
    page.fill('#user','tester@example.com')
    page.fill('#password','test-only-4457')
    page.click('#submit')
    page.wait_for_selector('#hello')
    assert page.inner_text('#hello')=='Example Tester!'
    page.click('#skip')
    for name,data in [('resume.docx',word),('resume.pdf',pdf)]:
        print("Importing", name)
        page.set_input_files('#file',dict(name=name,mimeType='application/octet-stream',buffer=data.getvalue()))
        page.wait_for_function("document.querySelector('#alert').innerText.startsWith('Filled') || document.querySelector('#alert').innerText.startsWith('Could not')")
        assert page.input_value('#p_name')=='Demo User', page.inner_text('#alert')
        assert 'B.Tech' in page.input_value('#p_education')
        assert 'SQL' in page.input_value('#p_skills')
        assert 'sales dashboard' in page.input_value('#p_projects')
        assert page.input_value('#p_city')=='Indore'
        if name.endswith('docx'):
            page.click('#alert button')
            assert page.input_value('#p_name')=='Example Tester'
    page.click('#match')
    page.wait_for_selector('article')
    assert page.locator('article').count()==12
    assert page.locator('article h2').first.inner_text()=='Data Analyst'
    page.click('article:first-child button')
    page.wait_for_selector('article:first-child button:has-text("Saved")')
    page.fill('#custom','Python and Docker')
    page.click('#compare')
    assert page.locator('article h2').first.inner_text()=='Your job description'
    page.click('#logout')
    page.wait_for_selector('#user')
    page.fill('#user','tester@example.com')
    page.fill('#password','wrong-12345')
    page.click('#submit')
    page.wait_for_selector('#autherror:has-text("Incorrect")')
    page.fill('#password','test-only-4457')
    page.click('#submit')
    page.click('#skip')
    page.click('#savedNav')
    page.wait_for_selector('article')
    assert page.locator('article').count()==1
    page.set_viewport_size({'width':390,'height':800})
    assert page.evaluate('document.body.scrollWidth')<=390
    page.click('#edit')
    assert page.evaluate('document.body.scrollWidth')<=390
    page.close()
    print("Passed account, imports, ranking, bookmarks, custom job and mobile checks", url)


if __name__ == "__main__":
    url = "http://127.0.0.1:8765"
    server = subprocess.Popen([sys.executable, "app.py"])
    try:
        for _ in range(60):
            try:
                urlopen(url,timeout=1).close()
                break
            except OSError:
                sleep(.5)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=shutil.which("google-chrome"))
            check(browser,url)
            check(browser,Path("RoleLens-Pro.html").resolve().as_uri())
            browser.close()
    finally:
        server.terminate()
        server.wait()
