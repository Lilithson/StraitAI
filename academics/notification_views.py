from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from .calendar_views import calendar_scope
from .notifications import generate_reminders, inbox


@login_required
@never_cache
@require_POST
def preview(request):
    scope = calendar_scope(request.user)
    scope["generated"] = generate_reminders(request.user, scope)
    if request.POST.get("refresh"):
        return redirect("notifications")
    notices = inbox(request.user, scope)
    scope.update(notices=notices[:4], unread=notices.filter(read_at=None).count())
    return render(request, "shared/notification_preview.html", scope)


@login_required
@never_cache
@require_safe
def center(request):
    scope = calendar_scope(request.user)
    notices = inbox(request.user, scope)
    page = Paginator(notices, 25).get_page(request.GET.get("page"))
    scope.update(notices=page, unread=notices.filter(read_at=None).count())
    return render(request, "academics/notifications.html", scope)


@login_required
@require_POST
def mark_read(request, pk=None):
    notices = inbox(request.user, calendar_scope(request.user))
    if pk is not None:
        notices = notices.filter(pk=pk)
        if not notices.exists():
            raise Http404
    notices.filter(read_at=None).update(read_at=timezone.now())
    return redirect("notifications")
