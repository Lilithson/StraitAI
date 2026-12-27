# StraitAI P0 · Team handoff

28 December 2026 · Local PostgreSQL verification · Synthetic records only

The baseline was `develop` at `81aeb0989fe54c2eb4483c371850bfdc537ba6d7`, including the approved analytics interface and README. The two local branches build on this version. [Browse the evidence](ux/p0-review.html), [walk through the screens](ux/advanced-academic-experience.md), [inspect the database study](database/p0-database-enhancements.md) or [see every changed path](p0-files.txt).

## What changed

| Scope | At baseline | P0 status and use |
| --- | --- | --- |
| A · Student analytics | Score lists, bars and breakdowns | Extended with assessment, LO and PO views, radar when enough scores exist, and a doughnut for relative assessment weights. Weighted products use the existing breakdown. |
| A · Instructor analytics | Gradebook, filters, distribution, completion and report averages | Extended with sorting, in-page selection and immediate comparisons. Phase B adds offering-specific LO, PO and assessment selection. No group records. |
| A · Department analytics | PO coverage, distribution and optional target | Extended with selectable visual views and target markers. Phase B adds term-scoped course comparisons. |
| A · Data views and heatmaps | Tables and mapping matrices | Extended with cards, charts and numeric heatmaps on applicable records. Mapping weights retain edit links. Empty, zero, partial and unmapped states stay distinct. |
| A · Theme and interaction | Light application interface and native admin controls | Implemented app-wide Light, Dark and System preferences, local SVG, text equivalents, keyboard controls and supported fullscreen views. Light remains the initial theme. |
| B · Score explorer | Expandable calculations | Extended with linked student score selection. Grade and outcome units are already on a 0–100 scale. Assessment weight and mapping weight have separate roles. |
| B · Outcome flow | Separate mapping pages | Implemented selectable weighted paths, unmapped endpoints and authorized review links. |
| B · Data health and coverage | Form validation and constraints | Implemented read-only checks, five coverage measures and counts. Empty denominators have no percentage. Unique constraints enforce grade and mapping pairs. No automatic repairs. |
| B · Grade history | Transactional grade entry and CSV confirmation | Implemented row-level change capture, actor/source attribution and instructor history. No backfill. |
| B · PostgreSQL and recovery | Indexed relations, report benchmark and existing integrity checks | Implemented a measured history index, reversible assessment snapshot prototype, equivalence benchmark and guarded dump/restore verification. |
| B · Academic reports | Filtered HTML and print | Extended with authorized student, course and department CSV, formula-prefix safeguards and clearer browser PDF instructions. |
| B · Regression checks | 154 automated tests | Extended with 21 tests across six new modules and measured request budgets. |
| Optional · Activity | No grade event feed | Implemented after the core checkpoint. Each assessment lists its recorded grade events only. |
| Optional · Alerts | Existing instructor assignment list | Implemented after the core checkpoint. Select one assigned offering for on-demand health counts and review links. No notification store. |

**Deliberate limits.** Progression was skipped because there are no reliable assessment dates. Personal and instructor targets were skipped because only the department report supplies a validated target. Students see no peer comparison or class average. Radar falls back to a list outside 3–16 scored outcomes. Save as PDF uses the browser. No server PDF generator was added. No other P0 implementation blocker remains.

## Software engineering · CSE 311

The enhancements reuse server-rendered pages, existing component styles, escaped attributes, local scripts and the original forms. Scope is checked on the server. Students see their own records, instructors see assigned offerings, department heads see their department, and staff use the existing administration permissions. The comparison service prefetches relationships and calls the original scoring functions. Reports export the same authorized result objects. The new audit context lives inside existing transactions. Database errors roll grade and event changes back together.

Existing pages, commands, validation, mapping saves, grade editing and CSV parsing remain in place. No earlier test, calculation engine, role definition, migration, Docker configuration or CI workflow was changed. There was no destructive change to existing academic data. No new runtime dependency or external chart service is required.

## Verification record

| Local PostgreSQL run | Passed | Failed | Skipped | Suite time |
| --- | ---: | ---: | ---: | ---: |
| Approved develop | 154 | 0 | 0 | 10.247 s |
| Independent Phase A | 156 | 0 | 0 | 10.226 s |
| Stable core before optional work | 173 | 0 | 0 | 11.117 s |
| Final with both optional features | 175 | 0 | 0 | 11.027 s |

- **Passed** Django system checks, migration drift check, fresh installation, populated upgrades, reverse and reapply test, and static collection with 143 copied and 399 post-processed files.
- **Academic parity** was checked before and after on a two-profile fixture with three enrollments and three grades, plus a 24-student fixture with six assessments, five LOs, eleven POs and incomplete scores. The serialized grade and academic result comparisons matched byte for byte. In the small fixture LO 1 was 86, LO 2 was 82.857143, PO 1 was 254.857143 ÷ 3 ≈ 84.952381 and PO 2 was 82.857143. Department PO 3 was 72. Other absent inputs remained missing.
- **Queries** matched route by route across 21 authenticated GET requests, 270 total before and after. The gradebook used 8, student dashboard 11 and unfiltered course and department reports 13 each. Nine additional GET scenarios matched across both sizes. Alerts used 15, assessment activity 6, health 14, comparison 12, empty history 7, course CSV 12, student CSV 11, department comparison 13 and term CSV 11. See [request details](database/evidence/query-counts.csv). The comparison response size still grows with roster size and number of metrics.
- **Workflows** passed for student, instructor, department head and superuser. Checks included login, access denial, term, course, offering and enrollment setup, duplicate LO rejection, both mapping saves, CSV preview and confirmation, grade edits, recalculation and reports. A 101 score failed validation. Preview wrote nothing. Confirmation created one grade and left one unchanged. A recorded zero and subsequent 75 were preserved. Separate tests checked concurrent updates, rollback, direct bulk writes, history access and deletion.
- **Browser** checks used local Chrome 159. The 36 existing pages were checked at 320, 390, 768, 1024, 1280 and 1440 CSS pixels. Another 22 feature states were checked at 320, 390, 768, 1024, 1440 and their capture width. All 348 layout checks passed the one-pixel page overflow tolerance. Keyboard focus, fullscreen, reduced motion, theme persistence, missing scores and the original roster without JavaScript were exercised. Selected axe-core 4.10.3 WCAG 2.0/2.1 A and AA and 2.2 AA rules reported no violations in the scanned states. Three CSV downloads passed. Seven print samples produced 11 A4 pages with the expected values and controls hidden.
- **During testing**, deferred events initially prevented the isolated index experiment. The measurement transaction now checks pending constraints before DDL. An early benchmark counter was read after Django reset it. Those measurements were discarded and repeated. The browser test selected a newly created empty term, so the populated term was selected explicitly for the export check. Optional test cleanup encountered a protected grade reference and the new fixture was corrected. Existing assertions and constraints were preserved.
- Anonymous access to `/admin/login/` can return HTTP 500, a **pre-existing issue**. The verified path is `/accounts/login/` followed by Open administration. This unrelated issue was left unchanged.
- Safari, Firefox, physical devices, screen readers, physical printers, production load, remote CI and deployment were **not tested**. Browser automation cannot establish complete accessibility or production readiness.

## Database engineering · CSE 321

Migrations 0008–0010 add the GradeChange model, actor foreign key, transaction-bound trigger, lookup index and two assessment summary views. The history lookup median fell from 0.8835 to 0.0570 ms on 27,000 events. Shared buffer hits fell from 401 to 18. History begins at migration. Database writes outside app workflows can lack an actor. The audit trail has no tamper-proof guarantee.

| Synthetic students | Recorded grades | Live SQL | Snapshot read | Full refresh | Live Django request |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 2,700 | 0.5027 ms | 0.0287 ms | 2.0280 ms | 7.1610 ms |
| 500 | 13,500 | 1.4098 ms | 0.0363 ms | 5.3539 ms | 14.2199 ms |
| 1,000 | 27,000 | 2.6490 ms | 0.0375 ms | 10.1762 ms | 23.7579 ms |

Nine warm repetitions per size on PostgreSQL 16.12. Both SQL reads returned the same three assessment summaries. All ten offerings per size matched the official results. Full refresh rebuilt 30 rows and the materialized relation used 24,576 bytes. The separate filtered Django request made 14 queries. Live reporting still reads current data. The experiment measures database read costs only and makes no claim about accelerating HTTP responses.

A 99,007-byte custom dump restored to a separate temporary database. All 14 table counts, 20 foreign keys, grade event sequence and student, course and department result checks passed. No orphaned rows were found. The disposable target and archive were removed. See the database study for plans, commands, rollback and locking considerations.

## Demonstration and review order

1. Show how a student distinguishes a missing result from a zero. Switch to Weights and trace a PO through an LO to contributing grades.
2. Compare two students as their instructor. Follow one mapping, explain a coverage gap and open the original mapping page.
3. Preview and confirm a synthetic grade, edit it and inspect its history and activity. Show the alerts for the same assignment.
4. Choose a populated department term and a target. Compare course results, download the scoped CSV and preview the print report.
5. Show the index plans, read and refresh charts, and restore record. Explain the freshness trade-off before discussing performance.

Review `feature/advanced-academic-experience` against `develop` first. Review `feature/academic-and-database-enhancements` against that first branch. After the first integration, verify ancestry and the second diff before targeting `develop`. A merge commit retains the first branch’s commits. Squash or rebase can change ancestry and cause the second diff to repeat work. The team controls all remote actions. Review migration privileges, audit retention and lock windows, then repeat regression checks on the integrated revision.
