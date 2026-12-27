from collections import defaultdict

from academics.models import Enrollment, Grade


def report_rosters(offerings, department_id):
    """Load only the identifiers and scores needed for the selected offerings."""
    enrollments = Enrollment.objects.filter(
        offering__in=offerings, student__department_id=department_id
    ).order_by().values_list("pk", "offering_id", "student_id")
    rosters = defaultdict(dict)
    grades = {}
    for enrollment_id, offering_id, student_id in enrollments:
        grades[enrollment_id] = {}
        rosters[offering_id][student_id] = grades[enrollment_id]

    scores = Grade.objects.filter(enrollment_id__in=grades).values_list(
        "enrollment_id", "assessment_id", "score"
    )
    for enrollment_id, assessment_id, score in scores:
        grades[enrollment_id][assessment_id] = score
    return rosters
