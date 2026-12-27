from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

from django.db.models import Prefetch

from academics.models import Assessment, AssessmentLOMapping, Grade, LearningOutcome, ProgramOutcome

from .calculations import weighted_totals


@dataclass(frozen=True)
class ScoreContribution:
    source: Assessment | LearningOutcome
    score: Decimal | None
    weight: Decimal | int

    @property
    def product(self):
        return self.score * self.weight if self.score is not None else None


@dataclass(frozen=True)
class OutcomeScore:
    outcome: LearningOutcome | ProgramOutcome
    numerator: Decimal
    denominator: Decimal
    available: int
    total: int
    partial: bool
    contributions: tuple[ScoreContribution, ...] = ()

    @property
    def score(self):
        return self.numerator / self.denominator if self.denominator else None


def learning_score(outcome, grades, *, include_breakdown=False):
    mappings = outcome.assessment_mappings.all()
    contributions = [
        (grades.get(mapping.assessment_id), mapping.weight)
        for mapping in mappings
    ]
    numerator, denominator = weighted_totals(contributions)
    available = sum(score is not None for score, _ in contributions)
    return OutcomeScore(
        outcome=outcome,
        numerator=numerator,
        denominator=denominator,
        available=available,
        total=len(contributions),
        partial=0 < available < len(contributions),
        contributions=tuple(
            ScoreContribution(mapping.assessment, grades.get(mapping.assessment_id), mapping.weight)
            for mapping in mappings
        ) if include_breakdown else (),
    )


def program_score(outcome, links, *, include_breakdown=False):
    numerator, denominator = weighted_totals((result.score, weight) for result, weight in links)
    available = sum(result.score is not None for result, _ in links)
    return OutcomeScore(
        outcome=outcome,
        numerator=numerator,
        denominator=denominator,
        available=available,
        total=len(links),
        partial=bool(denominator) and (
            available < len(links) or any(result.partial for result, _ in links)
        ),
        contributions=tuple(
            ScoreContribution(result.outcome, result.score, weight) for result, weight in links
        ) if include_breakdown else (),
    )


def student_scores(student, *, include_breakdown=False):
    """Recompute both stages from the student's current enrollments and mappings."""
    grades = dict(
        Grade.objects.filter(enrollment__student=student).values_list("assessment_id", "score")
    )
    assessment_mappings = AssessmentLOMapping.objects.all()
    if include_breakdown:
        assessment_mappings = assessment_mappings.select_related("assessment").order_by("assessment__title")
    outcomes = (
        LearningOutcome.objects.filter(
            offering__enrollments__student=student,
            offering__course__department_id=student.department_id,
        )
        .select_related("offering__course", "offering__term")
        .prefetch_related(Prefetch("assessment_mappings", queryset=assessment_mappings), "program_mappings")
        .order_by("-offering__term__start_date", "offering__course__code", "number")
    )
    learning_scores = []
    contributions = defaultdict(list)
    for outcome in outcomes:
        result = learning_score(outcome, grades, include_breakdown=include_breakdown)
        learning_scores.append(result)
        for mapping in outcome.program_mappings.all():
            contributions[mapping.program_outcome_id].append((result, mapping.weight))

    program_scores = [
        program_score(outcome, contributions[outcome.pk], include_breakdown=include_breakdown)
        for outcome in student.department.program_outcomes.all()
    ]
    return learning_scores, program_scores
