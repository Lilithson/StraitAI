from django.contrib.auth.decorators import login_required
from django.core import signing
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_http_methods

from academics.audit import grade_write
from academics.views import assigned_offering

from .services import HEADER, preview_rows, read_csv, save_batch


SALT = "straitai.grade_import"


def preview(request, assessment, context):
    upload = request.FILES.get("file")
    if upload is None:
        context["error"] = "Choose a CSV file."
        return
    try:
        rows = preview_rows(assessment, read_csv(upload))
    except ValidationError as exc:
        context["error"] = " ".join(exc.messages)
        return
    context["rows"] = rows
    if any(row.error for row in rows):
        context["error"] = "Correct the marked rows and upload the file again."
        return
    snapshot = {
        "scope": [request.user.pk, assessment.pk],
        "rows": [
            [
                row.number, row.enrollment_id, row.student_number,
                str(row.original) if row.original is not None else None, str(row.score),
            ]
            for row in rows
        ],
    }
    context["token"] = signing.dumps(snapshot, salt=SALT, compress=True)


def confirm(request, assessment, context):
    try:
        preview = signing.loads(request.POST["token"], salt=SALT, max_age=900)
    except signing.BadSignature:
        preview = {}
    if preview.get("scope") != [request.user.pk, assessment.pk]:
        context["error"] = "Invalid or expired preview. Upload the file again."
        return render(request, "grade_import/import.html", context, status=400)
    try:
        with transaction.atomic(), grade_write(request.user, "csv"):
            context["summary"] = save_batch(assessment, preview["rows"])
    except ValidationError as exc:
        context["error"] = " ".join(exc.messages)
    except IntegrityError:
        context["error"] = "Grades could not be saved. Upload the file again."
    return render(request, "grade_import/import.html", context)


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def grade_import(request, offering_id, assessment_id):
    if not request.user.groups.filter(name="Instructor").exists():
        return render(request, "403.html", status=403)
    offering = assigned_offering(request, offering_id)
    assessment = get_object_or_404(offering.assessments, pk=assessment_id)
    context = {"offering": offering, "assessment": assessment}
    if request.method == "GET" and request.GET.get("template") == "1":
        return HttpResponse(
            ",".join(HEADER) + "\n",
            content_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="grades.csv"'},
        )
    if request.method == "POST":
        if "token" in request.POST:
            return confirm(request, assessment, context)
        preview(request, assessment, context)
    return render(request, "grade_import/import.html", context)
