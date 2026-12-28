# Advanced academic experience

The [interactive evidence review](p0-review.html) opens locally with the relative files in this directory and the database evidence directory. It compares actual synthetic workflows across roles. The [previous design review](academic-analytics.md) remains available.

## What to demonstrate

1. **Student.** Switch the course to Weights, then view program Radar. Numerical lists accompany the SVG plots. The axes cover scored competencies only, with an explicit missing count. With fewer than three or more than sixteen scored outcomes the list is used. In My outcomes select a score to expose its direct relationships and calculation steps. Follow the links from a PO to its LOs. The displayed products, numerator, denominator and partial status come from the existing engine.
2. **Instructor.** In the Gradebook, search, filter and select roster members. Compare shows selected students who match the filters. With no selection it shows the filtered roster. Clear resets selection. Compare course outcomes switches assessment, LO or PO without creating groups. All values belong to that offering. The table preserves the original grade-entry links. Matrix heatmap intensity is relative to the highest visible weight. Dashes identify unmapped cells.
3. **Course insights.** Follow an assessment, LO or PO to highlight its ancestors and descendants. The two directional traversals exclude unrelated siblings. Health distinguishes coverage gaps from invalid records. Assessment weights are relative units. No sum-to-100 rule applies. Empty denominators show no applicable records. Dashboard alerts run for one explicitly selected assignment.
4. **Grade history.** On synthetic data, confirm a new CSV grade, save zero and then change the score. The read-only history and assessment activity show only changes captured after installation, with available actor details and timestamps. Unchanged grades do not generate events.
5. **Department head.** Select a populated term, set a target, then compare PO averages by course. Course rows use only that offering’s inputs. Department rows combine each student’s inputs across offerings first. Only department-level rows receive comparison status. Authorized staff and superusers retain native administration.
6. **Reports.** Download CSV from a validated report. Student exports span all enrolled terms. The course section, offering, department term, optional comparisons and target follow the current report URL. Empty scores remain blank. Numeric precision can exceed rounded HTML values. Text cells with spreadsheet formula prefixes are escaped. Print report opens the browser’s print dialog for PDF saving. The original print tables remain visible in all alternate views.

## Components and limits

`views.js` reads escaped DOM text and data attributes, uses textContent and local SVG, and leaves source tables in place. The theme script runs before stylesheets. It shares the Light, Dark and System preference key with Django admin. Only theme is persisted. Selection stays page-local. Keyboard controls, chart labels, tooltips, fullscreen where supported, focus styles, dark tokens and reduced motion build on existing CSS. No chart package or new runtime dependency was installed.

Assessment dates and personal targets are absent from this schema. No chronology was inferred from term order or audit times. Student pages do not disclose peer records, class averages or small-group comparisons. The detailed instructor comparison has a bounded query count, but its HTML grows with students × metrics. Only the original table and core workflows are required without scripts. Use actual assistive technology and large institutional cohorts in further review.

## Captures

- [Student analytics](p0/student.png)
- [Instructor comparison](p0/outcome-comparison.png)
- [Department comparison](p0/courses.png)
- [Dark theme](p0/dark.png)
- [Alternate records](p0/cards.png)
- [Mapping heatmap](p0/matrix.png)
- [Score explorer](p0/explanation.png)
- [Outcome flow](p0/flow.png)
- [Data health and coverage](p0/health.png)
- [Grade history](p0/history.png)
- [Filtered report export](p0/export.png)
- [Grade activity](p0/timeline.png)
- [Instructor alerts](p0/alerts.png)
- [Mobile student workspace](p0/phone.png)
