# StraitAI demo rehearsal

Use the [setup and synthetic fixture](../../README.md#synthetic-demo) on a fresh local PostgreSQL database. Run migrations and `seed_demo`, then set a local password interactively for each of the four demo accounts with `python manage.py changepassword USERNAME`. Use separate browser profiles or sign out between roles. Keep the browser on loopback and use only the synthetic records.

Start from a fresh fixture for every full run. A repeat seed detects conflicting edits. The demo changes DEMO002's midterm, so use a new disposable database before repeating the import.

## Speaking order and live sequence

| Speaker | Action | Expected result |
| --- | --- | --- |
| Faruk | Sign in as `demo_head`. Open **Review program outcome mappings**, then **Department performance report**. Set target 80 and apply. | Fall 2026 includes two students. PO 1 is strongest at 85.0. PO 3 is weakest at 72.0 and below target. Each has one scored student. |
| Begüm | Sign in as `demo_instructor`. Open **Course performance report** for CSE311. Return to the workspace and open **Assessments**, **Grades for Midterm** and **Import grades from CSV**. | The midterm and project averages are 90.0 and 80.0. The two learning outcomes are 86.0 and 82.9. |
| Berkay | Preview the invalid CSV below. Correct the score and preview again. Confirm the valid batch. | Row 3 fails validation in the first preview. The second preview creates one grade and leaves one unchanged. |
| Begüm | Return to **Assessment grades**. Edit DEMO002's midterm from 70 to 75 and save. | The roster shows 75.00. Elif's grade stays at 90.00. |
| İpek | Sign in as `demo_elif`. Open **My outcomes**, expand PO 1 and follow LO 1. Open **Printable report** and save its URL for the access check. | The breakdown shows 254.857143 ÷ 3 ≈ 85.0. The A4 report contains the two CSE311 grades and all 11 outcomes. |
| İpek | Sign out, then sign in as `demo_student`. Open the printable report and try Elif's URL. Return to the dashboard, sign out and retry the URL. | The second student sees 75.00 and 72.00. Elif's URL returns 404 for the other student and redirects an anonymous visitor to login. |

## CSV inputs

Invalid preview

```csv
student_number,score
DEMO001,90
DEMO002,101
```

Valid preview

```csv
student_number,score
DEMO001,90
DEMO002,70
```

## Automated rehearsal record

On 27 December 2026, Chromium exercised the sequence above against `develop` at `56c59d9` on PostgreSQL 16.16. The browser signed in through the normal login form, navigated the role dashboards, uploaded both CSV inputs, saved the grade edit and rendered the student's A4 report. The access checks returned 404 and a login redirect as expected.

The first browser run stopped after the 404 because the rehearsal script tried to use a sign-out control on the error page. The successful rerun used a fresh database and returned to the dashboard before signing out. This records a browser rehearsal. The team still needs to rehearse the spoken handoffs and confirm the demo slot.
