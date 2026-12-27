# Academic delivery evidence

Snapshot on 27 December 2026 at [develop 17c9f91](https://github.com/Lilithson/StraitAI/commit/17c9f91). The [CSE 311 layout](cse-311.html) and [CSE 321 layout](cse-321.html) are editable HTML. Open each in Chromium, select A4 and enable background graphics. Use the page margins in the stylesheet and disable browser headers and footers. Review the resulting PDF at 125% before printing.

## Verified for this snapshot

- [x] Both layouts have six required sections. Page 1 names StraitAI, all four members and the repository. The CSE 311 proof has four A4 pages and the CSE 321 proof has five.
- [x] At 125% zoom, all nine rendered pages have readable diagrams, charts, code, captions and page numbers. The workflow fits on one page. The 23-table measurement table fits on one page.
- [x] Git history through 17c9f91 contains 22 student-authored non-merge commits, three setup commits and 23 merges. The charts use author dates and Git line counts. The GitHub statistics endpoints returned no chart data during collection.
- [x] [PR #47](https://github.com/Lilithson/StraitAI/pull/47) and [integration CI](https://github.com/Lilithson/StraitAI/actions/runs/52120655243) anchor the application snapshot. Both branch checks passed. All 23 observed integration runs succeeded.
- [x] PostgreSQL 16.16 measurements cover all public tables after fresh migrations and synthetic seeding, before sign-in. The [performance record](../testing/reporting-efficiency.md) contains the larger workload, query plans, isolation level and restoration check.
- [x] The [automated browser rehearsal](../presentation/demo.md) covered the four synthetic accounts, scoped grade editing, CSV import and access denial. The [CSE 311](../presentation/cse-311.md) and [CSE 321](../presentation/cse-321.md) guides supply speaking order and defense questions.
- [x] Turkish study guides cover [Faruk](../learning-guides/faruk.md), [İpek](../learning-guides/ipek.md), [Begüm](../learning-guides/begum.md) and [Berkay](../learning-guides/berkay.md).

## Final delivery gates

- [ ] Confirm the demo slot, team registration and November submission evidence with the team. Record available evidence and name any remaining gaps.
- [ ] Verify Planning Poker votes, actual sprint dates, capacity and meeting records. Update the provisional totals and velocity discussion only from those records.
- [x] [Role acceptance #20](https://github.com/Lilithson/StraitAI/issues/20) closed after the [acceptance run](../testing/role-acceptance.md), Faruk’s approval and merge, and three successful CI runs.
- [x] [Release verification #21](https://github.com/Lilithson/StraitAI/issues/21) closed after approval, integration and a clean installation of the [verified package](../release.md#release-evidence-and-publication).
- [ ] Record the reviewed stable merge, tag and package checksum after publication.
- [ ] Refresh GitHub contribution charts and code frequency for the final revision. Reconcile each person's work with published commits, reviews and team confirmation. Check the workflow excerpt against the final YAML.
- [ ] Compare the final package with the 23-table baseline and review both architecture diagrams against the shipped models and migrations.
- [ ] Rehearse the spoken handoffs with all four members. Start with a clean synthetic database and repeat the browser sequence. Verify every team member can explain both stages of the calculation.
- [ ] Proof both updated PDFs at 125% and check actual hardcopies for clipping, page breaks and legibility. Bring one printed report per course.

## Refresh the evidence

Use `git shortlog -sn --no-merges REVISION` and `git log --no-merges --format="%as %an" --numstat REVISION` for the same scope as the current charts. Replace REVISION with the exact release commit. Keep repository setup attribution separate.

Use the Django database connection's `introspection.table_names()` and `get_table_description()` to enumerate tables and columns. For each table, query `count(*)`, `pg_relation_size`, `pg_indexes_size` and `pg_total_relation_size`. Record the fixture state and measurement time. Preserve bytes as integers.
