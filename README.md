<div align="center">
  <img src="academics/static/straitai/mark.svg" width="72" alt="StraitAI logo">
  <h1>StraitAI</h1>
  <p><strong>Program Outcome Management System</strong></p>
  <p>Bridging grades and learning outcomes.</p>
</div>

[![CI](https://github.com/Lilithson/StraitAI/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/Lilithson/StraitAI/actions/workflows/ci.yml)
[![Docker deployment](https://github.com/Lilithson/StraitAI/actions/workflows/docker.yaml/badge.svg?branch=master)](https://github.com/Lilithson/StraitAI/actions/workflows/docker.yaml)

StraitAI is a web-based academic outcome management system that connects assessment grades to measurable learning outcomes (LOs) and program outcomes (POs). Developed for the CSE 311 and CSE 321 academic projects, it combines academic administration, grade management, transparent outcome calculations and role-specific performance analytics.

**Navigate:** [Features](#core-features) · [Architecture](#technology-and-architecture) · [Calculations](#outcome-calculations) · [Docker](#docker-quick-start) · [Local setup](#local-setup) · [Demo](#synthetic-demo) · [Testing](#verification) · [Deployment](#cicd) · [Team](#team)

## Application preview

| Instructor gradebook | Student dashboard |
| --- | --- |
| ![Gradebook](docs/ux/analytics/after/gradebook.png) | ![Student dashboard](docs/ux/analytics/after/student.png) |
| **Program outcome mapping** | **Academic report** |
| ![Mapping](docs/ux/analytics/after/program-map.png) | ![Report](docs/ux/analytics/after/report.png) |

Screenshots use synthetic academic data. See the [UI design and verification notes](docs/ux/academic-analytics.md).

## Core features

| Area | Capabilities |
| --- | --- |
| Academic management | Departments, academic terms, courses, instructor assignments, offerings and enrollments. |
| Outcome mapping | Weighted assessment-to-LO and LO-to-PO relationships with coverage and calculation breakdowns. |
| Gradebook | Individual grade entry, CSV preview and transactional import, stale-edit protection and grade history. |
| Analytics | Interactive outcome flows, student comparisons, course comparisons, charts and heatmaps. |
| Reporting | Student, course and department performance reports, scoped CSV exports and browser-based printing/PDF. |
| Calendar | Academic events and examination schedules with role-specific visibility. |
| Office hours | Student reservations and instructor approval, rejection and cancellation workflows. |
| Notifications | Private notification center, course alerts and date-based reminders. |
| Academic assistant | Optional, read-only Gemini-powered explanations and suggestions for students and instructors. |
| Administration | Django administration, 13 academic CSV import formats and historical database performance evidence. |
| Interface | Responsive dashboards, Light/Dark/System themes and in-application usage guidance. |

## User roles and permissions

| Role | Scope and capabilities |
| --- | --- |
| Superuser | Configure users, groups, profiles and academic records; access bulk import and database performance evidence. |
| Department head | Manage courses, offerings and enrollments within assigned departments; review mappings, term-level performance and academic events. |
| Instructor | Manage assigned offerings, assessments, outcomes, mappings and grades; inspect analytics, audit history and office-hour requests. |
| Student | View personal grades, outcomes, reports and relevant calendar events; request office-hour reservations. |

Access is restricted by role, department, instructor assignment and enrollment as appropriate. Sign in at `/accounts/login/`. Administrative maintenance requires the appropriate staff permissions; the bulk importer requires an active staff superuser.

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

### Repository structure

```text
straitai/         Django settings, URL routing and application entry points
academics/        Academic models, dashboards, administration and workflows
outcomes/         Weighted calculations and outcome services
reports/          Reporting, queries, exports and experimental snapshots
grade_import/     Assessment-specific CSV grade import
academic_import/  Administrator CSV formats and import services
assistant/        Scoped AI context, provider integration, quotas and chat
templates/        Django HTML templates
docs/             Technical guides, verification evidence and academic reports
scripts/          Supporting scripts
.github/workflows/ CI and container deployment
```

## Outcome calculations

StraitAI calculates outcomes from saved grades and mapping weights rather than treating assessment course-grade weights as outcome weights.

```text
LO score = sum(grade × assessment-to-LO weight) / sum(included weights)
PO score = sum(LO score × LO-to-PO weight) / sum(included weights)
```

- Assessment-to-LO weights are positive relative values up to 100; LO-to-PO weights are integers from 1 to 5.
- Missing inputs contribute neither a score nor a weight. Recorded zeroes are included.
- **No data** indicates no positive contributing weight; **Partial** indicates incomplete inputs.
- Calculations retain decimal precision and display final scores to one decimal place.
- Student program outcomes include all enrolled terms, with each offering contributing separately. Course reports use only the selected offering. Department reports combine each student's relevant outcomes for the selected term, then average available student scores equally.

For the synthetic CSE311 example, a midterm score of 90 and project score of 80 produce LO 1 = 86.0 (weights 0.6 and 0.4) and LO 2 = 82.9 (weights 0.4 and 1). PO 1 combines these LOs in a 2:1 ratio and displays 85.0; PO 2 uses LO 2 alone and displays 82.9.

Calculation breakdowns expose included and excluded inputs, weights and weighted sums. Descriptive score colors are not official achievement thresholds.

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

## Synthetic demo

Use a dedicated local PostgreSQL database. After migrations, run:

```bash
python manage.py seed_demo
python manage.py seed_calendar
python manage.py changepassword demo_elif
```

The demo creates four accounts with unusable passwords. Set passwords interactively for each account you intend to use. Re-running `seed_demo` preserves existing passwords and rolls back on conflicting records.

| Account | Demo workflow |
| --- | --- |
| `demo_head` | Review CSE program mappings and manage enrollments. |
| `demo_instructor` | Inspect both offerings, edit mappings and enter grades. |
| `demo_elif` | Explore CSE311 grades and calculated outcomes. |
| `demo_student` | Compare missing CSE311 grades with the CSE321 quiz score of 72. |

The separately distributed `StraitAI-Synthetic-Demo.zip` provides larger fictional trial and full datasets. It is not included in this repository or imported automatically. Use separate fresh databases and follow the [administrator import guide](docs/admin-bulk-import.md) instead of running the seed commands for those datasets.

## Data import

**Academic records:** Active staff superusers can open Administration → Bulk import to download templates, preview and confirm create-only CSV files. The 13 formats cover departments, terms, accounts, courses, offerings, enrollments, outcomes, assessments and mappings. Each file is transactional; limits are 500 data rows and 512 KiB. Import in dependency order. Existing records cannot be updated or deleted through this importer.

**Grades:** Assigned instructors can import assessment-specific UTF-8 CSV files with up to 5,000 data rows and 1 MiB:

```csv
student_number,score
DEMO001,88.25
DEMO002,0
```

Scores must be between 0 and 100 with up to two decimal places. Omitted students retain existing grades. Preview saves nothing; confirmation revalidates authorization, enrollments and previous scores before applying the batch atomically. Both import workflows use previews that expire after 15 minutes.

See the [administrator guide](docs/admin-bulk-import.md) for templates, credential provisioning and operational safeguards.

## Academic assistant

Ask StraitAI provides scoped explanations and study or teaching suggestions using the Google Gen AI SDK. Student context is personal; instructor context uses aggregate course results, withholding averages with fewer than three recorded scores. The assistant cannot modify academic records.

The integration is **disabled by default**. Configuration is supplied through environment variables (`AI_ENABLED`, `AI_PROVIDER`, `GEMINI_API_KEY`, `AI_MODEL` and quota settings in `.env.example`). Missing provider configuration leaves the normal application available.

Use synthetic data only for external development and testing. Do not send real academic records or sensitive information to the unpaid provider. Institutional privacy and security review is required before activation with institutional data. See the [assistant guide](docs/academic-assistant.md) for configuration, restrictions and quota behavior.

## Verification

With PostgreSQL running and environment variables loaded, execute:

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate --noinput
python manage.py collectstatic --noinput
python manage.py test
```

The database role must be able to create an isolated test database. Tests cover authorization, academic constraints, weighted calculations, imports, concurrency, reporting, calendar and reservation workflows, and the assistant with mocked provider calls.

The latest included [bulk import verification record](docs/bulk-import-verification.md) reports 195 passing PostgreSQL tests. This is recorded evidence, not a fresh CI result. See [GitHub Actions](https://github.com/Lilithson/StraitAI/actions) for current workflow status.

### Operational limitations

- Live reports use the existing calculations. The experimental assessment snapshot starts unpopulated and must be refreshed explicitly with `python manage.py refresh_assessment_snapshot`; subsequent writes can make it stale.
- Grade history begins when the audit feature is installed; it does not reconstruct earlier changes.
- PDF output uses the browser print dialog rather than a server-side PDF generator.
- Historical browser and accessibility checks do not constitute full cross-browser or accessibility certification.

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

## Documentation

| Guide | Contents |
| --- | --- |
| [Release guide](docs/release.md) | Clean installation, package verification and demo checklist |
| [Academic analytics](docs/ux/academic-analytics.md) | Interface design and verification |
| [Advanced academic experience](docs/ux/advanced-academic-experience.md) | Role-specific workflows and analytics |
| [Administrator bulk import](docs/admin-bulk-import.md) | CSV formats, dependencies and safeguards |
| [Academic assistant](docs/academic-assistant.md) | AI configuration and privacy restrictions |
| [Reporting efficiency](docs/testing/reporting-efficiency.md) | Query counts and PostgreSQL performance measurements |
| [Database enhancements](docs/database/p0-database-enhancements.md) | Database constraints and experimental snapshot evidence |
| [Final verification](docs/final-polish-progress.md) | Reliability fixes and browser checks |
| [Bulk import verification](docs/bulk-import-verification.md) | Import and correction evidence |
| [Academic evidence checklist](docs/reports/evidence-checklist.md) | Course reports, presentation and study guides |

## Team

| Member | GitHub | Responsibility |
| --- | --- | --- |
| Faruk Emre Afşar | `Lilithson` | Scrum Master, architecture, ORM, migrations, integrity and integration |
| İpek Ertürk | `ipekerturk` | Product Owner, backlog, acceptance criteria, UI and student reports |
| Begüm Uzuner | `uznrbegum` | Authentication, authorization, instructor portal and academic workflows |
| Berkay Bıyık | `BerkayBiyik` | Calculations, CSV import, testing, performance and CI/CD |

## Contributing and project management

Use GitHub Issues and [Project 8](https://github.com/users/Lilithson/projects/8) for backlog, sprint ownership and review evidence. Work from `develop` on focused feature branches, open reviewed PRs to `develop`, verify integration and release through `master`. See [CONTRIBUTING.md](CONTRIBUTING.md) and the [team workflow](docs/scrum/team-workflow.md) for the full process.
