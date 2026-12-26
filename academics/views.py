from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse

from academics.models import Department, Enrollment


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
def student_dashboard(request):
    if not request.user.groups.filter(name="Student").exists():
        return render(request, "403.html", status=403)
    enrollments = (
        Enrollment.objects.filter(student__user=request.user)
        .select_related("offering__course", "offering__term")
        .order_by("-offering__term__start_date", "offering__course__code")
    )
    return render(request, "academics/student_dashboard.html", {"enrollments": enrollments})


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
    return render(request, "academics/instructor_dashboard.html")


@login_required
def department_dashboard(request):
    departments = Department.objects.filter(head=request.user)
    if not departments.exists():
        return render(request, "403.html", status=403)
    return render(request, "academics/department_dashboard.html", {"departments": departments})
