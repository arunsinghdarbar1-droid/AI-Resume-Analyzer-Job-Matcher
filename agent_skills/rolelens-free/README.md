# RoleLens Free v1.4.5 • release candidate
Arun Singh Panwar | Applicant self-review | MIT core

Extract into a dedicated folder. Open a terminal there. Use Python 3.10+ and run the following on Windows.

    python -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    .venv\Scripts\python scripts\analyze.py references\resume.txt references\job.txt

On Linux/macOS use python3 and .venv/bin/python. TXT works with Python alone. The example yields 57% coverage (4/7). Replace the input paths with your own relative files, or invoke the installed script by absolute path from a separate input directory. Use regular files without parent traversal, symlinks or hard links. Do not redistribute a folder containing personal data. To use with a compatible agent, put this complete folder under its skill directory using the frontmatter name. Try “Review the two fictional files in references”. Hosted script access needs verification.

## Interpretation and privacy
Review sections by inclusive extracted line numbers. Coverage uses skill weights 2 required and 1 optional. Structure averages eight Boolean checks. Work dates count unique calendar months for month-level ranges or rough years for year-only ranges. Mixed precision requires review. Partial years, multi-column order, ambiguous wording, OR clauses, unfamiliar skills and claimed outcomes need human review. The parser accepts searchable PDFs through 20 pages, DOCX and UTF-8 TXT, up to 3 MiB, 60,000 characters and 1,500 lines including manual line breaks. Job text is TXT up to 20,000 characters. Use reviewed OCR text for scans. Only process trusted documents in a restricted environment. Limits do not provide sandboxing.

The offline analysis script prints JSON without names, contact values or source passages. It saves nothing automatically. Delete your input copies and any redirected reports yourself. Agent providers may retain data independently. Never send a resume without consent. No external API key required. For help share only version, OS and a fictional reproduction with the creator. No hiring prediction.

Version 1.0.1 groups simple alternatives such as Python or Java into one requirement. Review complex clauses manually. JSON includes earned and possible weights.

### Print a local report
In a terminal from the extracted folder, run python scripts/analyze.py references/resume.txt references/job.txt --html > review.html using an unused output name. In Windows PowerShell 5 use the command in Command Prompt to preserve encoding. Open the report in a browser. Print to PDF if needed. The report contains derived skill data without contact values or original lines. It is unencrypted. Keep it private and delete it when done. The JSON action_line field marks an action verb in a project or work section and does not prove proficiency.

Version 1.3.0 bounds extracted text as it is collected, rejects macro, embedded and complex Word data, and reuses repeated phrases within a single analysis. If a legitimate document is rejected, export a reviewed UTF-8 text copy. This local folder is distinct from the standalone temporary-script edition.

Review mixed claims manually. Common English denials and learning plans are filtered within a line. A later positive statement can supply evidence. Explicit headings such as “Currently learning:” or “No experience with:” suppress following list items until a blank line, recognized section or fresh action. Check indirect wording and unusual headings manually.

### Job wording in the 1.4.5 agent review

The Python review treats mandatory and must-have skills as required (two points), and nice-to-have skills as preferred (one point). Explicitly waived skills are skipped unless also marked preferred. For example, a Python-only resume earns 2/3 for “Python must-have, SQL preferred”. Check mixed priorities and complex alternatives manually. A posting supports up to 20,000 characters and 800 lines. This score measures wording overlap, not hiring odds. The portable browser ranker is separate.

Work experience accepts YYYY-MM ranges such as 2023-01 to 2024-06. Both months count and overlapping months count once. Check uncertain dates manually. Use month precision instead of exact days.

Use a separate heading for Education, Academic Qualifications, Educational Qualifications, Education History or Academics. This keeps study dates out of work experience. Check the detected sections before using estimates.

Keep each action, skill and verified result together. Separate sentences on one line can now have different evidence strength. Line references are hints for manual review.

Decorated headings such as **Education**, Academic Details and Work History are recognized. Put headings on separate lines or before a colon. Check custom labels and date estimates manually.
