"""Local-only synthetic data. Exercise both the server and portable build."""
import shutil
import unittest

from test_ranking import evaluate
import subprocess
import sys
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from tools.build_web import build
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
    canvas.setFont(("Helvetica","Times-Roman","Courier-Bold","Helvetica-Oblique")[i%4],12)
    canvas.drawString(50,750-i*20,line)
    doc.add_paragraph(line)
canvas.save()
doc.save(word)


def check_refusals(page):
    from zipfile import ZipFile
    def modified(extra):
        data=BytesIO()
        with ZipFile(BytesIO(word.getvalue())) as src, ZipFile(data,'w') as out:
            for name in src.namelist():
                out.writestr(name,src.read(name))
            out.writestr(extra,b"fixture")
        return data.getvalue()
    def changed(part,old,new):
        data=BytesIO()
        with ZipFile(BytesIO(word.getvalue())) as src, ZipFile(data,'w') as out:
            for name in src.namelist():
                body=src.read(name)
                if name==part:
                    assert old in body
                    body=body.replace(old,new,1)
                out.writestr(name,body)
        return data.getvalue()
    # Alter stored text without updating its CRC.
    corrupt=modified('custom/info.txt')
    assert b'Demo User' in corrupt
    multi=Document()
    multi.add_paragraph('SQL\n'*1500+'Python')
    stream=BytesIO()
    multi.save(stream)
    pages=BytesIO()
    c=Canvas(pages)
    for _ in range(21):
        c.drawString(20,700,"Synthetic document page")
        c.showPage()
    c.save()
    for name,data in [
        ('invalid.txt', b'Example User, Python'+bytes([255])),
        ('nul.txt', b'Example User, Python'+bytes([0])),
        ('lines.txt', b'Python\r\n'*1501),
        ('breaks-long.docx',stream.getvalue()),
        ('bad-checksum.docx',corrupt.replace(b'Demo User',b'Test User',1)),
        ('bad-manifest.docx',changed('[Content_Types].xml',b'wordprocessingml.document.main',b'macroEnabled.main')),
        ('bad.pdf', b'not a valid PDF file'),
        ('long.pdf',pages.getvalue()),
        ('duplicate.docx',modified('word/DOCUMENT.XML')),
        ('embedded.docx',modified('word/embeddings/test.bin')),
        ('unsafe.docx',modified('../outside.txt')),
    ]:
        page.set_input_files("#file",dict(name=name,mimeType="application/octet-stream",buffer=data))
        page.wait_for_function("!importing && document.querySelector('#alert').innerText.startsWith('Could not')")
        assert page.input_value('#p_name')=='Example Tester'
        assert page.is_enabled('#match')
    print("Passed eleven refused imports and profile preservation")


def check_layouts(page):
    page.set_viewport_size({"width": 320, "height": 780})
    current = page.locator('nav [aria-current="page"]')
    assert current.count() == 1 and current.get_attribute("id") == "profileNav"
    assert page.evaluate("document.body.scrollWidth") <= 320
    assert page.evaluate("Array.from(document.querySelectorAll('nav button')).every(b => b.offsetHeight >= 44)")
    sample = "Test User\nEducation — B.Tech\nSkills\tPython, SQL, Looker\nProjects — Built reports"
    manual = Document()
    manual.add_paragraph(sample)
    buf = BytesIO()
    manual.save(buf)
    for name, data in [("inline.txt", sample.encode()), ("breaks.docx", buf.getvalue())]:
        page.set_input_files("#file", dict(name=name, mimeType="application/octet-stream", buffer=data))
        page.wait_for_selector("#alert button")
        assert page.input_value("#p_name") == "Test User"
        assert page.input_value("#p_education") == "B.Tech"
        assert "Looker" in page.input_value("#p_skills")
        assert page.input_value("#p_projects") == "Built reports"
        page.locator("#alert button").press("Enter")
        assert page.input_value("#p_name") == "Example Tester"
    page.set_viewport_size({"width": 1280, "height": 800})
    print("Passed inline TXT, manual DOCX breaks, keyboard undo and 320px navigation")


def check_cloud_callback(browser, url):
    """Simulate callback failures and recovery without contacting an identity provider."""
    api = 'https://fixture.supabase.co'
    token = api + '/auth/v1/token?grant_type=pkce'
    lookup = api + '/rest/v1/rolelens_vaults?select=vault&owner=eq.sample'
    password = 'local-only-12345'
    email = 'recovery@example.invalid'
    with browser.new_context(service_workers='block') as context:
        page = context.new_page()
        page.route('**/*', lambda route: route.continue_() if route.request.url.startswith(url + '/')
                   else route.abort())
        page.goto(url)
        page.click('#toggle')
        page.fill('#person', 'Recovery Fixture')
        page.fill('#user', email)
        page.fill('#password', password)
        page.click('#submit')
        page.wait_for_function('vaultOpen')
        encrypted = page.evaluate('JSON.parse(vaultSnapshot)')
    for case in ('missing-verifier', 'expired', 'unconfirmed', 'unavailable', 'cancel', 'recover'):
        calls = []
        unexpected = []
        def intercept(route):
            req = route.request
            if req.url == url + '/config':
                return route.fulfill(json=[api, 'sb_publishable_fixture'])
            if req.url.startswith(url + '/'):
                return route.continue_()
            headers = {'Access-Control-Allow-Origin': url,
                       'Access-Control-Allow-Headers': 'apikey,authorization,content-type',
                       'Access-Control-Allow-Methods': 'GET,POST,OPTIONS'}
            if req.url in (token, lookup):
                if req.method == 'OPTIONS':
                    return route.fulfill(headers=headers, status=204)
                calls.append((req.method, req.url))
                if req.url == token and req.post_data_json == dict(auth_code='sample', code_verifier='fixture'):
                    user = dict(id='sample', email=email, email_confirmed_at=None if case == 'unconfirmed' else 'ok')
                    return route.fulfill(headers=headers, status=401 if case == 'expired' else 200,
                                         json=dict(user=user, access_token='test-only'))
                if req.url == lookup and req.headers.get('authorization') == 'Bearer test-only':
                    return route.fulfill(headers=headers, status=503 if case == 'unavailable' else 200,
                                         json=[dict(vault=encrypted)])
            unexpected.append(req.method)
            return route.abort()

        with browser.new_context(service_workers='block') as context:
            page = context.new_page()
            page.set_default_timeout(8000)
            page.route('**/*', intercept)
            if case != 'missing-verifier':
                page.add_init_script("sessionStorage.setItem('rl-verifier','fixture')")
            prompts = []
            def consent(dialog):
                prompts.append(dialog.type)
                dialog.accept() if case == 'recover' else dialog.dismiss()
            page.on('dialog', consent)
            page.goto(url + '/?code=sample')
            page.wait_for_function("document.getElementById('cloudStatus').textContent.length > 0")
            assert page.url == url + '/' and not page.evaluate("sessionStorage.getItem('rl-verifier')")
            expected = [] if case == 'missing-verifier' else [('POST', token)]
            if case in ('cancel', 'recover', 'unavailable'):
                expected.append(('GET', lookup))
            assert calls == expected and not unexpected, case
            assert prompts == (['confirm'] if case in ('cancel', 'recover') else []), case
            assert not page.evaluate('vaultOpen')
            if case != 'recover':
                assert page.evaluate('localStorage.length') == 0, case
                if case != 'cancel':
                    assert 'failed' in page.inner_text('#cloudStatus')
            else:
                page.fill('#password', password)
                page.click('#submit')
                page.wait_for_function('vaultOpen')
                assert page.evaluate('profile.name') == 'Recovery Fixture'
                assert page.evaluate('JSON.parse(vaultSnapshot)') == encrypted
                assert calls == expected and not unexpected
    print('Passed six offline cloud callback cases including consent and encrypted recovery')


def check_tabs(browser, url):
    """A stale view must never restore a deleted vault or remove a newer one."""
    with browser.new_context() as context:
        first,second=context.new_page(),context.new_page()
        def signin(page,create=False):
            page.goto(url)
            if create:
                page.click('#toggle')
                page.fill('#person','Synthetic Tester')
            page.fill('#user','tabs@example.invalid')
            page.fill('#password','testing-only-1234')
            page.click('#submit')
            page.click('#skip')
        def remove(page):
            page.click("#profileNav")
            page.once('dialog',lambda d:d.accept())
            page.click('#remove')
            page.wait_for_selector('#user')
        def edit(page):
            page.fill('#p_skills','Python, SQL')
            page.click('#match')
            page.wait_for_function("view==='jobs'")
        signin(first,True)
        signin(second)
        first.evaluate("localStorage.setItem('unrelated','synthetic')")
        assert second.is_visible('#workspace')
        edit(first)
        second.wait_for_selector('#autherror:has-text("another tab")')
        # Delay storage events, emulating a suspended tab that has stale data.
        second.add_init_script("addEventListener('storage',e=>e.stopImmediatePropagation(),true)")
        signin(second)
        assert second.input_value('#p_skills')=='Python, SQL'
        first.evaluate("save()")
        remove(second)
        assert first.evaluate("localStorage.getItem(account)===vaultSnapshot")
        signin(second)
        remove(first)
        second.fill('#p_skills','Stale marker')
        second.click('#match')
        second.wait_for_selector('#autherror:has-text("another tab")')
        assert first.evaluate("Object.keys(localStorage).join()==='unrelated'")
        signin(first,True)
        normal=context.new_page()
        signin(normal)
        remove(first)
        normal.wait_for_selector('#autherror:has-text("another tab")')
        assert normal.evaluate("Object.keys(localStorage).join()==='unrelated'")
    print('Passed cross-tab update, stale deletion, stale save, active deletion and unrelated storage checks')


def check(browser, url):
    page = browser.new_page()
    page.set_default_timeout(10000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)[:300]))
    page.on("console", lambda m: print("Browser:",m.text[:300]) if m.type in ("error","warning") else None)
    warnings,workers,remote=[],[],[]
    page.on("console",lambda m:warnings.append(m.text) if m.type=="warning" else None)
    page.on("worker",lambda worker:workers.append(worker.url[:32]))
    page.on("request",lambda request:remote.append(request.url) if request.url.startswith(("http:", "https:")) else None)
    page.goto(url)
    evaluate(
        unittest.TestCase(),
        lambda text: page.evaluate("text => skills(text)", text),
        lambda text, job: page.evaluate("args => rank(...args)", [text, job]),
        browser=True,
    )
    print("Passed 39 synthetic ranking cases")
    assert page.is_visible("#auth")
    page.click('#toggle')
    page.fill('#person','Example Tester')
    page.fill('#user','tester@example.com')
    page.fill('#password','test-only-4457')
    page.click('#submit')
    page.wait_for_selector('#hello')
    assert page.inner_text('#hello')=='Example Tester!'
    page.click('#skip')
    check_layouts(page)
    check_refusals(page)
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
    if url.startswith("file:"):
        assert any(w.startswith("data:text/javascript") for w in workers)
        assert not remote, remote
        assert not any("fake worker" in w or "standardFontDataUrl" in w for w in warnings),warnings
        print("Passed offline multi-font PDF, dedicated worker and zero HTTP requests")
    page.click('#match')
    page.wait_for_selector('article')
    assert page.locator('article').count()==12
    assert page.locator('article h2').first.inner_text()=='Data Analyst'
    page.set_viewport_size({"width": 320, "height": 640})
    for tab, section in [('saved','job'),('lab','lab'),('track','track'),('profile','profile'),
                         ('jobs','job'),('studio','studio')]:
        page.locator('#'+tab+'Nav').press('Enter')
        heading = page.locator('#'+section+'View h1').first
        assert heading.evaluate('h => document.activeElement === h && h.tabIndex === -1'), tab
        assert page.get_attribute('nav [aria-current="page"]','id') == tab+'Nav'
        assert page.evaluate('document.body.scrollWidth') <= 320, tab
    page.set_viewport_size({"width":1280, "height":800})
    page.click("#auditResume")
    page.wait_for_selector("#auditResult progress")
    page.click("#theme")
    assert page.get_attribute("#theme","aria-pressed")=="true"
    page.click("#theme")
    page.click('#compose')
    assert 'Demo User' in page.input_value('#draft')
    original=page.input_value('#draft')
    assert page.is_disabled('#printDraft')
    page.click('#checkDraft')
    assert '0 new or edited' in page.inner_text('#draftSummary')
    page.check('#draftVerified')
    assert page.is_enabled('#printDraft')
    changed=original.replace('Demo User','Example Applicant')+'\nUsed Docker for 98765 records\n<em>Sample only</em>'
    page.fill('#draft',changed)
    assert page.is_disabled('#printDraft') and not page.is_visible('#draftReview')
    page.once('dialog',lambda d:d.dismiss())
    page.click('#compose')
    assert page.input_value('#draft')==changed
    page.click('#checkDraft')
    assert '98765' in page.inner_text('#draftSummary') and 'Docker' in page.inner_text('#draftSummary')
    page.click('#draftDetails summary')
    assert 'Demo User' in page.inner_text('#draftDiff')
    assert 'Example Applicant' in page.inner_text('#draftDiff')
    assert not page.locator('#draftDiff em').count()
    page.check('#draftVerified')
    page.evaluate("() => { $('draft').value+=' modified'; }")
    assert not page.evaluate("approvedDraft()")
    assert page.evaluate("draftChanges('SQL\\nSQL','SQL').removed.length")==1
    page.fill('#draft','   ')
    page.click('#checkDraft')
    assert page.is_disabled('#printDraft')
    page.fill('#draft',changed)
    selected=page.input_value('#aim')
    page.select_option('#aim',index=1)
    assert not page.input_value('#draft') and not page.is_visible('#paper')
    assert not page.inner_text('#draftSummary') and not page.text_content('#draftDiff')
    page.select_option('#aim',label=selected)
    page.click('#compose')
    assert page.input_value('#draft')==original
    print('Passed draft comparison, review reset, overwrite cancellation and role isolation')
    assert page.evaluate("skills('https://example.invalid/python/sql')")==[]
    row=page.evaluate(r"""rank("https://example.invalid/python/sql\nBuilt Python tools",
                      "Python sql@example.invalid").find(r=>r.title==='Your job description')""")
    assert row['evidence']=={'Python':2} and not row['missing']
    assert page.is_disabled('#practiceExport')
    page.click('#review')
    assert page.is_disabled('#practiceExport')
    page.fill('#answer', 'I built a dashboard')
    page.click('#review')
    assert 'outcome' in page.inner_text('#feedback')
    page.click('#nextQ')
    assert '2 / 4' in page.inner_text('#prompt')
    page.fill('#answer','I never tested the output PRIVATE_SAMPLE_842')
    page.click('#review')
    assert '0 mention verification' in page.inner_text('#practiceSummary')
    page.fill('#answer','I tested a private example PRIVATE_SAMPLE_842 and all checks passed')
    assert '1 / 4' in page.inner_text('#practiceSummary')
    page.click('#review')
    page.click('#review')
    assert '2 / 4 reviewed · 1 mention verification' in page.inner_text('#practiceSummary')
    with page.expect_download() as download:
        page.click('#practiceExport')
    report=download.value.path().read_text(encoding='utf8')
    assert '2 of 4' in report and 'Quality checks' in report and 'Follow-up' in report
    assert not any(s in report for s in ('PRIVATE_SAMPLE_842','Demo User','demo@example.com','dashboard'))
    page.click('#practiceClear')
    assert page.is_disabled('#practiceExport') and not page.input_value('#answer')
    assert '0 / 4' in page.inner_text('#practiceSummary')
    print('Passed interview edits, repeated reviews, cue checks, private download and erase')
    page.fill('#employer', 'Example')
    page.click('#referral')
    assert 'Example' in page.input_value('#letter')
    page.fill('#ask', 'interview')
    page.click('#guide')
    assert 'situation' in page.inner_text('#chatLog')
    page.set_viewport_size({'width': 360, 'height': 800})
    assert page.evaluate('document.body.scrollWidth') <= 360
    if url.startswith('http'):
        today=page.evaluate('new Date().toISOString().slice(0,10)')
        page.route('**/jobs', lambda route: route.fulfill(json=[
            dict(title='Analyst intern', location='Remote', url='https://example.org', text='SQL Excel',updated=today,
                 retrieved=today,departments=['Operations']),
            dict(title='Junior developer',location='Remote not available',url='https://example.org/3',text='SQL'),
            dict(title='Junior engineer',location='Hybrid / Remote',url='https://example.org/4',text='SQL'),
            dict(title='Junior tester',location='No WFH',url='https://example.org/5',text='SQL'),
            dict(title='Junior analyst', location='Not remote',url='https://example.org/2',text='SQL')]))
        page.click('#fetchJobs')
        page.wait_for_selector('#liveRows strong')
        page.fill('#jobFilter','operations')
        page.wait_for_function("document.querySelectorAll('#liveRows strong').length===1")
        assert 'Retrieved '+today+' UTC' in page.inner_text('#liveRows')
        assert 'Department · Operations' in page.inner_text('#liveRows')
        page.fill('#jobFilter','')
        page.select_option('#jobType','junior')
        assert 'Junior' in page.inner_text('#liveRows')
        page.check('#remoteOnly')
        assert page.locator('#liveRows strong').count()==0
        page.select_option('#jobType','intern')
        page.select_option('#jobAge','7')
        assert page.locator('#liveRows strong').count()==1
        page.click('#liveRows button:has-text("Analyze")')
        assert page.input_value('#focusRole') == 'Your job description'
    else:
        assert page.is_disabled('#fetchJobs')
    page.click('#jobsNav')
    page.fill('#custom','')
    page.click('#compare')
    page.set_viewport_size({'width':1280,'height':800})
    print('Studio checks passed')
    page.click('article:first-child button')
    page.wait_for_selector('article:first-child button:has-text("Saved")')
    page.fill('#custom','Python and Docker')
    page.click('#compare')
    assert page.locator('#count').evaluate('n => document.activeElement === n')
    assert page.locator('article h2').first.inner_text()=='Your job description'
    page.locator('article:first-child').get_by_text('Compare roles').click()
    assert page.input_value('#focusRole') == 'Your job description'
    assert 'Python' in page.inner_text('#proof')
    page.click('#swap')
    assert page.input_value('#otherRole') == 'Your job description'
    page.click('#swap')
    page.click('#simulate button')
    before, after = map(int, page.inner_text('#forecast').replace('%','').split('→'))
    assert before < after <= 100
    page.locator('#tasks input').first.check()
    review_files = []
    def capture_review(download):
        review_files.append(download.suggested_filename)
    page.on('download', capture_review)
    messages = []
    def decline(dialog):
        messages.append(dialog.message)
        dialog.dismiss()
    page.once('dialog', decline)
    page.locator('#exportLab').press('Enter')
    assert len(messages)==1 and 'unencrypted' in messages[0] and not review_files
    page.once('dialog', lambda dialog: dialog.accept())
    with page.expect_download() as download:
        page.locator('#exportLab').press('Enter')
    page.remove_listener('download', capture_review)
    assert review_files == [download.value.suggested_filename]
    assert 'Keep the review file private' in page.inner_text('#toast')
    report = download.value.path().read_text(encoding='utf-8')
    assert 'Docker' in report and 'demo@example.com' not in report
    assert 'Python · ' in report and 'sales dashboard' not in report and 'Demo User' not in report
    assert page.evaluate("skills('Python,sql@example.invalid')")==['Python']
    page.click('#startTrack')
    page.fill('#company','<b>Example</b>')
    page.fill('#position','Analyst')
    page.fill('#notes','\u200b=PRIVATE_777')
    page.select_option('#stage','Interview')
    page.fill('#due','2025-01-01')
    page.fill('#listingUrl','javascript:alert(1)')
    page.click('#storeEntry')
    assert not page.locator('.tracker-entry').count()
    page.fill('#listingUrl','https://example.org/jobs')
    page.click('#storeEntry')
    page.wait_for_selector('.tracker-entry .late')
    import csv, io
    downloads=[]
    page.on('download',lambda d:downloads.append(d.suggested_filename))
    page.once('dialog',lambda d:d.dismiss())
    page.click('#downloadStatus')
    for selector in ('#downloadStatus','#downloadCSV'):
        page.once('dialog',lambda d:d.accept())
        with page.expect_download() as download:
            page.click(selector)
        body=download.value.path().read_text(encoding='utf-8')
        fields=list(csv.DictReader(io.StringIO(body)))
        assert len(fields)==1
        if selector=='#downloadStatus':
            assert fields[0]==dict(stage='Interview',appliedOn='',interviewOn='',due='2025-01-01')
            assert all(x not in body for x in ['PRIVATE_777','Example','Analyst','example.org','Docker'])
        else:
            assert fields[0]['notes']=="'\u200b=PRIVATE_777" and fields[0]['company']=='<b>Example</b>'
    assert downloads==['application-status.csv','applications.csv']
    print('Passed cancelled CSV, reduced columns, formula prefix and full export')
    page.locator('.pipeRow').first.press('Enter')
    assert page.input_value('#filterStage')=='Interview'
    page.locator('.pipeRow').first.click()
    assert page.input_value('#filterStage')=='All stages'
    assert '<b>Example</b>' in page.inner_text('#entries')
    assert 'Example</b>' not in page.evaluate('JSON.stringify(localStorage)')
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
    page.locator('#trackNav').press('Enter')
    assert page.get_attribute('nav [aria-current="page"]', 'id') == 'trackNav'
    page.wait_for_selector('.tracker-entry')
    assert page.evaluate('document.body.scrollWidth') <= 390
    page.select_option('#filterStage','Offer')
    assert not page.locator('.tracker-entry').count()
    page.select_option('#filterStage','Interview')
    page.click('.tracker-entry button:has-text("Analyze listing")')
    assert page.locator('#tasks input').first.is_checked()
    assert page.evaluate('document.body.scrollWidth') <= 390
    page.click('#trackNav')
    page.click('.tracker-entry button:has-text("Edit")')
    page.select_option('#stage','Offer')
    page.click('#storeEntry')
    page.wait_for_selector('.tracker-entry .late',state='detached')
    assert page.locator('.tracker-entry').count()==1
    page.once('dialog', lambda d: d.accept())
    page.click('.tracker-entry button:has-text("Remove")')
    page.wait_for_selector('.tracker-entry',state='detached')
    assert not errors, errors
    page.click('#profileNav')
    # Reproduce a record from before tracker and practice fields existed.
    page.evaluate('''async () => {
      const iv=random(12);
      const payload=encoder.encode(JSON.stringify({profile,bookmarks,raw}));
      const cipher=await crypto.subtle.encrypt({name:'AES-GCM',iv},key,payload);
      localStorage.setItem(account,JSON.stringify({
        salt:pack(salt),iv:pack(iv),data:pack(new Uint8Array(cipher))
      }));
    }''')
    page.click('#logout')
    page.fill('#user','tester@example.com')
    page.fill('#password','test-only-4457')
    page.click('#submit')
    page.click('#skip')
    page.click('#savedNav')
    assert page.locator('article').count()==1
    page.click('#edit')
    assert page.input_value('#p_name')=='Demo User'
    assert not errors, errors
    assert page.evaluate('document.body.scrollWidth')<=390
    page.close()
    print("Passed account, imports, ranking, bookmarks, custom job and mobile checks", url)


def check_build(folder):
    url = "http://127.0.0.1:8765"
    server = subprocess.Popen([sys.executable, "-E", "-s", "app.py"], cwd=folder,
                              stdout=subprocess.PIPE, text=True)
    try:
        # Do not run browser actions against another process already on this port.
        if server.stdout.readline().strip() != "RoleLens running at " + url:
            raise RuntimeError("Packaged server did not acquire the loopback address")
        print("Testing extracted local web ZIP")
        for _ in range(60):
            try:
                urlopen(url,timeout=1).close()
                break
            except OSError:
                sleep(.5)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=shutil.which("google-chrome") or shutil.which("chromium"))
            check_cloud_callback(browser, url)
            check_tabs(browser,url)
            check_tabs(browser,Path("RoleLens-Pro.html").resolve().as_uri())
            check(browser,url)
            check(browser,Path("RoleLens-Pro.html").resolve().as_uri())
            browser.close()
    finally:
        server.terminate()
        server.wait()
        server.stdout.close()


if __name__ == "__main__":
    with TemporaryDirectory(prefix="RoleLens web ") as tmp:
        folder = Path(tmp) / "नमूना runtime"
        with ZipFile(build(tmp)) as bundle:
            bundle.extractall(folder)
        check_build(folder)
