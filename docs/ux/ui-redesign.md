# StraitAI interface review

27 December 2026 · `feature/better-ui-implementation` · Compared with clean checkout `29dfc73`.

## What changed

The original screens repeated inline styles. The header gave little context about the active role or course. Long mapping lists separated weights from their meaning, and assessment lists placed grades and actions in the same line. The report and outcome pages used separate styles for similar tables.

| Area | Design decision and reason |
| --- | --- |
| Sign-in and workspace | A local bridge illustration and wordmark identify StraitAI. Navy navigation shows the role and active page. The login form retains the username on failure and leaves the password empty. Access errors avoid exposing the requested record. |
| Department head and superuser | Staff heads can reach existing term, course, offering, enrollment and program outcome lists directly. A Django admin override shares the identity and improves tables, forms and focus while retaining native controls and permissions. |
| Instructor | Course navigation follows the current offering. Reusable editors keep feedback with the fields. Linked outcomes sit beside their contribution weight. A small optional script repeats the selected LO and PO descriptions in full when native controls truncate them. |
| Grades and CSV | Separate student, grade and action columns keep roster actions clear. The entry preview identifies saved scores. Rejected rows, a valid preview and the confirmed counts have distinct text and status treatments. |
| Student | A term filter sits with course grades, separate from all-term program results. Native disclosures connect program scores to learning outcomes, assessment contributions, exclusions and totals. The profile keeps its existing fields. |
| Reports | Text and meters show scores out of 100. A recorded zero has a numeric value. Missing grades read **Not entered** and unavailable outcomes read **No data**. Department comparisons use unrounded values. Print rules hide controls, repeat headings and keep calculations together where space permits. |

The keyboard path includes a skip link, visible focus, labeled controls and focusable regions for wide tables. Course tabs wrap, editors stack and breakdown cells show their labels on narrow screens. Short transitions run only when reduced motion is off.

## Engineering scope and files

- **CSE 311** — Template inheritance, shared CSS variables, common fields and score components separate presentation from workflow code. Five new regression tests in `academics/test_ui.py` cover role links, denial, stale-score form context, zero versus absent grades and admin controls. Existing tests are unchanged.
- **CSE 321** — Existing views supply the data. Forms still submit their original parameters, CSRF tokens, signed import token and original score. No model, migration, query, permission, URL, calculation, CSV service, transaction, lock, deployment or CI changes were made.
- **Templates** — Updated `templates/base.html`, `403.html`, `registration/login.html`, `grade_import/import.html`, every existing template in `templates/academics/` and `templates/reports/`. Added `404.html`, `admin/base_site.html`, `reports/print_button.html`, three role layouts in `workspace/` and banner, brand, editor, icon and score partials in `shared/`.
- **Static assets** — `academics/static/straitai/` contains `app.css`, `admin.css`, `mapping.js`, `icons.svg`, `mark.svg` and `strait.svg`. No new runtime dependency or build step.
- **Evidence** — This file and the paired screenshots in `docs/ux/redesign/`.

## Verification

Python 3.12.14, Django 5.2.20 and PostgreSQL 16.16 ran locally against a disposable database. The baseline used an archive of the verified commit. The final run used the feature checkout. Use [the documented environment](../../README.md#local-setup) and collect static files before testing, as in CI.

| Command or check | Observed result |
| --- | --- |
| `python manage.py check` and `python manage.py makemigrations --check --dry-run` | Zero issues and no changes detected before and after. |
| `python manage.py migrate --noinput` and `python manage.py seed_demo` | Fresh database migrated and seeded. Added a synthetic superuser for browser checks. |
| `python manage.py collectstatic --noinput` | 127 files before and 133 after. All six new assets loaded with hashed URLs via WhiteNoise. |
| `python manage.py test` | 145/145 baseline in 10.530 s. The new tests exposed the missing UI elements on the original templates. Final suite passed 150/150 in 10.963 s, including access, calculations, stale writes, concurrency and query budgets. |
| SQL capture with Django test client | Identical counts for 21 authenticated GET routes before and after. The course and department reports used 13 queries each. |
| `python manage.py runserver 127.0.0.1:18493 --noreload --nostatic` | Started successfully. Chrome 159 used the normal login, CSRF and logout flow on loopback. The final browser pass used debug off and disabled local HTTPS redirection. |
| Responsive and accessibility | 36 pages at 320, 390, 768, 1024, 1280 and 1440 CSS pixels. No horizontal page overflow on the final 216 checks. The final axe-core 4.10.3 desktop scan reported no violations under the selected WCAG A/AA rules. Also checked keyboard skip, outcome disclosures and drill-down links. |
| A4 browser printing | Verified both synthetic student examples (2 and 3 pages), course (1 page) and department (2 pages). Scores and coverage remained visible. Navigation and form controls were absent. |

The initial visual pass exposed a narrow roster overflow, split print headings, weak admin link differentiation and small controls. These were corrected and rechecked. Browser checks created a term, course, offering and enrollment, verified assignment and term filtering, edited both mapping types, rejected a duplicate LO, downloaded the CSV header and rejected 101. A valid preview left grades unchanged until confirmation. Confirmation created one grade and left one unchanged. Editing that grade to zero and then 75 produced the expected 82.5 midterm average. Student isolation, denied grade access and the post-logout redirect were verified.

## Limitations and follow-up

Direct anonymous access to `/admin/login/` returned HTTP 500 **before** the redesign. The admin permission code tries to look up a department with an anonymous user before rendering the template. That backend issue remains out of scope. For the tested superuser route, sign in at `/accounts/login/` and use **Open administration** on the access-denied page. A superuser without an academic role still has no academic dashboard.

The browser checks used synthetic data in Chrome on macOS. Check Safari, Firefox, physical devices, assistive technology and institutional printers separately. Automated checks cannot establish full accessibility conformance. Remote CI and team review remain pending.

## Before and after

The screenshots use matching synthetic data. Desktop captures are 1440 × 960 and the expanded calculation is 390 × 844.

| View | Original | Redesigned |
| --- | --- | --- |
| Student dashboard | [Before](redesign/before/student.png) | [After](redesign/after/student.png) |
| Sign in | [Before](redesign/before/login.png) | [After](redesign/after/login.png) |
| Mobile calculation | [Before](redesign/before/calculation.png) | [After](redesign/after/calculation.png) |
| Assigned courses | [Before](redesign/before/instructor.png) | [After](redesign/after/instructor.png) |
| Program outcome mapping | [Before](redesign/before/mapping.png) | [After](redesign/after/mapping.png) |
| CSV validation | [Before](redesign/before/csv.png) | [After](redesign/after/csv.png) |
| Department workspace | [Before](redesign/before/department.png) | [After](redesign/after/department.png) |
| Department performance | [Before](redesign/before/report.png) | [After](redesign/after/report.png) |
| Enrollment administration | [Before](redesign/before/admin.png) | [After](redesign/after/admin.png) |
| Superuser administration | [Before](redesign/before/superuser.png) | [After](redesign/after/superuser.png) |
