"""Read-only, offering-scoped projections of existing relationships and scores."""
from collections import defaultdict
from dataclasses import dataclass

from django.contrib.auth.decorators import login_required
from django.db.models import Count, F
from django.shortcuts import get_object_or_404, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from outcomes.services import learning_score, program_score
from reports.queries import report_rosters

from .models import CourseOffering, Grade


@dataclass(frozen=True)
class Coverage:
    label: str
    mapped: int
    total: int

    @property
    def percent(self):
        return 100 * self.mapped / self.total if self.total else None

    @property
    def remaining(self):
        return self.total - self.mapped


class CourseGraph:
    """Resolve endpoints within the authorized course and department before display."""

    def __init__(self, offering):
        self.offering = offering
        self.assessments = list(offering.assessments.all())
        self.learning = list(offering.learning_outcomes.prefetch_related(
            "assessment_mappings", "program_mappings"
        ))
        self.program = list(offering.course.department.program_outcomes.all())
        exams = {a.pk: a for a in self.assessments}
        outcomes = {p.pk: p for p in self.program}
        self.edges = []
        self.invalid = 0
        for lo in self.learning:
            for link in lo.assessment_mappings.all():
                exam = exams.get(link.assessment_id)
                if exam:
                    self.edges.append((f"a{exam.pk}", f"l{lo.pk}", exam.title,
                                       f"LO {lo.number}", link.weight))
                else:
                    self.invalid += 1
            for link in lo.program_mappings.all():
                po = outcomes.get(link.program_outcome_id)
                if po:
                    self.edges.append((f"l{lo.pk}", f"p{po.pk}", f"LO {lo.number}",
                                       f"PO {po.number}", link.weight))
                else:
                    self.invalid += 1

    def diagnostics(self):
        sources = {row[0] for row in self.edges}
        targets = {row[1] for row in self.edges}
        for exam in self.assessments:
            exam.mapped = f"a{exam.pk}" in sources
        for lo in self.learning:
            lo.has_inputs = f"l{lo.pk}" in targets
            lo.mapped = f"l{lo.pk}" in sources
        for po in self.program:
            po.has_inputs = f"p{po.pk}" in targets

        roster = self.offering.enrollments.filter(
            student__department_id=self.offering.course.department_id
        )
        count = roster.count()
        grades = Grade.objects.filter(enrollment__in=roster, assessment__offering=self.offering)
        recorded = dict(grades.values("assessment_id").order_by().annotate(
            total=Count("pk")
        ).values_list("assessment_id", "total"))
        for exam in self.assessments:
            exam.missing = count - recorded.get(exam.pk, 0)
        invalid = self.invalid + grades.exclude(score__range=(0, 100)).count()
        invalid += Grade.objects.filter(assessment__offering=self.offering).exclude(
            enrollment__offering_id=F("assessment__offering_id")
        ).count()
        invalid += self.offering.enrollments.exclude(
            student__department_id=self.offering.course.department_id
        ).count()
        invalid += sum(not 0 < exam.weight <= 100 for exam in self.assessments)
        return {
            "coverage": [
                Coverage("Assessments linked to LOs", sum(a.mapped for a in self.assessments), len(self.assessments)),
                Coverage("LOs with assessments", sum(l.has_inputs for l in self.learning), len(self.learning)),
                Coverage("LOs linked to POs", sum(l.mapped for l in self.learning), len(self.learning)),
                Coverage("POs reached by this course", sum(p.has_inputs for p in self.program), len(self.program)),
                Coverage("Grades entered", sum(recorded.values()), count * len(self.assessments)),
            ],
            "weight_total": sum(a.weight for a in self.assessments),
            "invalid": invalid,
            "enrolled": count,
        }

    def compare(self):
        """One cohort per offering. Never substitute all-term student results."""
        course = self.offering
        grades = report_rosters([course], course.course.department_id)[course.pk]
        roster = course.enrollments.select_related("student__user").filter(
            student__department_id=course.course.department_id
        )
        columns = [a.title for a in self.assessments]
        columns.extend(f"LO {lo.number} · {lo.description}" for lo in self.learning)
        columns.extend(f"PO {po.number} · {po.wording}" for po in self.program)
        rows = []
        for enrollment in roster:
            scores = grades.get(enrollment.student_id, {})
            cells = [(scores.get(a.pk), True, False) for a in self.assessments]
            links = defaultdict(list)
            for lo in self.learning:
                result = learning_score(lo, scores)
                cells.append((result.score, False, result.partial))
                for link in lo.program_mappings.all():
                    links[link.program_outcome_id].append((result, link.weight))
            for po in self.program:
                result = program_score(po, links[po.pk])
                cells.append((result.score, False, result.partial))
            rows.append((enrollment.student, cells))
        return {"columns": columns, "students": rows}


@login_required
@never_cache
@require_safe
def insights(request, offering_id, compare=False):
    if not request.user.groups.filter(name="Instructor").exists():
        return render(request, "403.html", status=403)
    course = get_object_or_404(
        CourseOffering.objects.select_related("course__department", "term"),
        instructor__user=request.user, pk=offering_id,
    )
    graph = CourseGraph(course)
    fields = graph.compare() if compare else graph.diagnostics()
    template = "academics/compare.html" if compare else "academics/insights.html"
    return render(request, template, {"graph": graph, "offering": course, **fields})
