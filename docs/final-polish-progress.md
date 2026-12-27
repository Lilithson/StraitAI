# Final polish and reliability

28 December 2026 · Local branch `feature/final-polish-and-reliability` from `aab878d`. PostgreSQL 16.12, Django 5.2.20 and synthetic fixtures. The clean P0 checkout passed 175 tests in 11.260 seconds. No baseline difference.

## 1. Admin login · `fix(auth): resolve anonymous admin login error`

Django builds the module list even on anonymous login. The custom admin permission checks tried a department FK lookup with AnonymousUser and also referenced a reverse relation unavailable to visitors. A shared authentication guard now prevents both lookups. Existing superuser and department-head checks, sessions, CSRF and destinations remain in Django’s login flow.

The original `/admin/login/` returned HTTP 500 with and without `next`. Both now return 200 with zero SQL queries. Application login stays at 200 and anonymous admin entry redirects as before. All 38 focused tests passed, including four new regression tests. Chrome 159 verified non-staff rejection, administrator sign-in, the requested destination and session reuse. Query counts matched across 21 existing routes.

**Next** — Improve and verify the existing course insights flow. Then check browser availability, evaluate optional tasks and run final regression checks.
