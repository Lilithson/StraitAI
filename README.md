# StraitAI

Program Outcome Management System

Bridging Grades and Learning Outcomes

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
