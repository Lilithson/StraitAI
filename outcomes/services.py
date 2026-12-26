from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

from academics.models import Grade, LearningOutcome, ProgramOutcome

from .calculations import weighted_average


@dataclass(frozen=True)
class OutcomeScore:
    outcome: LearningOutcome | ProgramOutcome
    score: Decimal | None
    available: int
    total: int
    partial: bool


def learning_score(outcome, grades):
    contributions = [
        (grades.get(mapping.assessment_id), mapping.weight)
        for mapping in outcome.assessment_mappings.all()
    ]
    available = sum(score is not None for score, _ in contributions)
    return OutcomeScore(
        outcome=outcome,
        score=weighted_average(contributions),
        available=available,
        total=len(contributions),
        partial=0 < available < len(contributions),
    )


def student_scores(student):
    """Recompute both stages from the student's current enrollments and mappings."""
    grades = dict(
        Grade.objects.filter(enrollment__student=student).values_list("assessment_id", "score")
    )
    outcomes = (
        LearningOutcome.objects.filter(
            offering__enrollments__student=student,
            offering__course__department_id=student.department_id,
        )
        .select_related("offering__course", "offering__term")
        .prefetch_related("assessment_mappings", "program_mappings")
        .order_by("-offering__term__start_date", "offering__course__code", "number")
    )
    learning_scores = []
    contributions = defaultdict(list)
    for outcome in outcomes:
        result = learning_score(outcome, grades)
        learning_scores.append(result)
        for mapping in outcome.program_mappings.all():
            contributions[mapping.program_outcome_id].append((result, mapping.weight))

    program_scores = []
    for outcome in student.department.program_outcomes.all():
        links = contributions[outcome.pk]
        score = weighted_average((result.score, weight) for result, weight in links)
        available = sum(result.score is not None for result, _ in links)
        program_scores.append(
            OutcomeScore(
                outcome=outcome,
                score=score,
                available=available,
                total=len(links),
                partial=score is not None and (
                    available < len(links) or any(result.partial for result, _ in links)
                ),
            )
        )
    return learning_scores, program_scores
