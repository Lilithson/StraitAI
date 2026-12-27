# Reporting efficiency

US-16 (#18) covers REQ-12 and REQ-13. The experiment measures the authenticated course and department reports on PostgreSQL 16.16. The baseline is `develop` at `5d65859`. The revised queries load the roster and grades as scalar values and use the already selected offering or term on the initial request.

## Reproduce the measurements

Use a fresh disposable PostgreSQL database with the settings in the README. The command refuses an existing user or department population. It runs the fixture and requests inside one transaction and rolls back the inserted rows. PostgreSQL sequences can still advance. Use a new database for each comparison to avoid effects from dead rows and cached pages.

```text
python manage.py migrate --noinput
python manage.py benchmark_reports --students 20
python manage.py benchmark_reports --students 1000
python manage.py test academics.test_report_queries
```

The command creates one department, one term, one instructor, one head and ten offerings. Each student takes all ten courses. Each offering has three equally weighted assessments, two learning outcomes and two LO-to-PO links. The ten offerings cover eleven program outcomes. Scores cycle from 0 to 100. Every tenth assessment result is missing. The course request selects BENCH0. The department request covers all ten offerings.

| Students | Enrollments | Grades | Course grades |
| ---: | ---: | ---: | ---: |
| 20 | 200 | 540 | 54 |
| 1,000 | 10,000 | 27,000 | 2,700 |

The Windows Django process used the project virtual environment and a PostgreSQL 16 container in WSL over loopback. The command collects planner statistics, authenticates each role with Django's test client and records SQL on the first request. That request warms the cache. It then times 20 sequential requests per report using a monotonic clock. The median and interpolated 95th percentile include session lookup, authorization, database access, Python calculations and template rendering. They exclude fixture setup, browser rendering and network delivery to a browser.

## Results

Measured on 27 December 2026. The baseline used the same synthetic workload and captured queries from the original report views. It ran `ANALYZE` across the disposable database. The revised command analyzes the enrollment, grade and student profile tables. These are single runs with warm caches. The short samples and differences in planner statistics limit the precision of comparisons.

| Report | Students | Revision | Queries | Median (ms) | p95 (ms) |
| --- | ---: | --- | ---: | ---: | ---: |
| Course | 20 | Baseline | 14 | 20.04 | 21.62 |
| Course | 20 | Revised | 13 | 17.64 | 19.93 |
| Department | 20 | Baseline | 14 | 33.06 | 57.44 |
| Department | 20 | Revised | 13 | 24.75 | 30.96 |
| Course | 1,000 | Baseline | 14 | 90.54 | 119.36 |
| Course | 1,000 | Revised | 13 | 45.89 | 63.98 |
| Department | 1,000 | Baseline | 14 | 1,045.04 | 1,092.59 |
| Department | 1,000 | Revised | 13 | 399.67 | 426.15 |

The original prefetches already kept query counts independent of student count. The revised requests save one lookup by using the selected offering or latest term directly on the initial page. Explicit filter selections still undergo validation. The query-count regression test covers both reports at 2 and 40 students. The course and department tests check the original weighted results, missing and partial grades, reassignment and department boundaries.

## PostgreSQL plans

The command replays the captured enrollment and grade SELECTs with their original parameters using `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)`. These are separate executions after the timed requests. The following rows summarize the 1,000-student sample. All listed nodes ran once and recorded zero shared block reads.

| Query | Revision | Root operation | Rows | Shared hits | Execution (ms) |
| --- | --- | --- | ---: | ---: | ---: |
| Course enrollments | Baseline | Sort | 1,000 | 20 | 1.671 |
| Course enrollments | Revised | Hash join | 1,000 | 18 | 0.425 |
| Course grades | Baseline | Index scan | 2,700 | 2,021 | 0.725 |
| Course grades | Revised | Sequential scan | 2,700 | 199 | 1.302 |
| Department enrollments | Baseline | Sort | 10,000 | 95 | 16.959 |
| Department enrollments | Revised | Hash join | 10,000 | 73 | 1.770 |
| Department grades | Baseline | Sequential scan | 27,000 | 203 | 2.742 |
| Department grades | Revised | Sequential scan | 27,000 | 199 | 2.809 |

The default enrollment order joined the course and offering tables and sorted by course code and student number. Aggregation needs neither order nor those labels. The revised query clears the ordering and projects enrollment, offering and student IDs. An in-memory lookup associates each grade with its enrollment. The department filter remains on the student profile, and the selected offerings come from the authorized scope.

The revised course plan uses the existing B-tree on `academics_enrollment.offering_id` to select 1,000 rows, then joins the student profiles. The department query covers all 10,000 enrollments, so PostgreSQL scans the table. The grade scan was slower for the revised course query even though the overall request was faster. At 20 students PostgreSQL used the existing grade enrollment index for the course. The planner can change access paths with table size and statistics. These results support retaining the existing indexes.

The largest improvement came from reducing work outside the database. The request no longer builds an enrollment model and a related grade queryset for every student in every offering. The department calculation still visits each relevant enrollment and mapped outcome. The benchmark measures a single client, so it gives no concurrent throughput estimate.

## Consistency and recovery

`SHOW transaction_isolation` returned `read committed`. The benchmark transaction lets the test client see the fixture and rolls back the synthetic rows. Ordinary reports use multiple SELECTs. A concurrent grade edit can become visible between statements. A consistent historical snapshot would require a separate policy and transaction design. The existing two-connection grade test verifies that competing submissions for a blank grade leave exactly one saved row. The benchmark rollback test verifies that no department, enrollment or grade rows remain.

The recovery drill used `seed_demo` in a separate disposable run. A custom-format dump was restored into a new database on the same PostgreSQL instance.

```text
python manage.py seed_demo
pg_dump -U straitai -Fc -f /tmp/straitai-us16.dump straitai
createdb -U straitai straitai_restore
pg_restore -U straitai --exit-on-error -d straitai_restore /tmp/straitai-us16.dump
```

The source and restored databases each had three enrollments, three grades and eleven program outcomes. Recomputing the CSE311 report returned 85.0 and 82.9 in both databases. The department report returned 85.0, 82.9 and 72.0, with eight unavailable outcomes. The underlying decimal results matched exactly.

The pilot uses one PostgreSQL instance and calculates reports from current transactional records. A materialized view or cube would require refresh rules for grade and mapping edits. Partitioning by term would add operational work when the current workload already scans most rows. Replication could improve availability, with potential read lag. The local restore drill verifies recoverability from a valid dump on a running instance. It does not measure failover or recovery from loss of the host.
