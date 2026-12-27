# Role journeys and accessible wireframes

## Scope and review

These proposed journeys cover REQ-08, REQ-14 and REQ-19, with dependencies on department and instructor permissions. They use synthetic data only. Wireframes describe layout and interaction for team review. Product Owner feedback and student review remain pending.

The current workspaces at `8b15ae6` show headed departments, an instructor landing page and the student's own enrollments. The journeys below describe the intended flows for later stories.

## Shared interface

Signed-in pages use a skip-to-content link, StraitAI wordmark, role navigation and sign-out. Use semantic headings, labeled form controls, visible keyboard focus, table headers and text equivalents for charts. Status messages use text and an appropriate live region. Color never carries meaning alone. On narrow screens, navigation collapses and tables scroll within labeled regions. Follow the navy, blue, teal and warm neutral palette with sufficient contrast.

## Department Head

```text
Skip to content
StraitAI | Department navigation | Sign out
Department overview                 Term [Fall 2026 v]
[Manage terms] [Courses and assignments] [Enrollments] [Official outcomes]
Program outcomes
Outcome | Score | Contributing students | Details
PO 1    | 85.0  | 1                    | View
[Review mappings] [Print department report]
```

1. Sign in as department head and select the term.
2. Create a course offering, assign an instructor and enroll a synthetic student.
3. Review LO-to-PO mappings and inspect weak outcomes with the contributing count.
4. Print the department report with term and missing-data context.

Acceptance checks

- Authorized department data appears for the selected term only.
- Duplicate enrollment and invalid mappings produce field-level errors and preserve entered values.
- An empty term shows an explanation and a link to course setup.
- A failed report request shows a retry action and retains the selected term.

## Instructor

```text
Skip to content
StraitAI | Assigned courses | Sign out
CSE 311 / Fall 2026
[Learning outcomes] [Assessments] [Mappings] [Grades] [Report]
Grades
Student        | Midterm | Project | Action
Synthetic 001  | 90      | 80      | Edit
[Save grades] [Download CSV template] [Import CSV]
CSV preview
Synthetic 001 | Midterm | 90 | Valid
Validation errors: 0
[Cancel] [Confirm and apply import]
```

1. Open an assigned offering and configure outcomes, assessments and mappings.
2. Enter grades or upload the documented CSV template.
3. Review the row preview and validation results. Explicitly confirm application of valid rows as one transaction, or cancel without changes.
4. Open the course report and inspect the calculation breakdown.

Acceptance checks

- Direct access to an unassigned offering is denied by the server.
- Create and edit a learning outcome in an assigned offering. A duplicate code in that offering shows an error beside the code field and preserves the description. The same code can be used in another offering.
- Invalid grades and duplicate rows show row or field errors. Invalid imports leave all grades unchanged.
- Disable confirmation while errors remain. Revalidate authorization and data when applying the import.
- No assigned courses displays an empty state with contact guidance.
- Upload shows a processing message and disables repeat submission while pending. A failure preserves the ability to retry.

## Student

```text
Skip to content
StraitAI | My dashboard | My report | Sign out
My performance                      Term [Fall 2026 v]
Enrolled courses
Course  | Available grades | Learning outcomes
CSE 311 | Midterm 90       | View outcomes
Course learning outcomes
LO 1 | Explain relational constraints | View contributions
Program outcomes
PO 1 | 85.0 | View breakdown
PO 2 | 82.9 | View breakdown
PO 3 | No data | View details
PO 4 | No data | View details
PO 5 | No data | View details
PO 6 | No data | View details
PO 7 | No data | View details
PO 8 | No data | View details
PO 9 | No data | View details
PO 10 | No data | View details
PO 11 | No data | View details
[Print my report]
```

1. Sign in, open an enrolled course and inspect available grades and learning outcomes.
2. Review all 11 official outcomes, then open a breakdown showing contributing courses, LOs, assessments, grades and weights.
3. Print the student report with the selected term and all 11 outcome rows, each showing its score or No data.

Acceptance checks

- The Elif synthetic example displays PO 1 approximately 85.0 and PO 2 approximately 82.9 using the approved calculation rules.
- Missing contributions show No data and never appear as zero.
- Changing a URL to another student's record is denied.
- A course outside the student's enrollments exposes no grades or outcome details.
- With no enrollments, show an explanatory empty state. During a report request, announce loading and offer retry on failure.
- Print output includes readable headings and omits navigation controls.

## Accessibility checks

- Use the keyboard to skip to the main content, select a term and open a breakdown. Check that focus stays visible and returns to the triggering control when the breakdown closes.
- At a narrow viewport, reach every action without horizontal page scrolling. Check that each scrollable table has a visible heading and that its column headers identify the values.
- With a screen reader, check that the grade import announces validation errors, identifies the affected rows and explains why confirmation is unavailable.

## Proposed feedback priorities

| Priority | Decision to review | Product Owner response |
|---|---|---|
| High | Confirm visibility rules and missing-score labels for each role | Pending |
| High | Confirm the calculation breakdown and cross-course weighting explanation | Pending |
| High | Confirm CSV validation and atomic import feedback | Pending |
| Medium | Confirm report filters, print layout and navigation labels | Pending |

Record the Product Owner's actual feedback, date and resulting backlog changes after review. Begüm should review access and instructor workflows. Record review evidence on issue #22 when available.
