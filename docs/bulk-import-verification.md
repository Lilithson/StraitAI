# Bulk import verification and demonstration guide

**28 December 2026 · Local PostgreSQL only · Synthetic records**

The application branch is `feature/admin-bulk-import-and-demo-data`. The clean baseline was `origin/develop` at `aa66184`. The implementation under test was `4804d3f`. The [operator guide](admin-bulk-import.md) includes the file contract, error recovery and production checklist. No production system, deployment, CI job or remote branch was changed.

## Reproduce the demonstration

Obtain the separate `StraitAI-Synthetic-Demo.zip` from the team. Extract it and open `START-HERE.html` locally. The workbook is a review copy of the full package. Use CSVs for upload. All people, course configurations and results are fictional. These files are unsuitable as official outcome definitions or academic records.

1. In a clean, isolated, migrated instance with static assets and a separately provisioned superuser, start with `01_trial`. Skip all existing demo and outcome seeding commands. Follow `reference/admin_order.csv` from top to bottom, one preview and confirmation per file.
2. Check all 13 batches and the account restrictions. Provision `trial.i01` securely. In LAB101, Spring 2026, import Programming assignment and Software project, then the Programming assignment correction using `reference/grade_order.csv`. Expect five grades. LAB002 moves from 0.00 to 2.25 and LAB003 has no project grade. Replaying the correction should show one unchanged and no new event.
3. Only after the trial passes, use **another clean instance** for `02_full`. Both packages define term 2026S. Keep existing records intact. Use that package's admin schedule, including enrollment files in CSE, MBG, BME order. Confirm the 15 batches.
4. Provision the 12 instructors individually. The grade schedule lists the exact assigned username, term, course, assessment and expected rows. Import its 179 initial files before the 36 correction files. Check for unexpected updates in initial imports. The intentional 180 changes should affect only the first five students in each midterm. Replaying an old initial file after a correction can reverse it.
5. Use `reference/accounts.csv` to select additional approved demonstration logins. Capture baseline reports before the optional `live/valid` sequence. The `live/invalid` directory contains rejection exercises. Never merge those files into a normal batch.

The offline generator accepts `python3 generate.py new-folder --seed 311321` with Python 3.10 or later. It creates CSVs and reference inventories in a new folder. It has no database or application connection. The supplied seed reproduced both file trees byte for byte locally. A different seed changes grades and invalidates the published reference values and workbook. The generator does not recreate the workbook, screenshots or documentation.

## What was imported

All scheduled rows below were confirmed and checked against the source files by business key. Counts exclude the bootstrap administrator. The four full terms span Fall 2024 through Spring 2026, ending on 19 June 2026. Actual grade change timestamps correspond to the import session.

| Record or operation | Trial | Full before live examples |
| --- | ---: | ---: |
| Departments / terms | 1 / 1 | 3 / 4 |
| Students / instructors / heads | 3 / 1 / 1 | 150 / 12 / 3 |
| Courses / offerings with assigned instructors | 1 / 1 | 18 / 36 |
| Enrollments | 3 | 1,116 |
| Program outcomes / learning outcomes | 2 / 2 | 30 / 180 |
| Assessments | 2 | 180 |
| Assessment → LO / LO → PO links | 2 / 2 | 354 / 354 |
| Grades created / corrections | 5 / 1 | 5,121 / 180 |
| Grade audit events | 6 | 5,301 |

Each department has 50 students, four instructors and six recurring courses. Each full offering has 31 enrollments, five assessments and five LOs. Of 180 assessment gradebooks, 72 are complete, 107 partially filled and one reserved empty. Every offering has some missing grades. The corrected baseline contains 36 zero scores, 36 perfect scores and 5,003 fractional scores. The scheduled corrections update existing grades.

## Coverage and expected results

The following expectations apply after the scheduled corrections and before the live Quiz. The application computes these values from imported records. Display rounding and scope matter. Use the CSE examples below in Spring 2026 unless indicated.

| Access | Demonstration | Expected result and verification |
| --- | --- | --- |
| Superuser | Bulk import, templates, preview, errors, duplicate and repeat upload | All 13 downloaded headers matched. Rejected a repeated department file and downloaded its error report. Confirmed a valid file of each type. The Database performance page displayed historical evidence only. |
| Student `syn.cse.s10` | Dashboard, assessment weights, LO chart, program radar, My outcomes → PO 1 | 12 enrollments, three in the selected term. In CSE311, assignment 0.00, project 100.00 and Quiz unentered. All-term PO 1 has 12 inputs and displays 20.7 from 994.236 ÷ 48. Verified export and print. |
| Other students | `syn.cse.s09`, `syn.mbg.s01`, `syn.bme.s03` | Verified 12 courses per dashboard, missing grades for s09, and denial of another student's report. |
| Instructor `syn.cse.i01` | CSE311 Programming assignment → Gradebook | Three assigned offerings across terms. Verified 27 out of 31 recorded, four missing, distribution, search, sorting, filtering, table, cards, chart and heatmap. |
| Same instructor | Compare CSE001, 002, 003, 006, 009 and 010 by course PO 1 | 95.8, 74.4, 42.8, 82.8, No data and 22.0. Verified the chart. The student's all-term PO differs from this one-course value. |
| Same instructor | CSE311 → Course insights and course report | 117 of 155 grades, 20 flow links. Selecting LO 1 highlights four links. Course LO 1 averages 74.1666 over 28 scored students. Verified outcomes-only CSV and print. |
| Instructor `syn.cse.i03` | CSE211 → Alerts and academic data health | Final examination has no LO link. LO 5 has no assessment or PO link. Eight of ten POs reached, 15 grades missing and zero integrity issues. Verified refusal of another instructor's import and report. |
| Heads `syn.cse.head`, `syn.mbg.head`, `syn.bme.head` | Department report, program mappings, Spring 2026 and Fall 2025 filters | Verified distinct term results, ten POs per Spring view and cross-department denial. CSE course chart and export at target 72 show PO 1 at 71.1 below target and PO 2 at 73.4 meeting target. Verified CSE print. |
| Instructor live import | CSE311 Quiz → Grade activity → CSE002 history | Confirmed six optional files in order. Seven grades, nine events and three successive CSE002 values of 71.25, 78.25 and 81.50. |

Further presentation ideas based on the files and calculation checks include comparing CSE004 with CSE005 across terms, CSE006 with CSE007 on project versus examination results, and CSE008 across learning outcomes. In CSE311, CSE006 has LO 3 of 95.38 and LO 4 of 59.18. CSE007 has 57.53 and 91.46. MBG221 and BME231 also have intentional mapping gaps. The department page compares courses within a term. Switch the filter to compare terms. The instructor comparison page compares students within an offering.

## Local verification record

- Python 3.12.14, Django 5.2.20 and isolated PostgreSQL 16.16. Clean baseline **183/183** in 15.704 s. New importer tests **12/12**. Final suite **195/195** in 16.517 s. Django system checks were clean, migration drift checks found no changes and static asset collection succeeded.
- Tests check preview without writes, exact headers, input limits, malformed data, duplicate keys, whitespace warnings, eligibility, dependencies, dates, weights, mappings, CSRF, anonymous and staff access, signed preview expiry, tampering and changed user or purpose. Simulated late persistence failures rolled back records and account creation. Tests also changed dependencies, eligibility and head occupancy between preview and confirmation.
- Headless Chrome 159 with Playwright drove each master upload and confirmation. All grade files used the existing signed two-step grade import under the assigned instructor. Repetitive submissions used same-origin form requests from authenticated browser pages. Representative files and the live sequence used visible form controls. The only setup outside these import workflows was normal database preparation, superuser creation and Django password provisioning. All 165 imported users began without a usable password or staff or superuser flags.
- Browser checks rejected seven invalid master files and four invalid grade files. Repeating the final full correction gave five unchanged. All role checks used separate sessions. Light, Dark and System behavior was exercised. Upload, valid preview and rejection screens had no page-level horizontal overflow at 320, 390, 768, 1024 and 1440 pixels. Automated axe checks at desktop width found no violations on those three screens.
- Read-only checks matched every master row and grade, including each audit event's source, actor, previous and current values and associated IDs. After the optional live sequence, 5,128 grades matched 5,310 events, including 182 updates. The import generated genuine timestamps and history.
- Independent weighting from the CSVs matched the existing calculation services before the optional live sequence for 5,580 individual LO results, 1,500 individual PO results, 714 course rows and 120 department rows. Student, instructor and head CSV downloads were checked for scope. Chrome printed 23, 1 and 2 pages respectively to A4 PDF with extractable text on every page.
- Limitations include synchronous per-file validation, no batch undo and manual credential provisioning. No live production check, load benchmark, parallel stress test, remote CI, other browser engine, physical device, screen reader or exhaustive print-layout audit was performed. Screenshots and selected verification logs are in the separate ZIP under `evidence/`. The application has no new seed command, startup action, schema or runtime dependency.
