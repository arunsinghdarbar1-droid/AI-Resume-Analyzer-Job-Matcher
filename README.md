# RoleLens — Resume Analyzer & Job Matcher

[![RoleLens tests](https://github.com/arunsinghdarbar1-droid/AI-Resume-Analyzer-Job-Matcher/actions/workflows/rolelens.yml/badge.svg?branch=main)](https://github.com/arunsinghdarbar1-droid/AI-Resume-Analyzer-Job-Matcher/actions/workflows/rolelens.yml)

A personal job-search workspace by Arun Singh Panwar. Create a local account or try the temporary demo. Import a trusted text PDF (up to 20 pages), DOCX or TXT up to 3 MB. Check the extracted fields, add your preferences, and choose **Save & find matches**. You can filter, bookmark, print and compare roles with a real job description.

## Start

- Windows with Python 3.10–3.13: run Start.bat. The first setup downloads packages.
- Other systems: create a Python virtual environment, run `python -m pip install -r requirements.txt`, then `python app.py` and open http://127.0.0.1:8765.
- Portable edition: run `npm install --ignore-scripts --no-save --no-package-lock pdfjs-dist@5.6.205`, then `python build_offline.py`. Open RoleLens-Pro.html in a current Chrome browser. Keep the same browser, file name and location for returning sign-ins. The generated file bundles Mozilla PDF.js and its Apache license.

## How it works

The UI extracts common English headings and field patterns, then ranks 12 illustrative role descriptions using listed-skill overlap (70%) and pairwise TF-IDF cosine similarity (30%). Without recognized role skills only text similarity counts. The browser uses the editable career fields, falling back to raw text when empty. Contact fields are excluded from the structured matching input. The original Python /match API remains available for the six baseline roles. The local /extract endpoint reads PDF text. The portable build parses files in the browser.

These scores measure wording, not hiring odds. Verify inferred fields, particularly multi-column content. No OCR, recruiter contact, live job feed or employer referrals. LinkedIn and Indeed searches open only when selected and include role, work preference and location if provided.

## Privacy

Local accounts encrypt profile data and resume text with AES-GCM and a PBKDF2-derived key. This is a single-device personal app, not a hosted identity provider. No email verification or password reset. Use a unique password and a trusted device. Clearing site data may erase access. The local server and portable version use separate browser storage. Demo data lasts until reload. Use Delete local account to remove the stored record. Avoid printing private information on shared devices. Never commit real resumes or expose the server publicly.

## Tests

Run `python -m unittest -v`. Build the portable edition first for browser tests. Install Playwright and reportlab alongside the base dependencies and run `python browser_test.py` with Google Chrome available and port 8765 free. CI tests both versions with synthetic documents.

[MIT license](LICENSE)
