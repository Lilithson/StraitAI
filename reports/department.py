from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

from django import forms
from django.contrib.auth.decorators import login_required
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_safe

from academics.models import AcademicTerm, CourseOffering, Department, Enrollment, ProgramOutcome
from outcomes.services import learning_score, program_score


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


def department_scores(department, term):
    enrollments = Enrollment.objects.filter(student__department=department).prefetch_related("grades")
    offerings = (
        CourseOffering.objects.filter(course__department=department, term=term)
        .select_related("course")
        .prefetch_related(
            Prefetch("enrollments", queryset=enrollments),
            "learning_outcomes__assessment_mappings",
            "learning_outcomes__program_mappings",
        )
    )
    students = set()
    links = defaultdict(lambda: defaultdict(list))
    courses = defaultdict(set)
    for offering in offerings:
        for outcome in offering.learning_outcomes.all():
            for mapping in outcome.program_mappings.all():
                courses[mapping.program_outcome_id].add(offering.course.code)
        for enrollment in offering.enrollments.all():
            students.add(enrollment.student_id)
            grades = {grade.assessment_id: grade.score for grade in enrollment.grades.all()}
            for outcome in offering.learning_outcomes.all():
                result = learning_score(outcome, grades)
                for mapping in outcome.program_mappings.all():
                    links[mapping.program_outcome_id][enrollment.student_id].append(
                        (result, mapping.weight)
                    )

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
    filters = ReportFilters(department, request.GET)
    terms = filters.fields["term"].queryset
    if "term" not in request.GET:
        latest = terms.first()
        if latest is None and not request.GET:
            return render(request, "reports/department.html", {"department": department})
        if latest is not None:
            filters = ReportFilters(department, {**request.GET.dict(), "term": latest.pk})

    context = {"department": department, "filters": filters}
    if not filters.is_valid():
        return render(request, "reports/department.html", context, status=400)

    term = filters.cleaned_data["term"]
    student_count, rows = department_scores(department, term)
    averages = [row.average for row in rows if row.average is not None]
    context.update(
        term=term,
        target=filters.cleaned_data["target"],
        student_count=student_count,
        rows=rows,
        strongest=max(averages, default=None),
        weakest=min(averages, default=None),
    )
    return render(request, "reports/department.html", context)
