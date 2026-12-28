# Administrator guide to academic CSV imports

Use **Administration → Bulk import** at `/admin/bulk-import/` with an active staff superuser account. Students, instructors, department heads and ordinary staff cannot use the importer. Existing role-specific workflows remain available.

**One file is one transaction.** The importer creates records. It cannot edit, delete, synchronize or replace them. It can fill an empty head position when creating a new head account. For grade corrections the assigned instructor uses the existing gradebook.

![Selecting the Students template and reviewing its fields](ux/bulk-import.png)

## Import a file

1. Choose a record type in **Import order**. Download its template. The example in **CSV columns and example** shows a possible data row. Replace example identifiers with the exact codes and usernames for your institution.
2. Save a comma-delimited UTF-8 `.csv` with the exact column names and order below. An optional UTF-8 byte order mark is accepted. Quote fields containing commas or line breaks and double embedded quotes. Preserve identifiers as text, including leading zeros. Use at most 500 data rows and 512 KiB per file.
3. Select the file and choose **Preview records**. Check every row. Preview constructs and validates unsaved objects. Outer whitespace is trimmed with a warning. The header is line 1. A multiline record is labeled by its ending line.
4. Fix invalid rows in the source. **Download errors** gives row numbers and issues for parsed records, with spreadsheet formula protection. A file-level error such as invalid encoding or broken quoting can prevent a row report. An invalid row blocks confirmation of the entire file.
5. If all rows are ready, verify the dependency codes and select **Confirm import** within 15 minutes in the same account. **Cancel** abandons a valid preview. An expired or invalid preview requires another upload.
6. Check the created count and record it in the import ledger before uploading the next file. If a request times out or a connection drops, inspect existing records first. A second upload of existing master data must be rejected.

![An enrollment is rejected because the student is in another department](ux/bulk-import-invalid.png)

## CSV reference and dependency order

All headers and values are required except **values** for `first_name` and `last_name`. Keep both columns even when blank. Do not include internal IDs, groups, passwords, privileges or extra columns. An offering is identified by the course within a department and an academic term. A learning outcome (LO) belongs to the offering. A program outcome (PO) belongs to the department.

| Order and type | Exact header | Rules |
| --- | --- | --- |
| 01 Departments | `code,name` | Unique code. Supply the department name. |
| 02 Academic terms | `code,name,start_date,end_date` | Unique term code. ISO dates YYYY-MM-DD with end after start. Terms are shared across departments. |
| 03 Students | `department,student_number,username,first_name,last_name` | Existing department code, new student number and new username. |
| 04 Instructors | `username,first_name,last_name` | New username. The instructor profile has no department field. |
| 05 Department heads | `department,username,first_name,last_name` | Existing department with no head and a new username. |
| 06 Courses | `department,course,title` | New course code within the named department. |
| 07 Offerings and instructor assignments | `department,course,term,instructor` | One offering per course and term. Use the active Instructor profile's username. The assignment is a required field on the offering. |
| 08 Enrollments | `department,course,term,student_number` | One enrollment per student and offering. The active Student profile must belong to that department. |
| 09 Program outcomes | `department,po,wording` | PO number 1–11, unique in the department. Wording describes the capability. |
| 10 Learning outcomes | `department,course,term,lo,description` | Positive integer LO number, unique in the offering. Describe the measurable result. |
| 11 Assessments | `department,course,term,assessment,weight` | Exact title, unique in the offering. Relative course weight from 0.0001 to 100. |
| 12 Assessment → LO | `department,course,term,assessment,lo,weight` | One link per title and LO in the same offering. Relative contribution from 0.0001 to 100. |
| 13 LO → PO | `department,course,term,lo,po,weight` | One link per LO and department PO. Integer weight from 1 to 5. |

Use a decimal point and up to four places for relative weights. Review totals and coverage in **Course insights**. The application supports relative weights and partially mapped offerings. A successful import alone does not establish complete academic coverage.

## Credential provisioning

New accounts are active and start with Django's unusable password marker. The importer creates the Student or Instructor profile with the corresponding group, or assigns a new user to a vacant department head position. It never elevates an existing account. Review the permissions of any existing Student and Instructor groups before importing.

1. Verify the recipient, identifier, department and approved role. Only provision accounts needed for the session. For a head, review access to department-wide results before setting credentials.
2. A trusted operator can use the existing Django administration password-change form or run `python manage.py changepassword USERNAME` interactively in the approved application environment. Replace USERNAME with the verified account. Generate a unique strong password in the approved password manager. Keep it out of command arguments, CSVs, logs, screenshots and source control.
3. Deliver access through the approved secure channel and follow the organization's rotation policy. Users sign in at `/accounts/login/`. Imported heads can see their department reports, but administrative maintenance requires separately authorized staff access. No staff grant is needed for this demonstration.
4. Remove access when the demonstration ends under the agreed account lifecycle process. Never share an administrator login with instructors or students.

## Grades and corrections

Sign in as the **assigned instructor**. Match term, course and assessment to the upload schedule. Open **Gradebook → Import grades from CSV**. The existing template is `student_number,score` with one row per enrolled student, 0–100 and up to two decimal places. The grade importer accepts UTF-8 CSV up to 5,000 rows and 1 MiB. Omit a student to leave their grade alone. Zero counts as a grade.

Inspect the previous and proposed values in **Preview grades**. Confirm only the intended additions or changes. Verify created, updated and unchanged counts, **Grade activity** and individual **Grade history**. Identical scores generate no further change. A two-column grade CSV carries no course, term or assessment identifier. A different assessment with a matching roster can accept the same file. Check the on-screen context every time.

## Authorized production runbook

- **Before the window** obtain data-owner approval, verify the exact environment and approved application revision, and rehearse on an isolated copy. Confirm a current backup and a tested recovery process. The optional fictional package belongs in a dedicated demonstration instance. Keep it separate from real academic records.
- **Preflight** compare identifiers and intended relationships with the existing catalog. Reuse correct existing dependencies by referencing their keys and excluding them from create files. Escalate conflicts to the owner. Check group permissions, unoccupied head roles, enrollment lists, weights and expected counts. Maintain an approved per-file ledger with operator, time, source revision, scope and expected result.
- **During import** use HTTPS and a controlled workstation. Keep preview pages private. The signed payload protects integrity and is readable by the browser. Avoid concurrent roster, assignment or catalog edits. Start with a small approved file, reconcile it, then proceed in dependency order. For slow requests split into smaller independent files. Confirmations revalidate models, compare resolved dependency identities and lock referenced records inside the transaction.
- **On error** stop dependent uploads. An invalid file or failed database transaction leaves no partial file. Prior successful files remain committed. Reconcile ambiguous responses and stale previews against the database through authorized views. Re-preview corrected new rows only. There is no batch undo. For a wrong confirmed import follow the institution's change-control and recovery process. Grade corrections go through the instructor workflow.
- **Afterwards** verify counts and sample relationships, test role boundaries, compare expected and actual scores, inspect mapping coverage and grade audit entries, and retain or dispose of local files according to policy. Master imports have a result summary. Keep the external ledger for durable batch evidence.

The [verification record](bulk-import-verification.md) describes the optional synthetic package, comparison scenarios and scope of testing.
