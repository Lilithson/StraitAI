"""Attach request context only during a validated grade write."""
from contextlib import contextmanager

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import connection
from django.db.models import Exists, OuterRef, Subquery
from django.shortcuts import get_object_or_404, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from .models import CourseOffering, GradeChange


@contextmanager
def grade_write(user, source):
    if not connection.in_atomic_block:
        raise RuntimeError("Grade attribution requires an existing transaction.")
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_setting('straitai.actor', true), current_setting('straitai.source', true)")
        actor, origin = cursor.fetchone()
        set_context = "SELECT set_config('straitai.actor', %s, true), set_config('straitai.source', %s, true)"
        cursor.execute(set_context, [str(user.pk), source])
        try:
            yield
        finally:
            # If a database error aborted the transaction, its rollback restores the settings.
            if not connection.needs_rollback:
                cursor.execute(set_context, [actor or "", origin or ""])


@login_required
@never_cache
@require_safe
def history(request, offering_id, assessment_id, enrollment_id=None):
    if not request.user.groups.filter(name="Instructor").exists():
        return render(request, "403.html", status=403)
    offering = get_object_or_404(
        CourseOffering.objects.select_related("course", "term"),
        pk=offering_id, instructor__user=request.user,
    )
    assessment = get_object_or_404(offering.assessments, pk=assessment_id)
    roster = offering.enrollments.filter(student__department_id=offering.course.department_id)
    changes = GradeChange.objects.filter(
        offering_id=offering.pk, assessment_id=assessment.pk,
    ).select_related("actor")
    enrollment = None
    if enrollment_id is not None:
        enrollment = get_object_or_404(roster.select_related("student"), pk=enrollment_id)
        changes = changes.filter(enrollment_id=enrollment.pk, student_id=enrollment.student_id)
    else:
        # Current enrollment and the historical student must still agree.
        current = roster.filter(pk=OuterRef("enrollment_id"), student_id=OuterRef("student_id")).order_by()
        changes = changes.filter(Exists(current)).annotate(
            number=Subquery(current.values("student__student_number")[:1])
        )
    return render(request, "academics/history.html", {
        "offering": offering, "assessment": assessment, "enrollment": enrollment,
        "events": Paginator(changes, 50).get_page(request.GET.get("page")),
    })
