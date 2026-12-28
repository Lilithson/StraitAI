from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

from django import forms
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_safe

from academics.models import CourseOffering
from outcomes.services import learning_score, program_score

from .exports import course_rows, download
from .queries import report_rosters


class CourseFilters(forms.Form):
    offering = forms.ModelChoiceField(
        label="Course and term", queryset=CourseOffering.objects.none(), empty_label=None
    )
    section = forms.ChoiceField(
        choices=[("all", "All results"), ("assessments", "Assessments"), ("outcomes", "Outcomes")]
    )

    def __init__(self, offerings, **kwargs):
        super().__init__(**kwargs)
        self.fields["offering"].queryset = offerings


@dataclass(frozen=True)
class CourseRow:
    label: str
    average: Decimal | None
    scored: int
    missing: int
    partial: int = 0


def summarize(label, scores, student_count, partial=0):
    available = [score for score in scores if score is not None]
    return CourseRow(
        label=label,
        average=sum(available) / len(available) if available else None,
        scored=len(available),
        missing=student_count - len(available),
        partial=partial,
    )


def course_scores(offering):
    grades = report_rosters([offering], offering.course.department_id)[offering.pk]
    outcomes = offering.learning_outcomes.prefetch_related(
        "assessment_mappings", "program_mappings__program_outcome"
    )
    return summarize_course(offering.assessments.all(), outcomes, grades)


def summarize_course(assessments, outcomes, grades):
    """Share the course report calculation with callers that batch-load offerings."""
    student_count = len(grades)
    assessments = [
        summarize(assessment.title, (student.get(assessment.pk) for student in grades.values()), student_count)
        for assessment in assessments
    ]
    learning = []
    contributions = defaultdict(lambda: defaultdict(list))
    for outcome in outcomes:
        results = {student_id: learning_score(outcome, scores) for student_id, scores in grades.items()}
        learning.append(summarize(
            f"LO {outcome.number} · {outcome.description}",
            (result.score for result in results.values()),
            student_count,
            sum(result.partial for result in results.values()),
        ))
        for mapping in outcome.program_mappings.all():
            for student_id, result in results.items():
                contributions[mapping.program_outcome][student_id].append((result, mapping.weight))

    program = []
    for outcome, students in sorted(contributions.items(), key=lambda item: item[0].number):
        results = [program_score(outcome, links) for links in students.values()]
        program.append(summarize(
            f"PO {outcome.number} · {outcome.wording}",
            (result.score for result in results),
            student_count,
            sum(result.partial for result in results),
        ))
    return {
        "student_count": student_count,
        "assessments": assessments,
        "learning_outcomes": learning,
        "program_outcomes": program,
    }


@login_required
@require_safe
def course_report(request, offering_id):
    if not request.user.groups.filter(name="Instructor").exists():
        return render(request, "403.html", status=403)
    offerings = CourseOffering.objects.filter(instructor__user=request.user).select_related("course", "term")
    offering = get_object_or_404(offerings, pk=offering_id)
    defaults = {"offering": offering_id, "section": "all"}
    data = {**defaults, **request.GET.dict()} if request.GET else None
    filters = CourseFilters(offerings, data=data, initial=defaults)
    context = {"filters": filters}
    if filters.is_bound and not filters.is_valid():
        return render(request, "reports/course.html", context, status=400)
    selection = filters.cleaned_data if filters.is_bound else {"offering": offering, "section": "all"}
    context.update(selection)
    offering = selection["offering"]
    context.update(course_scores(offering))
    if request.GET.get("export") == "csv":
        return download(f"course-{offering.pk}-{selection['section']}", course_rows(context))
    return render(request, "reports/course.html", context)
