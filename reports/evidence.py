"""Historical synthetic P0 measurements. The container excludes docs/."""
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe


# Extracted from docs/database/evidence/cohort-*.json at aab878d.
# Students, recorded grades, live read, snapshot read, full refresh (median ms).
COHORTS = (
    (100, 2700, "0.5027", "0.0287", "2.0280"),
    (500, 13500, "1.4098", "0.0363", "5.3539"),
    (1000, 27000, "2.6490", "0.0375", "10.1762"),
)


@never_cache
@login_required(login_url="admin:login")
@require_safe
def database_evidence(request):
    user = request.user
    if not (user.is_active and user.is_staff and user.is_superuser):
        raise PermissionDenied
    return render(request, "reports/database_evidence.html", {"cohorts": COHORTS})
