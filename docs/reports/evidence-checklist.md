# Academic delivery evidence

Snapshot on 27 December 2026 at [develop 56c59d9](https://github.com/Lilithson/StraitAI/commit/56c59d9). The [CSE 311 layout](cse-311.html) and [CSE 321 layout](cse-321.html) are editable HTML. Open each in Chromium, select A4 and enable background graphics. Use the page margins in the stylesheet and disable browser headers and footers. Review the resulting PDF at 125% before printing.

## Verified for this snapshot

- [x] Both layouts have six required sections. Page 1 names StraitAI, all four members and the repository. The CSE 311 proof has four A4 pages and the CSE 321 proof has five.
- [x] At 125% zoom, all nine rendered pages have readable diagrams, charts, code, captions and page numbers. The workflow fits on one page. The 23-table measurement table fits on one page.
- [x] Git history through 56c59d9 contains 19 student-authored non-merge commits, three setup commits and 20 merges. The charts use author dates and Git line counts. The GitHub statistics endpoints returned no chart data during collection.
- [x] [PR #44](https://github.com/Lilithson/StraitAI/pull/44) and [integration CI](https://github.com/Lilithson/StraitAI/actions/runs/52091306166) anchor the application snapshot. Both branch checks passed. All 20 observed integration runs succeeded.
- [x] PostgreSQL 16.16 measurements cover all public tables after fresh migrations and synthetic seeding, before sign-in. The [performance record](../testing/reporting-efficiency.md) contains the larger workload, query plans, isolation level and restoration check.
- [x] The [automated browser rehearsal](../presentation/demo.md) covered the four synthetic accounts, scoped grade editing, CSV import and access denial. The [CSE 311](../presentation/cse-311.md) and [CSE 321](../presentation/cse-321.md) guides supply speaking order and defense questions.
- [x] Turkish study guides cover [Faruk](../learning-guides/faruk.md), [İpek](../learning-guides/ipek.md), [Begüm](../learning-guides/begum.md) and [Berkay](../learning-guides/berkay.md).

## Final delivery gates

- [ ] Confirm the demo slot, team registration and November submission evidence with the team. Record available evidence and name any remaining gaps.
- [ ] Verify Planning Poker votes, actual sprint dates, capacity and meeting records. Update the provisional totals and velocity discussion only from those records.
- [ ] Verify [role acceptance #20](https://github.com/Lilithson/StraitAI/issues/20) against the [acceptance record](../testing/role-acceptance.md) and complete [release #21](https://github.com/Lilithson/StraitAI/issues/21). Link the tested release revision, approval, CI, tag and package.
- [ ] Refresh GitHub contribution charts and code frequency for the final revision. Reconcile each person's work with published commits, reviews and team confirmation. Check the workflow excerpt against the final YAML.
- [ ] Repeat the database measurements on the release candidate. Confirm every table's column count, exact row count, heap size, index size and total size. Check both architecture diagrams against the final code.
- [ ] Rehearse the spoken handoffs with all four members. Start with a clean synthetic database and repeat the browser sequence. Verify every team member can explain both stages of the calculation.
- [ ] Proof both updated PDFs at 125% and check actual hardcopies for clipping, page breaks and legibility. Bring one printed report per course.

## Refresh the evidence

Use `git shortlog -sn --no-merges REVISION` and `git log --no-merges --format="%as %an" --numstat REVISION` for the same scope as the current charts. Replace REVISION with the exact release commit. Keep repository setup attribution separate.

Use the Django database connection's `introspection.table_names()` and `get_table_description()` to enumerate tables and columns. For each table, query `count(*)`, `pg_relation_size`, `pg_indexes_size` and `pg_total_relation_size`. Record the fixture state and measurement time. Preserve bytes as integers.
