from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path

from academics import views

urlpatterns = [
    path("accounts/login/", views.RoleLoginView.as_view(), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(next_page="login"), name="logout"),
    path("", views.home, name="home"),
    path("access-denied/", views.access_denied, name="access-denied"),
    path("dashboard/student/", views.student_dashboard, name="student-dashboard"),
    path("dashboard/student/<int:user_id>/", views.student_profile, name="student-profile"),
    path("dashboard/instructor/", views.instructor_dashboard, name="instructor-dashboard"),
    path(
        "dashboard/instructor/offerings/<int:offering_id>/outcomes/",
        views.learning_outcomes,
        name="learning-outcomes",
    ),
    path(
        "dashboard/instructor/offerings/<int:offering_id>/outcomes/<int:outcome_id>/edit/",
        views.learning_outcomes,
        name="learning-outcome-edit",
    ),
    path(
        "dashboard/instructor/offerings/<int:offering_id>/assessments/",
        views.assessments,
        name="assessments",
    ),
    path(
        "dashboard/instructor/offerings/<int:offering_id>/assessments/<int:assessment_id>/edit/",
        views.assessments,
        name="assessment-edit",
    ),
    path(
        "dashboard/instructor/offerings/<int:offering_id>/assessments/<int:assessment_id>/mappings/",
        views.assessment_mappings,
        name="assessment-mappings",
    ),
    path(
        "dashboard/instructor/offerings/<int:offering_id>/assessments/<int:assessment_id>/mappings/<int:mapping_id>/edit/",
        views.assessment_mappings,
        name="assessment-mapping-edit",
    ),
    path("dashboard/department/", views.department_dashboard, name="department-dashboard"),
    path("admin/", admin.site.urls),
]
