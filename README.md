# RoleLens — AI Resume Analyzer & Job Matcher

[![RoleLens tests](https://github.com/arunsinghdarbar1-droid/AI-Resume-Analyzer-Job-Matcher/actions/workflows/rolelens.yml/badge.svg?branch=main)](https://github.com/arunsinghdarbar1-droid/AI-Resume-Analyzer-Job-Matcher/actions/workflows/rolelens.yml)

A local Python app that compares one resume with six illustrative role descriptions and an optional job listing pasted by the user. Built by Arun Singh Panwar.

## Run
Use Python 3.10–3.13. On Windows double-click Start.bat. The first setup needs internet for packages. Alternatively, inside a virtual environment run:

```sh
python -m pip install -r requirements.txt
python -m unittest -v
python app.py
```

Open http://127.0.0.1:8765 and choose **Try sample** or upload a resume. **Save report** exports a plain-text summary. Stop with Ctrl+C.

## Method
- Extract text with pypdf or python-docx, including Word tables. TXT uses UTF-8.
- Normalize aliases and match a curated vocabulary with explicit boundaries so JavaScript does not imply Java.
- Fit scikit-learn TF-IDF on each document pair with unigrams and bigrams. The dot product of L2-normalized vectors gives cosine similarity.
- Score = 70% fraction of recognized job skills mentioned + 30% text similarity. Without known job skills only text similarity is used. Weights are heuristic and uncalibrated. Adding a job leaves existing rankings relative to each other unchanged.

## Scope and privacy
Use trusted local files up to 3 MB. No OCR, encrypted PDFs, job scraping or cloud inference. Reports omit the raw resume. The server processes documents in memory without a database. Keep the server on loopback and never commit real resumes. Keyword mentions can miss synonyms, context, negation, experience level and proficiency. Use this for self-review only. A match score is not an ATS score or a hiring prediction.

## Example
Paste the following fictional resume and target job, then select **Analyze matches**.

| Input | Text |
| --- | --- |
| Resume | Built a Python dashboard using SQL and Excel. |
| Job | Python, SQL, Excel and Tableau |

The custom role shows three skills on line 1 and flags Tableau as missing. Line numbers refer to extracted text, which may differ from the layout of a PDF or Word document. The saved report includes evidence line numbers without copying the source lines.

## Verification
The workflow runs unit tests with coverage and a Chrome smoke test on pushes and pull requests. The browser test uses a synthetic PDF, checks the ranking and skill evidence, downloads the report and checks mobile width. To reproduce it on Linux with Google Chrome installed, install playwright and reportlab alongside the app requirements and run `python browser_test.py` with port 8765 free.

## License
[MIT](LICENSE)
