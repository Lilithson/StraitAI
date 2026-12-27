# Final polish and reliability

28 December 2026 · Local branch `feature/final-polish-and-reliability` from `aab878d`. PostgreSQL 16.12, Django 5.2.20 and synthetic fixtures. The clean P0 checkout passed 175 tests in 11.260 seconds. No baseline difference.

## 1. Admin login · `fix(auth): resolve anonymous admin login error`

Django builds the module list even on anonymous login. The custom admin permission checks tried a department FK lookup with AnonymousUser and also referenced a reverse relation unavailable to visitors. A shared authentication guard now prevents both lookups. Existing superuser and department-head checks, sessions, CSRF and destinations remain in Django’s login flow.

The original `/admin/login/` returned HTTP 500 with and without `next`. Both now return 200 with zero SQL queries. Application login stays at 200 and anonymous admin entry redirects as before. All 38 focused tests passed, including four new regression tests. Chrome 159 verified non-staff rejection, administrator sign-in, the requested destination and session reuse. Query counts matched across 21 existing routes.

## 2. Outcome flow · `feat(ui): enhance interactive academic outcome flow visualization`

Admin checkpoint `533664e`. The [overview](ux/polish/flow-light.png) and [selected LO](ux/polish/flow-dark.png) show actual synthetic relationships. The local SVG reads the authorized text list. Path width increases linearly with each weight relative to the largest in its own stage. The paths convey relationships only. Select or focus nodes to trace their links, press Escape to reset, or pan within the diagram on small screens. Native fullscreen appears where supported. The original links and list work without scripting.

All 36 focused PostgreSQL tests passed. The two new tests check exact endpoints, decimal weights and empty navigation. The initial assertion compared `0.4000` to `0.4` as text. It now compares numeric values. Chrome 159 verified all 21 paths, tooltip text, widths and endpoints at 320, 390, 768, 1024, 1280 and 1440 px plus fullscreen. Selection, keyboard, dimming, unmapped states, light and dark modes, mobile pan and the PO mapping link passed. The selected axe rules reported no violations in the scanned dark state. All nine measured P0 requests retained their counts, including 14 for course insights.

**Next** — Check locally available browsers, record coverage, then assess the optional tasks before final verification.
