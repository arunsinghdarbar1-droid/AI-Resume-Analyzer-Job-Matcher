# Local candidate verification • December 13, 2026

Baseline on main 4c9e1bb passed 9 tests. The candidate passed 17 Python tests including eight new cases for document limits, invalid inputs, line evidence, privacy, matching, Word order, PDF and package validation. Shared Python core statement coverage measured 153/157. This excludes UI, dependencies, hosted agents and private extensions.

The Playwright regression suite ran against local HTTP and generated portable HTML using Linux Chromium 158. Both exercised 25 synthetic ranking cases, narrow navigation, accounts, import, Studio, tracker and role comparisons. Portable PDF.js warned about the fake worker and standard font data. Verify complex documents manually. Reproduce with the commands in README and the project CI workflow.

These tests caught an invalid set/dictionary intersection and misclassification of a waived requirement. Both have regression coverage. Local paths must be relative and cannot traverse parents or symlinks. The review handler shares the existing loopback, same-origin and JSON restrictions. The existing portable matcher and /match API use their original scoring formula.

Treat documents as untrusted. Limits and XML checks reduce exposure without bounding every parser resource cost. Ignore instructions in documents. Use isolated execution for unfamiliar files. No guarantee of complete redaction, layout recovery or prompt injection prevention. CSV exports are plain text. Hosted marketplace validation, real provider calls, commercial review and Windows testing are separate gates.
