# StraitAI academic analytics

27 December 2026 · `feature/better-ui-implementation` · Second design pass

The comparison starts with the preserved, uncommitted 150-test redesign. The supplied attachment contained the written brief only. Its layout and palette guided the work. Matching the reference image remains unverified.

## Design and scope

The previous roster made instructors scan every row to see what was missing. Mapping lists made gaps hard to spot. Students needed to connect grades and weights across separate sections. The new light navigation and shared score components make these relationships visible at the point of use.

- **Instructor** — Each existing assessment has a Gradebook with a distribution, completion count, sticky headers, anchored names, local search and status filtering. The summary describes the entire roster even during filtering. A single assessment is available per request. Averages and class outcome performance stay in the course report. The saved-grade preview stays separate from editable input.
- **Mappings and import** — The matrices reuse available form choices and existing edit links. Dashes mark absent relationships. Department review stays read-only. CSV upload, preview, validation and confirmation reflect the existing server states. Valid rows and errors carry text labels.
- **Student** — The term filter applies to courses. Program outcomes span enrolled terms. Expand a result to inspect the supplied source scores, weights, weighted products, excluded inputs and totals. Contribution bars scale each product against the supplied weighted sum when positive. No score is computed in the browser.
- **Department and administration** — Authorized staff links remain in the dashboard. The report compares program averages to an optional target and lists mapped courses. Exact comparisons drive target labels. No student target, institutional ranking or cross-course aggregate was inferred.
- **Accessibility** — A zero has its own number. Missing grades read **Not entered** and unavailable outcomes read **No data**. Keyboard controls and focusable scroll regions accompany numeric labels. Small screens stack details, keep the student number with the name and scroll wide matrices locally. The 150–210 ms effects honor reduced motion. A4 reports retain labels and numbers in grayscale.
- **Engineering** — Shared template partials, tokens, local SVG and optional JavaScript separate rendering from workflows (CSE 311). The existing form contracts, CSRF, hidden fields, permissions, database access, mapping rules, calculations, validation, transactions and locking remain intact (CSE 321). No new framework, external asset request, migration, build step or CI change.

### Color and interpretation

Indigo `#4338CA` anchors actions. Violet `#7C3AED`, periwinkle `#6366F1`, emerald `#059669`, orange `#F97316` and raspberry `#DB2777` encode 90+, 80–<90, 70–<80, 60–<70 and <60 respectively. These are descriptive bands. The department target is independent and uses the unrounded average. Lime `#84CC16` is reserved. Surfaces use lavender `#EEF2FF`, cloud `#F8FAFC` and white `#FFFFFF`. Graphite `#172033`, slate `#64748B`, darker muted text `#58667E` and silver borders `#E2E8F0` complete the base palette.

## Verification

Local Python 3.12.14, Django 5.2.20, PostgreSQL 16.16 and Chrome 159. Synthetic demo data and a second, 24-student roster were isolated from the application database.

| Check | Observed result |
| --- | --- |
| `python manage.py test` | 150/150 before in 10.280 s. 154/154 on the feature checkout in 11.364 s. Four added tests cover band boundaries, absent values, a zero target and contribution precision. |
| `check`, `makemigrations --check --dry-run`, `collectstatic --noinput` | No issues or migration changes. 136 assets copied and 2 unchanged. All 10 requested StraitAI assets returned 200 with hashed URLs and debug off. |
| SQL capture | 21 authenticated GET routes matched individually on both datasets. Each set totaled 270 before and 270 after. Gradebook 8, student dashboard 11, course and department reports 13 each. |
| Layout | 36 pages at 320, 390, 768, 1024, 1280 and 1440 CSS pixels on each dataset. No page overflow in 432 checks. |
| Accessibility | axe-core 4.10.3 found no violations under the selected WCAG A/AA rules on 36 pages at 390 and 1280 px on the standard fixture and at 1280 px on the larger fixture. Five dark admin views and validation states also passed. Tested keyboard navigation, reduced motion and core links with new scripts blocked. |
| Browser workflows | Verified all four roles, access denials and logout, creation of a term, course, offering and enrollment, term and section filtering, both mapping saves, duplicate LO validation and score drill-down. |
| Grades | A CSV score of 101 was rejected. Valid preview left data unchanged until confirmation created one grade and retained one. Manual saves of 0 and 75 produced the expected display and a final midterm average of 82.5. Verified PO scores 85.0 and 82.9 and weighted sum 254.857143 on the standard fixture before edits. |
| A4 | Checked seven documents totaling 14 pages, covering both student examples, course and department reports. Verified page size, text bounds, key values, exclusions, target labels and absence of navigation and filters. |

The original anonymous `/admin/login/` HTTP 500 remains outside this UI change. The superuser flow was verified through `/accounts/login/` and **Open administration**. Automated checks do not establish full accessibility compliance. Safari, Firefox, assistive technology, physical devices and printers, and remote CI were not exercised.

## Changed files

- `academics/static/straitai/` — `admin.css`, `analytics.css`, `app.css`, `charts.js`, `icons.svg`, `mark.svg`, `matrix.js`, `roster.js`, `tabs.js`.
- `templates/` — Base, instructor navigation, login, import, course and department reports, print styles, academic workspaces, grade and mapping views, outcome details, and shared banner, ring, distribution, import steps, score and calculation path partials.
- `academics/test_analytics_ui.py` — Four new presentation tests.
- `docs/ux/` — This note and ten synthetic screenshots in `analytics/`. The [previous review](ui-redesign.md) and its screenshots remain unchanged.

## Matched screenshots

| Screen | Previous redesign | Academic analytics |
| --- | --- | --- |
| Instructor Gradebook | [Before](analytics/before/gradebook.png) | [After](analytics/after/gradebook.png) |
| Learning outcome to program outcome | [Before](analytics/before/program-map.png) | [After](analytics/after/program-map.png) |
| Student dashboard | [Before](analytics/before/student.png) | [After](analytics/after/student.png) |
| Department performance | [Before](analytics/before/report.png) | [After](analytics/after/report.png) |
| Mobile score calculation | [Before](analytics/before/mobile-calc.png) | [After](analytics/after/mobile-calc.png) |
