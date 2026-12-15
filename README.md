# RoleLens — Resume Analyzer & Job Matcher

[![RoleLens tests](https://github.com/arunsinghdarbar1-droid/AI-Resume-Analyzer-Job-Matcher/actions/workflows/rolelens.yml/badge.svg?branch=main)](https://github.com/arunsinghdarbar1-droid/AI-Resume-Analyzer-Job-Matcher/actions/workflows/rolelens.yml)

A personal job-search workspace by Arun Singh Panwar. Create a local account or try the temporary demo. Import a trusted text PDF (up to 20 pages), DOCX or TXT up to 3 MB. Check the extracted fields, add your preferences, and choose **Save & find matches**. You can filter, bookmark, print and compare roles with a real job description.

## Start

To build the local server ZIP from a checkout with PyYAML installed, run
`python tools/build_web.py`. Extract `dist/RoleLens-Local-Web-v1.4.2-rc1.zip`
into a fresh folder and follow START-HERE.txt. This package includes the
loopback server and its web assets. Install dependencies separately.
The browser suite runs the server from an extracted ZIP and also checks
the independently built portable HTML.

- Windows with Python 3.10–3.13: run Start.bat. The first setup downloads packages.
- Other systems: create a Python virtual environment, run `python -m pip install -r requirements.txt`, then `python app.py` and open http://127.0.0.1:8765.
- Portable edition: run `npm install --ignore-scripts --no-save --no-package-lock pdfjs-dist@5.6.205`, then `python build_offline.py`. Open RoleLens-Pro.html in a current Chrome browser. Keep the same browser, file name and location for returning sign-ins. The generated file embeds Mozilla PDF.js, standard fonts and their license notices. PDF text extraction uses a local module worker with a 15-second deadline. For unsupported fonts or layouts, review the extracted fields or paste verified text. The browser accepts UTF-8 TXT and simple DOCX with up to 1,500 paragraphs.

## Try a complete job search

1. Choose **Explore demo** or save your own profile. Under **Jobs**, paste a posting such as “Python and Docker” and compare it.
2. Select **Compare roles**. Use **Swap** to change which role drives the evidence review and practice checklist. A skill listed only in Skills may deserve a concrete project example.
3. Select missing skills in the simulator to see how coverage could change with text similarity held fixed. This preview leaves your profile unchanged. Download the plain-text review for offline practice.
4. Track an opening by entering the company, title, stage and optional deadline, notes, URL or posting. **Tracker** shows follow-ups using your device date. Offers and closed applications leave the reminder count. Reminders appear inside the app only.
5. Use **Analyze listing** on a saved description to revisit the comparison. Signed-in accounts keep openings and practice steps encrypted alongside the profile. Downloaded reviews are unencrypted. Demo entries are temporary.

## How it works

The UI extracts common English headings and field patterns, then ranks 12 illustrative role descriptions using listed-skill overlap (70%) and pairwise TF-IDF cosine similarity (30%). Without recognized role skills only text similarity counts. The browser uses the editable career fields, falling back to raw text when empty. Contact fields are excluded from the structured matching input. The original Python /match API remains available for the six baseline roles. The local /extract endpoint reads PDF text. The portable build parses files in the browser.

These scores measure wording, not hiring odds. Verify inferred fields, particularly multi-column content. The portable edition has no OCR or live feed. The local server offers optional OCR and Greenhouse lookup. Neither contacts recruiters. LinkedIn and Indeed searches open only when selected and include role, work preference and location if provided.

## Privacy

Use one tab per local profile. Saving changes or deleting that profile signs out other open copies in the same browser storage area. Unsaved edits there can be lost. Web Locks serialize writes where supported. Other browsers have a last-moment record check only. A local deletion leaves any separate cloud backup and downloaded files intact.

Local accounts encrypt profile data and resume text with AES-GCM and a PBKDF2-derived key. This is a single-device personal app, not a hosted identity provider. No email verification or password reset. Use a unique password and a trusted device. Clearing site data may erase access. The local server and portable version use separate browser storage. Demo data lasts until reload. Use Delete local account to remove the stored record. Avoid printing private information on shared devices. Never commit real resumes or expose the server publicly.

## Tests

Run `python -m unittest -v`. Build the portable edition first for browser tests. Install Playwright and reportlab alongside the base dependencies and run `python browser_test.py` with Google Chrome available and port 8765 free. CI tests both versions with synthetic documents.

[MIT license](LICENSE)

## Ranking regression checks

Run `python -m unittest test_ranking -v` for the API. The Chrome suite above runs the same fixtures against both app builds, plus six browser-only roles. All examples are synthetic. Each role must lead outright. Skill and custom cases require exact sets, stable sample rankings after inserting a posting, and similarity-only scoring for an unknown vocabulary.

| Cases passing | Baseline b92b271 | Updated |
| --- | ---: | ---: |
| First choice, API / browser | 6/6 and 12/12 | 6/6 and 12/12 |
| Skill sets | 5/9 | 9/9 |
| Custom postings | 1/4 | 4/4 |

The comparison uses Python and the browser ranking functions run in Node. The fixes cover Python3, ReactJS and K8s aliases, dotted framework names and specific phrases like “go-live” and “the rest of”. Unseen phrases can still be ambiguous. These targeted tests measure regression coverage only. They cannot predict real hiring outcomes.

## Career Studio

Save a profile, then open Studio. Pick a target, generate an editable resume and print to PDF. Practice four interview prompts and download a text summary of cues and follow-ups. The report omits answers and profile fields. Clear practice, change the target or reopen Studio to reset the session. Cues cannot verify technical correctness. Nothing is sent automatically. Drafts are temporary. The portable HTML supports these offline tools.

### Optional Windows services

Extract the complete folder. Start.bat installs requirements in a virtual environment. The launcher tries the Windows py launcher or python on PATH. It opens the browser only after binding port 8765. If browser launch fails, use http://127.0.0.1:8765 only after seeing the RoleLens running message. If the port is busy, close the previous RoleLens terminal or check the conflict before restarting. Use Ctrl+C to stop the server. Use trusted inputs. The single-user server can pause during OCR or AI processing.

- Openings use a Greenhouse board slug. Fetch retrieves up to 500 postings from the public API. Filter by title, skill, department or location. The first 50 filtered entries are ranked and up to 10 shown. Open the original posting to verify eligibility and availability. No scraping or automated applications.
- For scanned PDFs install Tesseract with English data and put tesseract.exe on PATH or set TESSERACT_CMD to its absolute path. Restart the launcher. Choose Scanned PDF on Profile. Use 1–5 pages up to 3,000,000 bytes. The local server checks all page sizes before OCR and stops after a page exceeds the combined 60,000-character or 1,500-line limit. Split long documents before importing. Review recognition errors.
- For local AI install Ollama and run `ollama pull llama3.2:1b`. Keep Ollama running on its default loopback endpoint. ROLELENS_MODEL selects another installed local model. Ask local AI sends your question, role and skill labels to that endpoint. To request a rewrite, build the draft first and ask about your resume. Sharing the draft requires a separate confirmation. Review all generated suggestions.
- Google sign-in and cloud storage are optional. In a dedicated Supabase project run cloud.sql once, enable Google as an Auth provider and configure its OAuth credentials in Supabase. Register the Supabase callback URL in Google and allow http://127.0.0.1:8765/ in Supabase Auth redirects. Set SUPABASE_URL (https://PROJECT.supabase.co without a trailing slash) and SUPABASE_PUBLISHABLE_KEY (sb_publishable_ prefix) in your local environment before launching. Never use a private key. The local server returns two empty fields when either setting is missing or has an unexpected format. If the Google button stays hidden, check the lowercase project host and the publishable key for extra spaces, paths or line breaks. This format check cannot verify the project or credentials. Google verifies identity for cloud access. A separate vault password encrypts data locally. Use Studio to manually replace the cloud backup. Restore on Google login in a fresh browser with the same password. Backups include all saved resume data and applications. Deleting a local profile leaves cloud data intact. Remove the corresponding row in Supabase to delete the backup. Tokens are in memory until reload or expiry.

External services require separate setup and availability. Local accounts remain usable independently. Use synthetic data when testing.

## RoleLens AI Agent • Free v1.0 candidate

For a local evidence review independent of the web server, install PyYAML for the builder, then run the following from this repository.

    python -m pip install PyYAML reportlab
    python tools/build_skill_packages.py
    python -m unittest -v

Extract dist/RoleLens-Free-v1.4.5.zip. Follow its README and try the synthetic resume and job. The builder copies only approved files and validates metadata and archive membership. The agent uses shared Python document parsing and skill recognition. The existing browser matcher remains independent for offline use. The new /review route returns line references and weighted job coverage separately from the legacy /match ranking. Section checks and wording overlap are for self-review only.

Use private, trusted documents locally. The helper needs no model or network. A remote assistant may receive context if you share it. Verify redactions and avoid posting private documents in issues. Commercial extensions are outside this repository.

## Career Studio evidence review

In Studio, select a role and choose Review evidence. The server checks the original import when available, otherwise it constructs sections from saved fields. The portable build gives an unweighted skill check. The tracker records status changes. Choose Status CSV for stages and dates only or Full CSV for all applications including notes and descriptions. Both require confirmation and save unencrypted files. Import columns as text. Dates can identify people. Use fictitious data for demos. Dark mode lasts for the session.

For a printable local review, use --html with the extracted analyzer as described in its README. The evidence table separates first mentions from action lines. Check ambiguous dates manually.

## 1.3.0 verification

Use python tools/build_marketplace.py for the standalone Free agent candidate. In the temporary-script format, analyze.py emits JSON and print_review.py accepts that JSON on standard input. The local ZIP still supports --html. Never interchange these layouts. Use ordinary files in a trusted checkout. Both Free builders reject linked input files and cap total source reads at 500,000 bytes plus one overflow byte. The marketplace builder rejects reserved Windows names, ambiguous paths and filename collisions before replacing an existing ZIP. The Windows and Linux test suites copy scripts into isolated directories before running them. See test_marketplace.py for examples.

Tracker stage bars are keyboard-selectable. Studio filters Greenhouse roles by title, skill, department or location, role type, update window and remote-location wording. Dates describe updates, not first publication. Missing timestamps are excluded from date filters. Check the original opening before relying on a label. The request includes the selected public board slug and connection metadata. The profile stays local. Duplicate URLs use the newest known update timestamp before filtering. Tracking parameters and ordinary page anchors are ignored for deduplication. Job routes beginning with `#/` or `#!/` stay distinct. Script, style and template contents are excluded from description matching. Remote-only results exclude hybrid and on-site location labels.

### Cloud database permissions

New dedicated projects use [cloud.sql](cloud.sql) once. For an existing RoleLens table with the original owner policy, the project administrator can apply just the following transaction after reviewing any custom grants. This replaces direct table grants for the two API roles and PUBLIC. It leaves rows and policies unchanged. Check inherited privileges separately if your project uses custom roles.

```sql
begin;
revoke all on public.rolelens_vaults from anon, authenticated, public;
grant select, insert, update, delete on public.rolelens_vaults to authenticated;
commit;
```

To test locally in a clean checkout with Node 24, install the test dependency with `npm install --ignore-scripts --no-save --no-package-lock @electric-sql/pglite@0.6.3` and run `node tools/check_cloud.mjs`. This uses an in-memory PostgreSQL database and two synthetic identities. It checks effective direct grants, backup replacement, isolation and deletion. Hosted OAuth, inherited roles and service configuration still need separate verification.

### Studio draft review

Build a resume from saved fields, edit it, then select **Review changes**. Compare the removed and added lines against the generated draft. Review new skill mentions and numbers yourself. The comparison ignores line order, treats repeated lines separately and cannot verify facts. Confirm this version before using **Print / Save PDF**. Editing again clears the confirmation. Changing the target or leaving Studio clears draft text, comparison and coach history. These edits do not change your saved profile.

### Job wording in the 1.4.5 agent review

The Python review treats mandatory and must-have skills as required (two points), and nice-to-have skills as preferred (one point). Explicitly waived skills are skipped unless also marked preferred. For example, a Python-only resume earns 2/3 for “Python must-have, SQL preferred”. Check mixed priorities and complex alternatives manually. A posting supports up to 20,000 characters and 800 lines. This score measures wording overlap, not hiring odds. The portable browser ranker is separate.

Work experience accepts YYYY-MM ranges such as 2023-01 to 2024-06. Both months count and overlapping months count once. Check uncertain dates manually. Use month precision instead of exact days.

Use a separate heading for Education, Academic Qualifications, Educational Qualifications, Education History or Academics. This keeps study dates out of work experience. Check the detected sections before using estimates.

Keep each action, skill and verified result together. Separate sentences on one line can now have different evidence strength. Line references are hints for manual review.

Decorated headings such as **Education**, Academic Details and Work History are recognized. Put headings on separate lines or before a colon. Check custom labels and date estimates manually.

Local skill ZIPs use fixed timestamps, owner-only ZIP permission metadata and LF text. Compare archive hashes using the same Python and compression library versions. A rebuild of an earlier timestamped archive may change its hash even if every extracted file matches. Keep each archive with its own checksum manifest.

### Keyboard navigation and comparison exports

Activate a workspace navigation button with Enter to move focus to the new section heading. Tab continues into the section. Comparing a pasted job moves focus to the results count. Match Lab asks before downloading a plain-text review. Cancel leaves the comparison on screen. Keep the downloaded file private and delete it separately when finished.

### Parser dependency notices

Run `python tools/parser_notices.py` in the test environment to inventory license files from the installed PDF and DOCX parser wheels and their support packages. The marketplace test suite checks each nonempty notice against the installed wheel's SHA-256 RECORD entry. CI logs package versions, notice names and checksums so reviewers can compare builds across platforms. Use `--normalize-crlf` to compare text across platforms after the raw checks. Keep the original digests for each platform. A matching RECORD checks local consistency only. It cannot authenticate the publisher or grant redistribution rights. If a package changes, review its notices before updating a release inventory.
