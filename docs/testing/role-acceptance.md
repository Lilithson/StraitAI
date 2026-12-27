# Release acceptance by role

[TECH-06 #20](https://github.com/Lilithson/StraitAI/issues/20) covers REQ-06, REQ-07, REQ-08, REQ-16 and REQ-20. The acceptance run on 27 December 2026 used [develop at 49a39c0](https://github.com/Lilithson/StraitAI/commit/49a39c0) with the staged cross-workflow regression test. The application ran locally on Django 5.2.20 and PostgreSQL 16.16. The database reported `read committed`.

## Setup

Use a fresh disposable PostgreSQL database and the [README setup](../../README.md#local-setup). Run migrations and `seed_demo`. Set local passwords interactively for the four synthetic accounts. The browser run used a loopback WSGI server and headless Chromium with normal login, CSRF and logout handling.

For the isolation checks, add a second department with code BIO, a separate staff head, an instructor in the Instructor group, and a student in the Student group. Assign BIO001 to BIO101 in the existing Fall 2026 term. Create a Biology exam with a weight of 100 and a score of 97. Add one BIO program outcome. The resulting fixture has seven accounts and four initial grades. The CSE fixture retains its original two courses, three enrollments and eleven program outcomes.

## Observed browser results

| Role | Action | Result |
| --- | --- | --- |
| CSE department head | Review mappings and the enrollment list. Set the department report target to 80. | Only CSE records appeared. All 11 outcomes were listed. PO 1 was strongest at 85.0. PO 3 was weakest at 72.0 and below target. |
| Department heads | Open the other department's report. The CSE head also opens the BIO mappings and attempts grade entry and a POST to the CSV endpoint. | Foreign reports and mappings returned 404. Grade entry and import returned 403. The BIO head could open the BIO report. |
| CSE instructor | Open the CSE311 course report and midterm roster. Try BIO's report, grade entry and CSV routes. Substitute a CSE321 enrollment or assessment in a CSE311 grade URL. | The assigned report showed 90.0 and 80.0 for the assessments and 86.0 and 82.9 for the LOs. The roster excluded BIO001. Foreign and cross-offering requests returned 404, including write requests. |
| BIO instructor | Attempt to open or edit the CSE311 midterm and submit a CSE import. Check the Biology exam. | The CSE requests returned 404. The instructor could open the assigned grade, which remained 97.00. |
| Students | Open the dashboards for DEMO001, DEMO002 and BIO001 and the two CSE student reports. Try another student's report URL and instructor POST routes. | Each student saw only their own courses. Foreign reports returned 404. Student grade and import POSTs returned 403. Elif's request for the department report returned 404. |
| Anonymous visitor | Sign out and reopen Elif's report. | The browser redirected to login. |

## Grade entry and CSV sequence

Starting with the CSE311 midterm roster, download the template. The header was `student_number,score`. For each batch below, use the header followed by the two rows in the order shown. The preview is read-only.

| First row | Second row | Observed result |
| --- | --- | --- |
| DEMO001,55 | DEMO002,101 | Row 3 failed score validation. |
| DEMO001,55 | DEMO001,60 | Duplicate student number. |
| DEMO001,55 | BIO001,70 | Student outside the offering. |

All three previews withheld confirmation. The roster still showed 90.00 for DEMO001 and **Not entered** for DEMO002.

1. Preview `DEMO001,55` and `DEMO002,70`. Keep the preview open and edit DEMO001's score to 88 in another tab. Submit the original preview. The roster retained 88.00 and DEMO002's grade remained blank.
2. Preview `DEMO001,90` and `DEMO002,70`. Confirm the batch. The result showed one created, one updated and zero unchanged.
3. Edit DEMO002's midterm from 70 to 75. The course report now shows 82.5 for the midterm. The project remains at 80.0 with one missing grade.
4. Open Elif's **My outcomes** and follow PO 1 to LO 1. The weighted products were 54 and 32. The program numerator was 254.857143 and the denominator was 3. The two-page A4 report showed all 11 outcomes, grades 90.00 and 80.00 and no foreign course.
5. Open the second student's report. It showed the midterm at 75.00 and the CSE321 quiz at 72.00. The missing project was marked **Not entered** and excluded from the weighted calculation.

The final database contained exactly five grades. DEMO001 retained 90 and 80. DEMO002 had 75 and 72. BIO001 retained 97. After the edit, the department calculation returned PO 1 at approximately 79.97619 with two scored students and one partial result. PO 3 remained 72 with one scored student and one missing result.

## Automated verification

The [grade import tests](../../academics/test_grade_import.py) now include a cross-workflow check. A manual grade edit invalidates an earlier CSV preview, and a confirmed import invalidates an earlier manual grade form. The test asserts that each rejected write preserves the winning values.

```text
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate --noinput
python manage.py test academics.test_grade_import academics.test_grades academics.test_access academics.test_student_report academics.test_course_report academics.test_department_report academics.test_demo outcomes.test_breakdown
python manage.py test
```

Fresh migrations, Django checks and migration drift checks passed. All 68 focused tests and all 145 tests in the full suite passed on PostgreSQL 16.16. No product regression surfaced in the tested scenarios. The release candidate still needs its own verification under [#21](https://github.com/Lilithson/StraitAI/issues/21).
