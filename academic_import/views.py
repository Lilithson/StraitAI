from django.contrib.auth.decorators import login_required
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from reports.exports import download

from .formats import ACCOUNTS, FORMATS, HELP
from .services import Batch, confirm, read_csv


SALT = "straitai.academic_import.v1"


def signed_payload(request, kind, purpose):
    payload = signing.loads(request.POST.get("token", ""), salt=SALT, max_age=900)
    if payload["scope"] != [request.user.pk, kind, purpose]:
        raise signing.BadSignature
    return payload


@never_cache
@login_required(login_url="admin:login")
@require_http_methods(["GET", "POST"])
def bulk_import(request):
    user = request.user
    if not (user.is_active and user.is_staff and user.is_superuser):
        raise PermissionDenied
    kind = request.GET.get("type", "departments")
    spec = FORMATS.get(kind)
    context = {"formats": FORMATS, "kind": kind, "spec": spec, "account": kind in ACCOUNTS}
    template = "academic_import/import.html"
    if not spec:
        return render(request, template, {**context, "error": "Select a supported record type."}, status=400)
    context["hints"] = [(name, HELP[name]) for name in spec.header if name in HELP]
    if request.method == "GET":
        if request.GET.get("template") == "1":
            return download(kind + "-template", [spec.header])
        return render(request, template, context)
    action = request.POST.get("action")
    try:
        if action == "errors":
            payload = signed_payload(request, kind, action)
            return download(kind + "-errors", [["CSV row", "Issue"], *payload["errors"]])
        if action == "confirm":
            payload = signed_payload(request, kind, action)
            context["summary"] = confirm(kind, payload["records"], payload["dependencies"])
        elif action == "preview":
            records = read_csv(request.FILES.get("file"), spec)
            batch = Batch(kind)
            rows = batch.validate(records)
            context["rows"] = rows
            errors = [[row.number, row.error] for row in rows if row.error]
            if errors:
                context["error"] = f"{len(errors)} invalid row(s). Correct the file and preview again."
                context["error_token"] = signing.dumps(
                    {"scope": [user.pk, kind, "errors"], "errors": errors}, salt=SALT, compress=True
                )
            else:
                context["token"] = signing.dumps({
                    "scope": [user.pk, kind, "confirm"], "records": records,
                    "dependencies": batch.dependencies,
                }, salt=SALT, compress=True)
        else:
            raise ValidationError("Choose an import action.")
    except signing.BadSignature:
        context["error"] = "Invalid or expired preview. Upload the file again."
        return render(request, template, context, status=400)
    except ValidationError as exc:
        context["error"] = " ".join(exc.messages)
    except DatabaseError:
        context["error"] = "The database could not accept this batch. Check for conflicts and preview again."
        return render(request, template, context, status=409)
    return render(request, template, context)
