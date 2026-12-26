from django.contrib import admin

from academics.models import AcademicTerm, Department, ProgramOutcome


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
        return request.user.is_superuser or Department.objects.filter(head=request.user).exists()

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
        return request.user.is_superuser or Department.objects.filter(head=request.user).exists()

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
        return request.user.is_superuser or Department.objects.filter(head=request.user).exists()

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
