from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

from django import forms
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_safe

from academics.models import AcademicTerm, CourseOffering, Department, ProgramOutcome
from outcomes.services import learning_score, program_score

from .course import summarize
from .exports import department_rows, download
from .queries import report_rosters


class ReportFilters(forms.Form):
    term = forms.ModelChoiceField(queryset=AcademicTerm.objects.none(), empty_label=None)
    target = forms.DecimalField(required=False, min_value=0, max_value=100, decimal_places=2)

    def __init__(self, department, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["term"].queryset = AcademicTerm.objects.filter(
            offerings__course__department=department
        ).distinct()


@dataclass(frozen=True)
class DepartmentRow:
    outcome: ProgramOutcome
    average: Decimal | None
    scored: int
    partial: int
    missing: int
    courses: list[str]


def department_scores(department, term, *, comparisons=None):
    offerings = (
        CourseOffering.objects.filter(course__department=department, term=term)
        .select_related("course")
        .prefetch_related(
            "learning_outcomes__assessment_mappings",
            "learning_outcomes__program_mappings",
        )
    )
    rosters = report_rosters(list(offerings), department.pk)
    students = set()
    links = defaultdict(lambda: defaultdict(list))
    courses = defaultdict(set)
    for offering in offerings:
        by_program = defaultdict(lambda: defaultdict(list))
        for outcome in offering.learning_outcomes.all():
            for mapping in outcome.program_mappings.all():
                courses[mapping.program_outcome_id].add(offering.course.code)
                if comparisons is not None:
                    by_program[mapping.program_outcome_id]
        for student_id, grades in rosters[offering.pk].items():
            students.add(student_id)
            for outcome in offering.learning_outcomes.all():
                result = learning_score(outcome, grades)
                for mapping in outcome.program_mappings.all():
                    links[mapping.program_outcome_id][student_id].append(
                        (result, mapping.weight)
                    )

                    if comparisons is not None:
                        by_program[mapping.program_outcome_id][student_id].append((result, mapping.weight))
        if comparisons is not None:
            for key, group in by_program.items():
                comparisons[key].append((offering.course.code, group, len(rosters[offering.pk])))

    rows = []
    for outcome in department.program_outcomes.all():
        results = [program_score(outcome, inputs) for inputs in links[outcome.pk].values()]
        scores = [result.score for result in results if result.score is not None]
        rows.append(DepartmentRow(
            outcome=outcome,
            average=sum(scores) / len(scores) if scores else None,
            scored=len(scores),
            partial=sum(result.partial for result in results),
            missing=len(students) - len(scores),
            courses=sorted(courses[outcome.pk]),
        ))
    return len(students), rows


@login_required
@require_safe
def department_report(request, department_id):
    department = get_object_or_404(Department, pk=department_id, head=request.user)
    filters = ReportFilters(department, request.GET or None)
    terms = filters.fields["term"].queryset
    latest = terms.first() if "term" not in request.GET else None
    if not request.GET and latest is None:
        return render(request, "reports/department.html", {"department": department})
    if latest is not None:
        filters.initial["term"] = latest.pk
        if request.GET:
            filters = ReportFilters(department, {**request.GET.dict(), "term": latest.pk})

    context = {"department": department, "filters": filters}
    if filters.is_bound and not filters.is_valid():
        return render(request, "reports/department.html", context, status=400)

    selection = filters.cleaned_data if filters.is_bound else {"term": latest, "target": None}
    term = selection["term"]
    comparisons = defaultdict(list) if request.GET.get("compare") == "1" else None
    student_count, rows = department_scores(department, term, comparisons=comparisons)
    if comparisons is not None:
        course_rows = []
        for row in rows:
            for code, group, count in comparisons[row.outcome.pk]:
                results = [program_score(row.outcome, entries) for entries in group.values()]
                course_rows.append(summarize(
                    f"PO {row.outcome.number} · {code}", (r.score for r in results),
                    count, sum(r.partial for r in results),
                ))
        context["course_rows"] = course_rows
    averages = [row.average for row in rows if row.average is not None]
    context.update(
        term=term,
        target=selection["target"],
        student_count=student_count,
        rows=rows,
        strongest=max(averages, default=None),
        weakest=min(averages, default=None),
    )
    if request.GET.get("export") == "csv":
        return download(f"department-{department.pk}-term-{term.pk}", department_rows(context))
    return render(request, "reports/department.html", context)
