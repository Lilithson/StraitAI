# P0 database engineering

28 December 2026 · CSE 321 · Local synthetic verification

## Schema, transactions and rollback

An offering associates a course with a term and instructor. Enrollment links a student to that offering. A unique enrollment / assessment pair carries one grade in [0, 100]. Assessments and LOs belong to an offering. Weighted assessment–LO and LO–PO pairs are unique. Validation limits the first kind to the same offering and the second to its department. The two-stage calculation in `outcomes/services.py` retains available zero scores and omits missing inputs from both totals.

| Migration in `academics/migrations/` | Additions | Reverse effect |
| --- | --- | --- |
| `0008_grade_history.py` | GradeChange, three checks, actor FK and index, PostgreSQL trigger and function | Drops trigger, function and history table. Archive the event data first. |
| `0009_history_lookup.py` | B-tree on enrollment, assessment, descending change time and id | Drops just the lookup index |
| `0010_assessment_snapshot.py` | Logical view `straitai_assessment_live` and initially unpopulated materialized view `straitai_assessment_snapshot` | Drops both derived relations |

No pre-existing column, record, constraint or index is removed. A fresh database migrated successfully. Two populated fixtures upgraded with unchanged grades and result values. The automated migration test moves a disposable database to 0007, seeds, upgrades, refreshes, reverses and reapplies. It checks the grades, official outcomes, absent backfill and cleanup of database objects. Keep application code and schema versions aligned. Review DDL permissions, locking windows, backups and history retention before any deployment.

### History

An AFTER ROW trigger uses PostgreSQL OLD and NEW values, including bulk writes. Updates with identical scores and keys emit nothing. Reassigning a grade records removal and creation. The existing offering and enrollment locks and signed CSV confirmation remain in place. `academics/audit.py` sets transaction-local actor and source around manual saves and confirmed imports. No extra user input is required. No per-row Django history requests run inside the batch. Each event costs an enrollment lookup, insert and index maintenance in PostgreSQL.

Numeric grade, assessment, enrollment, offering and student IDs preserve references after deletion without introducing new deletion restrictions. The nullable actor FK uses SET_NULL through Django. An instructor must still own the offering and have the same enrolled student to read the history. Pagination limits each response to 50 events. Removing enrollment can make the retained events unavailable in the application.

The first migration creates no historical events. ORM, management and direct SQL row writes outside attributed requests carry source `database` and ordinarily no actor. Grade has no registered admin editor. Database owners can change data or session settings. TRUNCATE, disabled triggers, restore replay and historical actions before installation have no ordinary row-event guarantee. This is application traceability, with no tamper-proof guarantee. Tests covered no-op saves, a failed audit insert, transaction rollback, bulk creation/update, deletion and two concurrent writers forming a continuous previous/new chain.

### Index decision

The [original index inventory before 0009](evidence/indexes-before-0009.txt) includes FK indexes and unique pair indexes. For the paginated history lookup the actor index cannot satisfy the enrollment and assessment filter. A local transaction with 1,000 students, 10,000 enrollments and 27,000 events compared the same Django select-related query before and after creating the candidate index. Deferred constraints were checked before DDL. Each condition used one warm-up and ten measured EXPLAIN executions, then the transaction rolled back.

| History lookup | Median execution | Range in ms | Shared hits in recorded plan |
| --- | ---: | ---: | ---: |
| Sequential scan and sort | 0.8835 ms | 0.872–0.923 | 401 |
| `grade_event_lookup` | 0.0570 ms | 0.056–0.072 | 18 |

The index used 1,351,680 bytes and adds write overhead. [Both plans](evidence/grade-history-plans.txt) include the actor join. The assessment activity feed has different predicates. Its large-history behavior remains a separate measurement question.

### Materialization experiment

The live SQL view joins the offering roster, enforcing the same department filter as `report_rosters`, with assessments and grades. It stores no individual identities. SUM, scored count and missing count preserve an empty average, a recorded zero and the exact denominator. `reports/snapshot.py` compares the resulting Decimal average with `course_scores`. Every offering in every measured cohort matched, including counts. The separate regression test covers a fully ungraded assessment, a zero, a stale read after a write and refresh equivalence. Neither SQL view calculates LO or PO results.

Run `python manage.py refresh_assessment_snapshot` on an authorized local test database to populate or fully rebuild the snapshot. The statement timestamp is stored per row. A later grade change leaves a stale snapshot until another refresh. A full refresh can block snapshot readers. No schedule, production cache, new service or live report dependency is installed.

## Measured performance

PostgreSQL 16.12, Django 5.2.20, Python 3.12.14, Apple arm64 macOS 27.2.1. One private Unix socket, local warm cache and no network transit. The benchmark reuses `make_cohort` from `benchmark_reports.py`. Each size has ten offerings, three assessments per offering, two LOs per offering, eleven POs, and 10% missing grades. Both SQL reads fetch the same three rows for one offering, including sorting. The refresh rebuilds all thirty rows. Times are medians of nine repetitions in milliseconds.

| Students | Grades | On-demand SQL | Snapshot read | Full refresh | Live Django request |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 2,700 | 0.5027 | 0.0287 | 2.0280 | 7.1610 |
| 500 | 13,500 | 1.4098 | 0.0363 | 5.3539 | 14.2199 |
| 1,000 | 27,000 | 2.6490 | 0.0375 | 10.1762 | 23.7579 |

The SQL timings include cursor execution and fetching, one query each. The separate Django test-client measurement uses the existing authorized course request with an explicit assessments filter, 14 queries including filter validation and HTML rendering. The unfiltered report uses 13. A snapshot-backed HTTP page was never measured. At 1,000 students, the live SQL range was 2.5975–2.8820 ms, snapshot 0.0343–0.0590 ms and refresh 9.8349–12.3317 ms. Total snapshot storage was 24,576 bytes per cohort. Timing and planner choices depend on workload and cache state.

The 1,000-student live plan uses the enrollment offering index, hash joins, hash aggregation and a small sort. The planner scanned the grade table for a broad join. The snapshot scanned 30 rows. Shared hits were 344 and 1 respectively. The existing grade pair constraint and FK indexes remain intact. These measurements do not justify another grade or snapshot index.

- [Read chart](evidence/reads.svg) and [refresh chart](evidence/refresh.svg)
- Raw timings, query counts and EXPLAIN (ANALYZE, BUFFERS) output for [100](evidence/cohort-100.json), [500](evidence/cohort-500.json) and [1,000 students](evidence/cohort-1000.json)
- [Baseline and final GET counts](evidence/query-counts.csv) from Django CaptureQueriesContext

To repeat on an empty, migrated, synthetic database with a name beginning `p0_bench_`, set the project’s DB environment variables and run the following. The cohort and refresh roll back each time. PostgreSQL sequences can advance.

```sh
python manage.py collectstatic --noinput
python manage.py benchmark_snapshot --students 100 --repeats 9
python manage.py benchmark_snapshot --students 500 --repeats 9
python manage.py benchmark_snapshot --students 1000 --repeats 9
```

## Backup and restore

The [verification record](evidence/restore.json) covers a 99,007-byte custom-format archive, 14 academic table counts, 20 validated foreign keys with no orphans, four grades and three events. Student, course and department result fingerprints plus the complete event sequence matched after restoration. No archive is committed.

Use a quiescent synthetic database named `p0_verify_…` with recorded events, a local Unix socket in `DB_HOST`, explicit `DB_USER`, `DB_PORT` and `DB_NAME`, and the normal Django settings. Install matching PostgreSQL clients and grant the test user local database creation rights. Run `STRAITAI_SYNTHETIC=yes python scripts/verify_backup.py`. The script accepts no restore destination. It dumps to a private temporary file, creates a random database, restores in a single transaction and drops only that newly created database. The guard rejected a source outside the allowed naming pattern. No production restore, failover or recovery-time guarantee was tested.
