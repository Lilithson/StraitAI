<div align="center">
  <img src="academics/static/straitai/mark.svg" width="72" alt="StraitAI logo">
  <h1>StraitAI</h1>
  <p><strong>Program Outcome Management System</strong></p>
  <p>Bridging grades and learning outcomes.</p>
</div>

[![CI](https://github.com/Lilithson/StraitAI/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/Lilithson/StraitAI/actions/workflows/ci.yml)
[![Docker deployment](https://github.com/Lilithson/StraitAI/actions/workflows/docker.yaml/badge.svg?branch=master)](https://github.com/Lilithson/StraitAI/actions/workflows/docker.yaml)

StraitAI connects assessment grades to measurable learning outcomes (LOs) and program outcomes (POs). Built for the CSE 311 and CSE 321 academic projects, it provides role-specific workflows, transparent weighted calculations and institutional performance reports.

**Navigate:** [Docker quick start](#docker-quick-start) · [Local setup](#local-setup) · [How to use](#how-to-use) · [Outcome calculations](#outcome-calculations) · [CI/CD](#cicd) · [Team](#team)

## Application preview

| Instructor gradebook | Student dashboard |
| --- | --- |
| ![Gradebook](docs/ux/analytics/after/gradebook.png) | ![Student dashboard](docs/ux/analytics/after/student.png) |
| **Program outcome mapping** | **Academic report** |
| ![Mapping](docs/ux/analytics/after/program-map.png) | ![Report](docs/ux/analytics/after/report.png) |

Screenshots use synthetic academic data. See the [UI design and verification notes](docs/ux/academic-analytics.md).

## Features and roles

| Role | Capabilities |
| --- | --- |
| Superuser | Configure departments, users, groups and profiles through administration. |
| Department head | Manage courses, offerings and enrollments; review program mappings and departmental performance. |
| Instructor | Define learning outcomes and assessments, edit mappings, enter grades, import CSV files and inspect course reports. |
| Student | View personal grades, learning and program outcomes, calculation breakdowns and printable reports. |

The gradebook is assessment-specific. Score colors are descriptive bands, not official achievement thresholds. Missing grades are distinct from recorded zeroes.

Students and instructors can open **Ask StraitAI** on their dashboards for read-only explanations and study or teaching suggestions. The [academic assistant](docs/academic-assistant.md) is disabled by default. Review its free-tier data restrictions before enabling it in an isolated synthetic environment.

## Technology and architecture

Python 3.12 · Django 5.2.20 · PostgreSQL 16 · psycopg · Django templates · CSS / JavaScript · Gunicorn · WhiteNoise · Docker · GitHub Actions.

```mermaid
flowchart LR
    B[Browser] --> W[Django views and templates]
    W --> A[Authorization and academic workflows]
    A --> O[Outcome calculations and reporting]
    A --> D[(PostgreSQL)]
    O --> D
```

The relational model connects departments to courses and program outcomes; course offerings to terms, instructors, assessments and learning outcomes; and students to offerings through enrollments. Grades connect enrollments and assessments. Weighted mapping records connect assessments to LOs and LOs to POs. Database constraints and transactional grade workflows protect integrity.

## Docker quick start

The repository includes a Dockerfile, not a local Compose file. The following is a standalone local demo using Docker CLI, a dedicated network and a persistent PostgreSQL volume. Install Docker with a running engine and Git first. Commands below use a macOS/Linux shell.

```bash
git clone https://github.com/Lilithson/StraitAI.git
cd StraitAI
docker network create straitai-local
docker volume create straitai-local-db
DB_PASSWORD=$(openssl rand -hex 24)
SECRET_KEY=$(openssl rand -hex 32)
docker run -d --name straitai-db --network straitai-local \
  -e POSTGRES_DB=straitai -e POSTGRES_USER=straitai \
  -e POSTGRES_PASSWORD="$DB_PASSWORD" \
  -v straitai-local-db:/var/lib/postgresql/data postgres:16
```

Wait until PostgreSQL is ready (repeat the check if needed):

```bash
docker exec straitai-db pg_isready -U straitai -d straitai
docker build -t straitai:local .
docker run -d --name straitai-web --network straitai-local \
  -p 127.0.0.1:8000:8000 \
  -e SECRET_KEY="$SECRET_KEY" -e DJANGO_DEBUG=true \
  -e DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1 \
  -e DB_HOST=straitai-db -e DB_NAME=straitai -e DB_USER=straitai \
  -e DB_PASSWORD="$DB_PASSWORD" -e DB_PORT=5432 straitai:local
docker logs -f straitai-web
```

The entrypoint applies migrations and collects static files before starting Gunicorn. Once started, press Ctrl+C to exit log viewing (the container keeps running). Open <http://localhost:8000/accounts/login/>.

Create synthetic demo accounts and set passwords interactively:

```bash
docker exec straitai-web python manage.py seed_demo
docker exec straitai-web python manage.py seed_calendar
docker exec -it straitai-web python manage.py changepassword demo_instructor
docker exec -it straitai-web python manage.py changepassword demo_elif
docker exec -it straitai-web python manage.py changepassword demo_head
docker exec -it straitai-web python manage.py changepassword demo_student
# Optional administrator
docker exec -it straitai-web python manage.py createsuperuser
```

Stop with `docker stop straitai-web straitai-db`. Resume with `docker start straitai-db` (wait for readiness), then `docker start straitai-web`. These commands assume fresh container names and a fresh volume; do not regenerate the database password when reusing an initialized volume. Local debug settings are not suitable for production.

## CI/CD

```mermaid
flowchart TD
    F[Feature branch] --> P[Pull request to develop]
    P --> C[PostgreSQL CI and peer review]
    C --> D[develop integration]
    D --> M[Reviewed release to master]
    M --> I[CI workflow]
    M --> B[Build and publish Docker image to GHCR]
    B --> V[SSH deployment to VPS]
    V --> H[Compose health check]
```

**Continuous Integration:** [ci.yml](.github/workflows/ci.yml) runs on pushes and pull requests. It starts PostgreSQL 16, installs dependencies, checks Django and migration consistency, applies migrations, collects static files, runs tests, and uploads a source ZIP with SHA-256 checksum.

**Continuous Deployment:** [docker.yaml](.github/workflows/docker.yaml) publishes `ghcr.io/lilithson/straitai` on master pushes, `v*` tags and manual dispatch. It generates commit SHA tags, version tags when applicable and `latest` on the default branch. After publication, runs on `master` deploy through SSH to the production VPS:

```bash
cd ~/straitai
docker compose pull web
docker compose up -d --no-deps --wait --wait-timeout 120 web
```

The VPS must already have a working Compose configuration and registry access. Production secrets are configured in GitHub, not committed. The image runs as a non-root user and checks the login endpoint for health. The production deployment job depends on image publication, not on the separate CI workflow; review and passing PR checks should therefore be verified before merging to master. Actual run status is available in [Actions](https://github.com/Lilithson/StraitAI/actions). No live service URL is specified here.

## Local setup

Use Python 3.12 and PostgreSQL 16. Create a PostgreSQL database and a local role with permission to create databases for Django tests.

Create a virtual environment and install dependencies.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

On macOS or Linux, activate with `source .venv/bin/activate`.

Copy `.env.example` to `.env` and replace the placeholders with local values. Settings read environment variables directly. In PowerShell, load the file into the current session with the following command.

```powershell
Get-Content .env | Where-Object { $_ -match '^[A-Z_]+=' } | ForEach-Object {
    $name, $value = $_ -split '=', 2
    Set-Item -Path "Env:$name" -Value $value
}
```

On macOS or Linux, load the local values with `set -a; source .env; set +a`.

Run migrations and start the development server.

```text
python manage.py migrate
python manage.py runserver
```

## Verification

With PostgreSQL running and environment variables loaded, run the following commands.

```text
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

For report query counts, PostgreSQL plans and a reproducible synthetic workload, see the [reporting efficiency measurements](docs/testing/reporting-efficiency.md).

GitHub Actions runs these checks against PostgreSQL on pushes and pull requests. Workflow results must be verified in GitHub after publishing.

## Academic delivery

The [release guide](docs/release.md) covers package verification, clean installation and the demo checklist. The [evidence checklist](docs/reports/evidence-checklist.md) links both course report layouts, presentation guides, individual study guides and the browser rehearsal. The published evidence snapshot covers `develop` at `17c9f91`.

## Synthetic demo

Use a dedicated local PostgreSQL database. After migrations, run:

```text
python manage.py seed_demo
python manage.py seed_calendar
python manage.py changepassword demo_elif
```

The command creates four accounts with unusable passwords. Set a local password interactively for each account you want to use. Repeating the command reuses matching records and preserves passwords. A conflict rolls back the import without overwriting edited data.

| Account | Demo workflow |
| --- | --- |
| `demo_head` | Review CSE program mappings and manage enrollments. |
| `demo_instructor` | Inspect both offerings, edit mappings and enter grades. |
| `demo_elif` | View CSE311 with midterm 90 and project 80. PO 1 displays 85.0 and PO 2 displays 82.9. |
| `demo_student` | Compare missing grades in CSE311 with the CSE321 quiz score of 72. |

Run `python manage.py test academics.test_demo` to check the fixture and the normal write routes on PostgreSQL. The tests submit cross-offering IDs, duplicate mappings and invalid grades, then check the stored records. Two independent sessions also submit different scores for the same blank grade. The test verifies PostgreSQL's read-committed isolation, one saved grade and a stale-submission error for the other session.

## How to use

Start with the synthetic demo above, or configure a new academic catalog using the following workflows. Sign in through `/accounts/login/`; superusers can open administration from the application.

## Calendar

Open **Calendar** to browse a month or select a day. **Academic calendar** lists term boundaries and department events. **Exam schedule** lists exams by term, course, time and room.

Department heads manage events and exams for their departments. Superusers can manage all departments. Students see exams for enrolled courses and instructors see exams for assigned courses.

Run `python manage.py seed_calendar` after `seed_demo` to load seven academic events and four exams for Fall 2026. The command also works with an existing demo database after migration.

### Office hours and notifications

Students open **Calendar → Book Office Hours** to choose an active instructor from their enrolled offerings. Slots last 30 minutes on weekdays, 09:00–12:00 and 13:00–16:00 in the configured time zone. Booking is open through 30 calendar days ahead. Pending requests hold the slot for both participants. Instructors use **Office Hours** to approve or reject requests. Only approved meetings appear in the participants’ month views and agendas.

Students may cancel pending requests. Either participant may cancel a future approved meeting. Rejection and cancellation release the slot. At the meeting start, unanswered requests become read-only history, labelled **Pending · Expired**. They cannot be approved.

The bell opens a private preview and links to **Notifications**. Request, decision and cancellation notices are saved with the reservation change. Loading authenticated navigation checks reminders for the signed-in user through a CSRF-protected POST. Without JavaScript, use **Check for reminders** in Notifications. Exams use calendar visibility and trigger 7 and 1 calendar days before the exam. Approved meetings trigger 1 day before for both participants. Rescheduling hides outdated exam reminders, and cancellation hides meeting reminders.

Run `python manage.py generate_reminders` to check all eligible users for the current local date. Repeated runs are safe. There is no background delivery or catch-up. A reminder window can be missed if neither the participant nor the command triggers a check that day.

## Academic catalog

Create the Computer Engineering department with code `CSE` through Django admin. The official catalog uses the department code and outcome number together as the unique identifier, such as CSE PO 1. Run the import with:

```text
python manage.py seed_outcomes CSE
```

Assign a staff account as the department head. That account can manage its department's outcomes and the shared academic terms through Django admin. Heads can edit outcome wording. Only a superuser can change an existing outcome's department or number, or delete an outcome. The seed command preserves existing records and stops if their wording differs from the official catalog.

## Courses and offerings

In Django admin, create the `Instructor` group, add an active instructor account to it and create an instructor profile for that user. A department head can then create a course in their department and assign the instructor to an offering for a shared academic term.

Course codes are unique within a department. Each course can have one offering per term. To change the instructor, edit the offering. The course and term remain fixed. Course and offering forms restrict the department head to their own departments and eligible instructors.

## Course learning outcomes

Sign in as an instructor and select an assigned course and term. Enter a positive outcome number and a description, then select **Save outcome**. Use **Edit LO** to revise an existing outcome. Numbers must be unique within the offering. Another offering can reuse the same numbers. Reassigning the offering transfers access to its outcomes to the new instructor.

## Assessments and learning outcome mappings

On the instructor dashboard, choose **Assessments** for an assigned offering. Enter a title and assessment weight. Titles must be unique within that offering. Select **Map learning outcomes** to link the assessment to one or more outcomes from the same offering. Each pair has one mapping weight. Use the edit links to revise either record.

The assessment weight records the assessment's relative share of the course grade. The mapping weight records how strongly the assessment contributes to a particular learning outcome. Enter positive values up to 100 with up to four decimal places. Use a consistent scale for weights that contribute to the same outcome. For example, 0.6 and 0.4 express the same ratio as 60 and 40.

## Program outcome mappings

Instructors select **Program outcome mappings** for an assigned offering. Choose a learning outcome from that offering, a program outcome from its department and a whole-number contribution weight from 1 to 5. Each pair can appear once. Use **Edit** to revise the link or its weight. The contribution applies to that learning outcome and program outcome pair.

Department heads select **Review program outcome mappings** beside a department on their dashboard. The read-only list shows the course, term, both outcome descriptions and contribution weight across the department's offerings.

## Course performance report

Instructors select **Course performance report** beside an assigned offering. Choose a course and term, then select all results, assessments or outcomes. **Apply** updates the report and **Print report** prints the selected results. Reassignment transfers access to the new instructor.

Each assessment, learning outcome and mapped program outcome has its own average. The report calculates each student's outcomes using only this offering's mappings and grades. **Scored** is the number of available scores used in the average. **Missing** counts students without a score. **Partial** counts students with a score based on incomplete inputs. A recorded zero counts.

For the synthetic CSE311 offering, the midterm and project averages are 90.0 and 80.0. The two learning outcomes display 86.0 and 82.9. The two mapped program outcomes display 85.0 and 82.9. Each average uses one of the two enrolled students.

## Department performance report

Department heads select **Department performance report** beside a department. The report defaults to the most recent term with an offering in that department. Select a term and optionally enter a target from 0 to 100. Choose **Apply** to update the report or **Print report** to print the selected results.

Each student enrolled in the term counts once per program outcome. The report combines that student's mapped learning outcomes across enrolled offerings using the same weights as the student dashboard. It then averages the available student scores with equal weight. **Scored** is the denominator. **Partial** counts scored students with missing inputs. **Missing** counts enrolled students without a score. Mapped courses show where the outcome is taught.

Rankings and target comparisons use unrounded averages. Ties share the strongest or weakest label. Outcomes without scores show **No data** and are excluded from rankings. With the synthetic fixture and a target of 80, PO 1 is strongest at 85.0 and PO 3 is weakest at 72.0.

## Grade entry

Instructors open **Assessments** for an assigned offering, choose **Grades** for an assessment and select an enrolled student. Enter a score from 0 to 100 with up to two decimal places. A missing grade appears as **Not entered**. Use **Edit grade** to change a saved score. If the grade changed since the form opened, reload it before saving.

The entry page previews the learning outcomes mapped to that assessment using the student's saved scores. It uses the assessment-to-LO mapping weights, omits missing grades and includes zero scores. The graded assessment count shows coverage. The preview displays one decimal place and recalculates from saved records on each visit.

## Bulk grade import

Instructors open **Grades** for an assigned assessment and select **Import grades from CSV**. Download the template and add one row per enrolled student. The file must be UTF-8 CSV with the exact header below. A UTF-8 byte order mark is accepted. Use up to 5,000 data rows and 1 MB per file.

```text
student_number,score
DEMO001,88.25
DEMO002,0
```

The example targets the synthetic CSE311 Midterm. Student numbers are matched exactly after trimming surrounding whitespace. Scores range from 0 to 100 with up to two decimal places. A blank score is invalid. Students omitted from the file retain their grades.

Choose **Preview grades** to compare current and proposed scores. Correct any duplicate student numbers, unknown enrollments, invalid values or malformed rows and upload again. Previewing saves nothing. **Confirm import** applies the valid batch in one transaction and reports created, updated and unchanged counts.

The preview expires after 15 minutes and belongs to the instructor and assessment that generated it. Confirmation checks the current assignment, enrollments and previous scores. A changed grade or enrollment rejects the entire batch. Upload again to review the new values. A repeated confirmation with changed grades is rejected. An unchanged batch performs no grade writes.

## Student dashboard

Sign in as a student to see enrolled courses and assessment grades. Select a term and choose **Apply** to filter the course list. **Not entered** indicates a missing grade. A recorded zero appears as 0.00. Expand a course to see its learning outcomes and coverage.

The program outcome section covers all enrolled terms, even when the course list is filtered. Expand an outcome to read its official description. Select **My outcomes** for the full outcome list.

## Student printable report

Select **Printable report** on the student dashboard or **My outcomes**, then choose **Print report**. The browser print dialog supports paper output and saving a PDF. The report covers all enrolled terms and includes assessment grades, program outcomes, coverage and the calculation details for mapped outcomes. It shows unavailable scores as **No data** and missing grades as **Not entered**. A recorded zero appears as 0.00.

Only the signed-in student can open their report. The page reads current scores on each visit. The print layout keeps each calculation together when it fits on one page and repeats table headings across page breaks.

## Outcome calculations

Students select **My outcomes** to see their department's program outcomes and the learning outcomes for their enrolled offerings. The page reads current grades and mappings on each visit. Each enrolled offering contributes separately, including a repeated course in another term.

For each learning outcome, multiply each available grade by its assessment-to-LO mapping weight and divide the sum by the available weights. The assessment's overall course-grade weight is separate. For each program outcome, apply the same weighted mean to the contributing learning outcome scores using each LO-to-PO link's 1–5 weight. There is no extra course multiplier.

Missing scores contribute neither a value nor a weight. A recorded zero counts. **No data** means no positive contributing weight. **Partial** indicates missing inputs, including missing assessments within a contributing learning outcome. The calculation retains decimal precision through both stages and displays one decimal place.

For the Elif example, midterm 90 and project 80 yield LO 1 = 86.0 with weights 0.6 and 0.4, and LO 2 = 82.9 with weights 0.4 and 1. PO 1 uses both learning outcomes in a 2:1 ratio and displays 85.0. PO 2 uses LO 2 alone and displays 82.9.

On **My outcomes**, expand **Show calculation** beside a mapped outcome. The program outcome table lists each contributing course, term, learning outcome and LO-to-PO weight. Follow a learning outcome link to inspect the assessments, grades and assessment-to-LO weights. The assessment weight is shown separately for context.

The final row totals the included mapping weights and weighted scores. The calculation divides the weighted sum by the included weight. Missing inputs are marked **Excluded** and contribute to neither total. A recorded zero contributes its weight. The tables display up to six decimal places for intermediate results and one decimal place for the final score. Calculations use the original decimal values.

## Enrollment management

As a superuser, add an active account to the `Student` group and create a student profile with a unique student number and department. Sign in as the staff department head and select **Manage enrollments** on the department dashboard. Add an enrollment by selecting a student and an offering in the same department. To remove it, open the enrollment and confirm deletion.

Each student can enroll once per offering. Students see their own courses and terms on their dashboard. Removing an enrollment removes that course from the dashboard. A saved grade protects its enrollment and assessment from deletion.


## Team

| Member | GitHub | Responsibility |
| --- | --- | --- |
| Faruk Emre Afşar | `Lilithson` | Scrum Master, architecture, ORM, migrations, integrity and integration |
| İpek Ertürk | `ipekerturk` | Product Owner, backlog, acceptance criteria, UI and student reports |
| Begüm Uzuner | `uznrbegum` | Authentication, authorization, instructor portal and academic workflows |
| Berkay Bıyık | `BerkayBiyik` | Calculations, CSV import, testing, performance and CI/CD |

## Contributing and project management

Use GitHub Issues and [Project 8](https://github.com/users/Lilithson/projects/8) for backlog, sprint ownership and review evidence. Work from `develop` on focused feature branches, open reviewed PRs to `develop`, verify integration and release through `master`. See [CONTRIBUTING.md](CONTRIBUTING.md) and the [team workflow](docs/scrum/team-workflow.md) for the full process.

## Verification snapshot and limitations

The [27 December 2026 UI verification record](docs/ux/academic-analytics.md) reports 154 passing local PostgreSQL tests, 432 responsive checks and unchanged query counts across 21 routes. Automated accessibility checks are not a full compliance certification. Safari, Firefox, physical devices and screen readers were not verified in that record. The pre-existing anonymous `/admin/login/` HTTP 500 is documented; use the application login route instead. Consult GitHub Actions for the current revision's CI and deployment results.

## P0 academic enhancements · 28 December 2026

Students can explore their own scores, weights and outcome relationships. Instructors can compare enrolled students, inspect mapping coverage, review grade changes and request course alerts. Department heads can compare course outcomes for a term. The new chart, card and heatmap options preserve the original tables. Choose Light, Dark or System, download a scoped CSV, or use Print report to save a PDF in the browser.

For a clean local PostgreSQL environment configured as above, run `python manage.py migrate`, `python manage.py collectstatic --noinput` and `python manage.py test`. The local P0 run passed 175 tests. Grade history starts at installation. Live reports still use the existing calculations. The experimental assessment snapshot starts unpopulated and requires an explicit `python manage.py refresh_assessment_snapshot` on the test database. Later writes can make it stale.

See the [team handoff](docs/p0-final-enhancement-summary.md), [role walkthrough](docs/ux/advanced-academic-experience.md) and [PostgreSQL evidence](docs/database/p0-database-enhancements.md). Open the [visual review](docs/ux/p0-review.html) from a local checkout to explore the screenshots and timing charts.

## Final polish and reliability · 28 December 2026

The [final verification record](docs/final-polish-progress.md) supersedes the earlier admin login warning. Anonymous access to `/admin/login/` now renders the sign-in form. Instructors can trace weighted paths in **Course insights → Outcome flow** using the keyboard, pointer or fullscreen view where supported. Active staff superusers can open **Database performance** from the administration header to review the historical synthetic P0 measurements. This page runs no benchmarks or refreshes.

All 183 local PostgreSQL tests passed. Both synthetic fixtures retained their academic results and all 30 measured routes retained their query counts. For PDF output, choose **Print report → Save as PDF** in the browser. The verification record includes screenshots, browser coverage and remaining limitations.

## Administrator bulk import and optional synthetic data

Active staff superusers can open **Administration → Bulk import** to download CSV templates, preview rows, resolve conflicts and confirm one create-only file at a time. The [administrator guide](docs/admin-bulk-import.md) covers the 13 formats, required upload order, account provisioning and production safeguards. The instructor assignment is part of the offering. Grades and corrections still use the assigned instructor's existing gradebook and audit history.

The separately distributed `StraitAI-Synthetic-Demo.zip` contains a trial, a full fictional dataset, CSV upload schedules, a review workbook and a file-only generator. Use fresh, separate demonstration databases for the trial and full package. Skip the earlier sample-data commands for these runs. Neither package is included in the application or imported on startup or deployment.

The [local verification record](docs/bulk-import-verification.md) covers the 195 passing PostgreSQL tests, the 5,121-grade import, 180 corrections and the optional live Quiz demonstration. No new migration or runtime dependency is required.
