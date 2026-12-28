from django.contrib import admin

from academics.models import (
    AcademicTerm,
    Course,
    CourseOffering,
    Department,
    InstructorProfile,
    ProgramOutcome,
    Enrollment,
    StudentProfile,
)


def can_access_academic_module(user):
    # Django also builds the module list while rendering the anonymous login page.
    return user.is_authenticated and (user.is_superuser or user.headed_departments.exists())


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "head")
    search_fields = ("code", "name", "head__username")

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        if request.user.is_superuser:
            return queryset
        return queryset.filter(head=request.user)

    def has_module_permission(self, request):
        return can_access_academic_module(request.user)

    def has_view_permission(self, request, obj=None):
        if request.user.is_superuser:
            return True
        if obj is None:
            return Department.objects.filter(head=request.user).exists()
        return obj.head_id == request.user.pk

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        if request.user.is_superuser:
            return True
        return obj is not None and obj.head_id == request.user.pk

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser

    def get_readonly_fields(self, request, obj=None):
        if request.user.is_superuser or obj is None:
            return ()
        return ("code", "head")


@admin.register(AcademicTerm)
class AcademicTermAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "start_date", "end_date")
    search_fields = ("code", "name")
    ordering = ("-start_date",)

    def has_module_permission(self, request):
        return can_access_academic_module(request.user)

    def has_add_permission(self, request):
        return request.user.is_superuser or Department.objects.filter(head=request.user).exists()

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser or Department.objects.filter(head=request.user).exists()

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser or Department.objects.filter(head=request.user).exists()

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(ProgramOutcome)
class ProgramOutcomeAdmin(admin.ModelAdmin):
    list_display = ("department", "number", "wording")
    list_filter = (("department", admin.RelatedOnlyFieldListFilter),)
    search_fields = ("department__code", "wording")
    ordering = ("department__code", "number")

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "department" and not request.user.is_superuser:
            kwargs["queryset"] = Department.objects.filter(head=request.user)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def get_queryset(self, request):
        queryset = super().get_queryset(request).select_related("department")
        if request.user.is_superuser:
            return queryset
        return queryset.filter(department__head=request.user)

    def get_readonly_fields(self, request, obj=None):
        if obj is None or request.user.is_superuser:
            return ()
        return ("department", "number")

    def has_view_permission(self, request, obj=None):
        if request.user.is_superuser:
            return True
        if obj is None:
            return Department.objects.filter(head=request.user).exists()
        return obj.department.head_id == request.user.pk

    def has_module_permission(self, request):
        return can_access_academic_module(request.user)

    def has_add_permission(self, request):
        return request.user.is_superuser or Department.objects.filter(head=request.user).exists()

    def has_change_permission(self, request, obj=None):
        if request.user.is_superuser:
            return True
        if obj is None:
            return Department.objects.filter(head=request.user).exists()
        return obj.department.head_id == request.user.pk

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


class DepartmentScopedAdmin(admin.ModelAdmin):
    department_lookup = "department"

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        if request.user.is_superuser:
            return queryset
        return queryset.filter(**{f"{self.department_lookup}__head": request.user})

    def has_module_permission(self, request):
        return can_access_academic_module(request.user)

    def has_view_permission(self, request, obj=None):
        if obj is None:
            return self.has_module_permission(request)
        return self.get_queryset(request).filter(pk=obj.pk).exists()

    def has_add_permission(self, request):
        return self.has_module_permission(request)

    def has_change_permission(self, request, obj=None):
        return self.has_view_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(InstructorProfile)
class InstructorProfileAdmin(admin.ModelAdmin):
    list_display = ("user",)
    search_fields = ("user__username",)

    def get_readonly_fields(self, request, obj=None):
        return ("user",) if obj else ()

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "user":
            kwargs["queryset"] = db_field.remote_field.model.objects.filter(
                is_active=True, groups__name="Instructor"
            )
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(Course)
class CourseAdmin(DepartmentScopedAdmin):
    list_display = ("code", "title", "department")
    list_filter = (("department", admin.RelatedOnlyFieldListFilter),)
    search_fields = ("code", "title", "department__code")

    def get_readonly_fields(self, request, obj=None):
        return ("department",) if obj else ()

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "department" and not request.user.is_superuser:
            kwargs["queryset"] = request.user.headed_departments.all()
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(CourseOffering)
class CourseOfferingAdmin(DepartmentScopedAdmin):
    department_lookup = "course__department"
    list_display = ("course", "term", "instructor")
    list_filter = ("term", ("course__department", admin.RelatedOnlyFieldListFilter))
    list_select_related = ("course", "term", "instructor__user")

    def get_readonly_fields(self, request, obj=None):
        return ("course", "term") if obj else ()

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "course" and not request.user.is_superuser:
            kwargs["queryset"] = Course.objects.filter(department__head=request.user)
        if db_field.name == "instructor":
            kwargs["queryset"] = InstructorProfile.eligible().select_related("user")
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = ("student_number", "user", "department")
    search_fields = ("student_number", "user__username", "user__email")

    def get_readonly_fields(self, request, obj=None):
        return ("user", "department") if obj else ()

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "user":
            kwargs["queryset"] = db_field.remote_field.model.objects.filter(
                is_active=True, groups__name="Student"
            )
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(Enrollment)
class EnrollmentAdmin(DepartmentScopedAdmin):
    department_lookup = "offering__course__department"
    list_display = ("student", "offering")
    list_filter = (("offering__course__department", admin.RelatedOnlyFieldListFilter),)
    search_fields = ("student__student_number", "student__user__username", "offering__course__code")
    list_select_related = ("student__user", "offering__course__department", "offering__term")

    def has_delete_permission(self, request, obj=None):
        return self.has_view_permission(request, obj)

    def has_change_permission(self, request, obj=None):
        return False

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "student":
            students = StudentProfile.objects.filter(
                user__is_active=True, user__groups__name="Student"
            ).select_related("user")
            if not request.user.is_superuser:
                students = students.filter(department__head=request.user)
            kwargs["queryset"] = students
        if db_field.name == "offering" and not request.user.is_superuser:
            kwargs["queryset"] = CourseOffering.objects.filter(course__department__head=request.user)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)
