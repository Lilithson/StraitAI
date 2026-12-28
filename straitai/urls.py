from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from academic_import.views import bulk_import
from academics import audit, calendar_views, insights, notification_views, reservation_views, views
from grade_import.views import grade_import
from reports.course import course_report
from reports.department import department_report
from reports.evidence import database_evidence

urlpatterns = [
    path("assistant/", include("assistant.urls")),
    path("accounts/login/", views.RoleLoginView.as_view(), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(next_page="login"), name="logout"),
    path("", views.home, name="home"),
    path("access-denied/", views.access_denied, name="access-denied"),
    path("how-to-use/", views.how_to_use, name="how-to-use"),
    path("calendar/", calendar_views.calendar, name="calendar"),
    path("office-hours/", reservation_views.office_hours, name="office-hours"),
    path("office-hours/book/", reservation_views.book, name="office-book"),
    path("office-hours/<int:pk>/<str:action>/", reservation_views.decide, name="office-decide"),
    path("notifications/", notification_views.center, name="notifications"),
    path("notifications/preview/", notification_views.preview, name="notification-preview"),
    path("notifications/read-all/", notification_views.mark_read, name="notifications-read-all"),
    path("notifications/<int:pk>/read/", notification_views.mark_read, name="notification-read"),
    path("calendar/add/", calendar_views.event_form, name="calendar-add"),
    path("calendar/<int:pk>/", calendar_views.event_detail, name="calendar-detail"),
    path("calendar/<int:pk>/edit/", calendar_views.event_form, name="calendar-edit"),
    path("calendar/<int:pk>/delete/", calendar_views.event_delete, name="calendar-delete"),
    path("dashboard/student/", views.student_dashboard, name="student-dashboard"),
    path("dashboard/student/outcomes/", views.student_outcomes, name="student-outcomes"),
    path("dashboard/student/<int:user_id>/report/", views.student_report, name="student-report"),
    path("dashboard/student/<int:user_id>/", views.student_profile, name="student-profile"),
    path("dashboard/instructor/", views.instructor_dashboard, name="instructor-dashboard"),
    path(
        "dashboard/instructor/offerings/<int:offering_id>/report/",
        course_report,
        name="course-report",
    ),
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
        "dashboard/instructor/offerings/<int:offering_id>/assessments/<int:assessment_id>/grades/",
        views.assessment_grades,
        name="assessment-grades",
    ),
    path(
        "dashboard/instructor/offerings/<int:offering_id>/assessments/<int:assessment_id>/grades/import/",
        grade_import,
        name="grade-import",
    ),
    path(
        "dashboard/instructor/offerings/<int:offering_id>/assessments/<int:assessment_id>/grades/<int:enrollment_id>/",
        views.grade_entry,
        name="grade-entry",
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
    path(
        "dashboard/instructor/offerings/<int:offering_id>/program-mappings/",
        views.program_mappings,
        name="program-mappings",
    ),
    path(
        "dashboard/instructor/offerings/<int:offering_id>/program-mappings/<int:mapping_id>/edit/",
        views.program_mappings,
        name="program-mapping-edit",
    ),
    path("dashboard/department/", views.department_dashboard, name="department-dashboard"),
    path(
        "dashboard/department/<int:department_id>/report/",
        department_report,
        name="department-report",
    ),
    path(
        "dashboard/department/<int:department_id>/program-mappings/",
        views.department_mappings,
        name="department-mappings",
    ),
    path("dashboard/instructor/offerings/<int:offering_id>/insights/",
         insights.insights, name="course-insights"),
    path("dashboard/instructor/offerings/<int:offering_id>/compare/",
         insights.insights, {"compare": True}, name="course-comparison"),
    path(
        "dashboard/instructor/offerings/<int:offering_id>/assessments/<int:assessment_id>/grades/<int:enrollment_id>/history/",
        audit.history, name="grade-history",
    ),
    path(
        "dashboard/instructor/offerings/<int:offering_id>/assessments/<int:assessment_id>/activity/",
        audit.history, name="grade-activity",
    ),
    path("admin/bulk-import/", bulk_import, name="bulk-import"),
    path("admin/performance/", database_evidence, name="database-evidence"),
    path("admin/", admin.site.urls),
]
