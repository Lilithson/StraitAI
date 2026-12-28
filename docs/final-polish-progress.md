# Final polish and reliability

28 December 2026 · Local branch `feature/final-polish-and-reliability` from `aab878d`. PostgreSQL 16.12, Django 5.2.20 and synthetic fixtures. The clean P0 checkout passed 175 tests in 11.260 seconds. No baseline difference.

## 1. Admin login · `fix(auth): resolve anonymous admin login error`

Django builds the module list even on anonymous login. The custom admin permission checks tried a department FK lookup with AnonymousUser and also referenced a reverse relation unavailable to visitors. A shared authentication guard now prevents both lookups. Existing superuser and department-head checks, sessions, CSRF and destinations remain in Django’s login flow.

The original `/admin/login/` returned HTTP 500 with and without `next`. Both now return 200 with zero SQL queries. Application login stays at 200 and anonymous admin entry redirects as before. All 38 focused tests passed, including four new regression tests. Chrome 159 verified non-staff rejection, administrator sign-in, the requested destination and session reuse. Query counts matched across 21 existing routes.

## 2. Outcome flow · `feat(ui): enhance interactive academic outcome flow visualization`

Admin checkpoint `533664e`. The [overview](ux/polish/flow-light.png) and [selected LO](ux/polish/flow-dark.png) show actual synthetic relationships. The local SVG reads the authorized text list. Path width increases linearly with each weight relative to the largest in its own stage. The paths convey relationships only. Select or focus nodes to trace their links, press Escape to reset, or pan within the diagram on small screens. Native fullscreen appears where supported. The original links and list work without scripting.

All 36 focused PostgreSQL tests passed. The two new tests check exact endpoints, decimal weights and empty navigation. The initial assertion compared `0.4000` to `0.4` as text. It now compares numeric values. Chrome 159 verified all 21 paths, tooltip text, widths and endpoints at 320, 390, 768, 1024, 1280 and 1440 px plus fullscreen. Selection, keyboard, dimming, unmapped states, light and dark modes, mobile pan and the PO mapping link passed. The selected axe rules reported no violations in the scanned dark state. All nine measured P0 requests retained their counts, including 14 for course insights.

## 3. Browser verification · `test: verify cross-browser academic workflows`

Flow checkpoint `25f8a59`. These checks used disposable browser contexts and local synthetic records.

| Browser or engine | Observed coverage |
| --- | --- |
| Chrome 159 | Passed the focused login and flow checks above. |
| Microsoft Edge 158.0.4370.33 | Passed native admin entry, student weights, student denial on instructor insights, instructor navigation, dark persistence, flow selection, gradebook comparison and heatmap, invalid and valid grade saves, activity history, filtered CSV and department target. Six views at 390, 768 and 1366 px passed 18 page width checks. An A4 print sample contained the same 82.5 average as CSV and hid the controls. |
| Safari 27.2 | Installed. SafariDriver refused a session because Allow Remote Automation is off. No settings changed. Native Safari remains untested. |
| Firefox and Playwright WebKit | No local executables. No browser downloads. |
| macOS WKWebView (AppleWebKit/605.1.15) | Passed admin form rendering, instructor sign-in, navigation, dark persistence, seven flow paths and selection, roster heatmap, grade form including CSRF, report chart and filtered CSV response. Four screens at 390, 768 and 1280 px passed 12 width checks. This embedded engine check excludes the Safari browser, native download UI and print dialog. |

Twenty focused tests passed. The Edge test first assumed a native HTML maximum. The existing validation runs on the server and rejected 101 on submit. No application compatibility fix was needed. Mobile widths are emulated. Physical devices, printers and screen readers remain untested.

## 4. Database performance · `feat(database): add read-only performance evidence explorer`

Browser checkpoint `2ef1d98`. Active staff superusers can open [Database performance](ux/polish/database-performance.png) from the admin header at `/admin/performance/`. It displays an explicitly dated record of the synthetic [P0 study](database/p0-database-enhancements.md). The container excludes the docs directory, so only the fixed summary values are bundled. No benchmarks, refreshes, student queries or SQL input run on this page. The official live reports are unchanged.

All 24 focused tests passed. Anonymous visitors were redirected to admin login. Ordinary users and limited staff were denied. POST returned 405 for an authenticated superuser. GET used only the session and user queries. Existing counts matched for 21 routes. Chrome 159 checked all 11 timing values against the source measurements, confirmed the restore summary, and verified access and denial across four roles. Both themes passed page-width checks at 320, 390, 768 and 1280 px. Selected axe rules reported no violations at 1280 px.

## 5. Direct PDF · Deferred

The project has no server-side PDF renderer or bundled PDF font stack. Adding one would exceed the dependency and deployment limits. The existing filtered CSV and browser Print report → Save as PDF workflows remain available.

## Final verification · `docs: record final polish verification and review handoff`

The application was tested from an archive of database explorer checkpoint `42e0c9b`. The remaining changes are documentation only.

| Check | Observed result |
| --- | --- |
| Full PostgreSQL suite | 175 at baseline, 183 passed in 11.653 seconds at the final application revision, 0 failed and 0 skipped. Four admin login, two flow and two evidence tests were added. Earlier tests were preserved. |
| Django | System checks clean, no migration drift, static collection passed. |
| Academic parity | Serialized grades, enrollment counts, LO and PO results, weighted totals and course and department summaries matched the P0 baseline byte for byte on fixtures with 2 and 24 student profiles. LO 1 remained 86 and PO 1 remained approximately 84.952381. |
| Authorization | Role and object scope checks passed. The new page requires active staff superuser status. Grade saves, history, report exports and existing mapping permissions remain covered by the suite. |
| Request costs | All 21 original routes matched individually, totaling 270 queries. Nine additional P0 requests matched individually on both fixtures, totaling 103 per fixture. These cohorts were seeded after the history trigger was installed, so activity and grade history included events. No new benchmarks were run. |
| Chrome 159 on committed code | Direct admin login and navigation to evidence, student denial, keyboard selection at 390 px, two genuine synthetic grade events and filtered CSV passed. Text extracted from the one-page A4 print sample confirmed averages of 82.5 and 80.0 and excluded the export controls. |

No calculation, data model, migration, dependency, Docker or CI configuration changed in this pass. No production data, remote writes, merges or deployments were involved. The result is local verification. Remote CI, deployment and the untested environments above remain outside this record.

## Review order

Review `feature/advanced-academic-experience` against `develop`, then `feature/academic-and-database-enhancements` against the first branch, then `feature/final-polish-and-reliability` against the second. Integrate in that order. After each parent lands, verify the next diff against updated `develop` before retargeting. Squash and rebase can change ancestry and display earlier work again. The intended final-polish delta starts after `aab878d`.

**Next** — The team can publish the three branches and begin manual review. Repeat the regression checks on the integrated revision. Native Safari and Firefox remain the primary browser coverage gaps.
