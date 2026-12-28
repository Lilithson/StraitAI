from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.db import transaction
from django.db.models import OuterRef, Prefetch, Subquery
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from academics.audit import grade_write
from academics.insights import CourseGraph
from academics.forms import (
    AssessmentForm, AssessmentLOMappingForm, GradeForm, LearningOutcomeForm, LOPOMappingForm,
)
from academics.models import (
    Assessment, AssessmentLOMapping, CourseOffering, Department, Enrollment, Grade, LearningOutcome,
    LOPOMapping, StudentProfile,
)
from outcomes.services import learning_score, student_scores
from reports.exports import download, student_rows


class RoleLoginView(LoginView):
    template_name = "registration/login.html"

    def get_success_url(self):
        destination = workspace_name(self.request.user)
        if destination is None:
            return reverse("access-denied")
        return reverse(destination)


def home(request):
    if not request.user.is_authenticated:
        return redirect("login")
    destination = workspace_name(request.user)
    if destination is None:
        return render(request, "403.html", status=403)
    return redirect(reverse(destination))


def workspace_name(user):
    if Department.objects.filter(head=user).exists():
        return "department-dashboard"
    if user.groups.filter(name="Instructor").exists():
        return "instructor-dashboard"
    if user.groups.filter(name="Student").exists():
        return "student-dashboard"
    return None


def access_denied(request):
    return render(request, "403.html", status=403)


@login_required
@require_safe
def how_to_use(request):
    destination = "superuser" if request.user.is_superuser else workspace_name(request.user)
    if not destination:
        return render(request, "guides/access.html")
    role = destination.split("-")[0]
    return render(request, f"guides/{role}.html", {"workspace": f"workspace/{role}.html"})


def student_enrollments(student):
    grades = Grade.objects.filter(enrollment__student=student, assessment_id=OuterRef("pk"))
    assessments = Assessment.objects.annotate(student_score=Subquery(grades.values("score")))
    return (
        Enrollment.objects.filter(student=student)
        .select_related("offering__course", "offering__term")
        .prefetch_related(Prefetch("offering__assessments", queryset=assessments))
        .order_by("-offering__term__start_date", "offering__course__code")
    )


@login_required
@require_safe
def student_dashboard(request):
    if not request.user.groups.filter(name="Student").exists():
        return render(request, "403.html", status=403)
    student = StudentProfile.objects.select_related("department").filter(user=request.user).first()
    enrollments = student_enrollments(student)
    terms = {str(row.offering.term_id): row.offering.term for row in enrollments}
    selected_term = terms.get(request.GET.get("term"))
    if selected_term:
        enrollments = [row for row in enrollments if row.offering.term_id == selected_term.pk]

    learning_scores, program_scores = student_scores(student) if student else ([], [])
    scores_by_offering = {}
    for item in learning_scores:
        scores_by_offering.setdefault(item.outcome.offering_id, []).append(item)
    for row in enrollments:
        row.learning_scores = scores_by_offering.get(row.offering_id, [])
    return render(
        request,
        "academics/student_dashboard.html",
        {
            "enrollments": enrollments,
            "terms": terms.values(),
            "selected_term": selected_term,
            "program_scores": program_scores,
        },
    )


@login_required
@require_safe
def student_outcomes(request):
    if not request.user.groups.filter(name="Student").exists():
        return render(request, "403.html", status=403)
    student = get_object_or_404(StudentProfile.objects.select_related("department"), user=request.user)
    learning_scores, program_scores = student_scores(student, include_breakdown=True)
    return render(
        request,
        "academics/student_outcomes.html",
        {"learning_scores": learning_scores, "program_scores": program_scores},
    )


@login_required
@never_cache
@require_safe
def student_report(request, user_id):
    if not request.user.groups.filter(name="Student").exists():
        return render(request, "403.html", status=403)
    if request.user.pk != user_id:
        raise Http404
    student = get_object_or_404(StudentProfile.objects.select_related("department"), user=request.user)
    learning_scores, program_scores = student_scores(student, include_breakdown=True)
    enrollments = student_enrollments(student)
    if request.GET.get("export") == "csv":
        return download("student-all-terms", student_rows(enrollments, learning_scores, program_scores))
    return render(request, "reports/student.html", {
        "student": student,
        "enrollments": enrollments,
        "learning_scores": learning_scores,
        "program_scores": program_scores,
    })


@login_required
def student_profile(request, user_id):
    if not request.user.groups.filter(name="Student").exists():
        return render(request, "403.html", status=403)
    if request.user.pk != user_id:
        raise Http404
    return render(request, "academics/student_profile.html")


@login_required
def instructor_dashboard(request):
    if not request.user.groups.filter(name="Instructor").exists():
        return render(request, "403.html", status=403)
    offerings = CourseOffering.objects.filter(instructor__user=request.user).select_related(
        "course", "term"
    )
    context = {"offerings": offerings}
    if "alerts" in request.GET:
        selected = next((o for o in offerings if str(o.pk) == request.GET["alerts"]), None)
        if selected is None:
            raise Http404
        context.update(alert_course=selected, **CourseGraph(selected).diagnostics())
    return render(request, "academics/instructor_dashboard.html", context)


def assigned_offering(request, offering_id):
    offerings = CourseOffering.objects.filter(instructor__user=request.user)
    if request.method == "POST":
        # Serialize changes to the same offering, including instructor reassignment.
        offerings = offerings.select_for_update()
    return get_object_or_404(offerings, pk=offering_id)


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def learning_outcomes(request, offering_id, outcome_id=None):
    if not request.user.groups.filter(name="Instructor").exists():
        return render(request, "403.html", status=403)
    offering = assigned_offering(request, offering_id)
    outcome = LearningOutcome(offering=offering)
    if outcome_id is not None:
        outcome = get_object_or_404(offering.learning_outcomes, pk=outcome_id)
    form = LearningOutcomeForm(
        request.POST if request.method == "POST" else None, instance=outcome
    )
    if form.is_valid():
        form.save()
        return redirect("learning-outcomes", offering_id=offering.pk)
    return render(
        request,
        "academics/learning_outcomes.html",
        {"offering": offering, "outcomes": offering.learning_outcomes.all(), "form": form},
    )


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def assessments(request, offering_id, assessment_id=None):
    if not request.user.groups.filter(name="Instructor").exists():
        return render(request, "403.html", status=403)
    offering = assigned_offering(request, offering_id)
    assessment = Assessment(offering=offering)
    if assessment_id is not None:
        assessment = get_object_or_404(offering.assessments, pk=assessment_id)
    form = AssessmentForm(
        request.POST if request.method == "POST" else None, instance=assessment
    )
    if form.is_valid():
        form.save()
        return redirect("assessments", offering_id=offering.pk)
    return render(
        request,
        "academics/assessments.html",
        {"offering": offering, "assessments": offering.assessments.all(), "form": form},
    )


@login_required
@require_safe
def assessment_grades(request, offering_id, assessment_id):
    if not request.user.groups.filter(name="Instructor").exists():
        return render(request, "403.html", status=403)
    offering = assigned_offering(request, offering_id)
    assessment = get_object_or_404(offering.assessments, pk=assessment_id)
    grades = assessment.grades.filter(enrollment_id=OuterRef("pk"))
    roster = offering.enrollments.select_related("student__user").annotate(
        score=Subquery(grades.values("score"))
    )
    return render(
        request,
        "academics/assessment_grades.html",
        {"offering": offering, "assessment": assessment, "roster": roster},
    )


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def grade_entry(request, offering_id, assessment_id, enrollment_id):
    if not request.user.groups.filter(name="Instructor").exists():
        return render(request, "403.html", status=403)
    offering = assigned_offering(request, offering_id)
    assessment = get_object_or_404(offering.assessments, pk=assessment_id)
    enrollments = offering.enrollments.select_related("student__user")

    if request.method == "POST":
        enrollments = enrollments.select_for_update(of=("self",))
    enrollment = get_object_or_404(enrollments, pk=enrollment_id)
    grade = assessment.grades.filter(enrollment=enrollment).first()
    if grade is None:
        grade = Grade(assessment=assessment, enrollment=enrollment)
    form = GradeForm(request.POST if request.method == "POST" else None, instance=grade)
    if form.is_valid():
        with grade_write(request.user, "manual"):
            form.save()
        return redirect("assessment-grades", offering_id=offering.pk, assessment_id=assessment.pk)
    return render(
        request,
        "academics/grade_entry.html",
        {
            "offering": offering,
            "assessment": assessment,
            "enrollment": enrollment,
            "form": form,
            "preview": learning_outcome_preview(enrollment, assessment),
        },
    )


def learning_outcome_preview(enrollment, assessment):
    scores = dict(enrollment.grades.values_list("assessment_id", "score"))
    outcomes = assessment.mappings.select_related("learning_outcome").prefetch_related(
        "learning_outcome__assessment_mappings"
    )
    return [learning_score(link.learning_outcome, scores) for link in outcomes]


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def assessment_mappings(request, offering_id, assessment_id, mapping_id=None):
    if not request.user.groups.filter(name="Instructor").exists():
        return render(request, "403.html", status=403)
    offering = assigned_offering(request, offering_id)
    assessment = get_object_or_404(offering.assessments, pk=assessment_id)
    mapping = AssessmentLOMapping(assessment=assessment)
    if mapping_id is not None:
        mapping = get_object_or_404(assessment.mappings, pk=mapping_id)
    form = AssessmentLOMappingForm(
        request.POST if request.method == "POST" else None, instance=mapping
    )
    if form.is_valid():
        form.save()
        return redirect("assessment-mappings", offering_id=offering.pk, assessment_id=assessment.pk)
    return render(
        request,
        "academics/assessment_mappings.html",
        {
            "offering": offering,
            "assessment": assessment,
            "mappings": assessment.mappings.select_related("learning_outcome"),
            "form": form,
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def program_mappings(request, offering_id, mapping_id=None):
    if not request.user.groups.filter(name="Instructor").exists():
        return render(request, "403.html", status=403)
    offering = assigned_offering(request, offering_id)
    mappings = LOPOMapping.objects.filter(learning_outcome__offering=offering).select_related(
        "learning_outcome", "program_outcome"
    )
    mapping = None
    if mapping_id is not None:
        mapping = get_object_or_404(mappings, pk=mapping_id)
    form = LOPOMappingForm(
        request.POST if request.method == "POST" else None, offering=offering, instance=mapping
    )
    if form.is_valid():
        form.save()
        return redirect("program-mappings", offering_id=offering.pk)
    return render(
        request,
        "academics/program_mappings.html",
        {"offering": offering, "mappings": mappings, "form": form},
    )


@login_required
@require_safe
def department_mappings(request, department_id):
    department = get_object_or_404(Department, pk=department_id, head=request.user)
    mappings = LOPOMapping.objects.filter(
        learning_outcome__offering__course__department=department,
        program_outcome__department=department,
    ).select_related(
        "learning_outcome__offering__course", "learning_outcome__offering__term", "program_outcome"
    ).order_by(
        "-learning_outcome__offering__term__start_date",
        "learning_outcome__offering__course__code",
        "learning_outcome__number",
        "program_outcome__number",
    )
    return render(
        request, "academics/department_mappings.html", {"department": department, "mappings": mappings}
    )


@login_required
def department_dashboard(request):
    departments = Department.objects.filter(head=request.user)
    if not departments.exists():
        return render(request, "403.html", status=403)
    return render(request, "academics/department_dashboard.html", {"departments": departments})
