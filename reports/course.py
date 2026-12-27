from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

from django import forms
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_safe

from academics.models import CourseOffering
from outcomes.services import learning_score, program_score


class CourseFilters(forms.Form):
    offering = forms.ModelChoiceField(
        label="Course and term", queryset=CourseOffering.objects.none(), empty_label=None
    )
    section = forms.ChoiceField(
        choices=[("all", "All results"), ("assessments", "Assessments"), ("outcomes", "Outcomes")]
    )

    def __init__(self, offerings, data):
        super().__init__(data)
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
    enrollments = offering.enrollments.filter(
        student__department_id=offering.course.department_id
    ).prefetch_related("grades")
    grades = [
        {grade.assessment_id: grade.score for grade in enrollment.grades.all()}
        for enrollment in enrollments
    ]
    student_count = len(grades)
    assessments = [
        summarize(assessment.title, (student.get(assessment.pk) for student in grades), student_count)
        for assessment in offering.assessments.all()
    ]
    outcomes = offering.learning_outcomes.prefetch_related(
        "assessment_mappings", "program_mappings__program_outcome"
    )
    learning = []
    contributions = defaultdict(lambda: defaultdict(list))
    for outcome in outcomes:
        results = [learning_score(outcome, student) for student in grades]
        learning.append(summarize(
            f"LO {outcome.number} · {outcome.description}",
            (result.score for result in results),
            student_count,
            sum(result.partial for result in results),
        ))
        for mapping in outcome.program_mappings.all():
            for enrollment, result in zip(enrollments, results, strict=True):
                contributions[mapping.program_outcome][enrollment.pk].append((result, mapping.weight))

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
    get_object_or_404(offerings, pk=offering_id)
    filters = CourseFilters(offerings, {"offering": offering_id, "section": "all", **request.GET.dict()})
    context = {"filters": filters}
    if not filters.is_valid():
        return render(request, "reports/course.html", context, status=400)
    offering = filters.cleaned_data["offering"]
    context.update(offering=offering, section=filters.cleaned_data["section"])
    context.update(course_scores(offering))
    return render(request, "reports/course.html", context)
