from datetime import date, time, timedelta

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from .calendar_views import calendar_scope
from .models import StudentProfile
from .office_hours import (
    HORIZON, Status, available_slots, change_status, eligible_instructors, fixed_slots,
    is_future, participant_reservations, request_slot,
)


class InstructorChoice(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return obj.user.get_full_name() or obj.user.get_username()


class SearchForm(forms.Form):
    instructor = InstructorChoice(queryset=None)
    day = forms.TypedChoiceField(label="Date", coerce=date.fromisoformat)

    def __init__(self, *args, student, now, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["instructor"].queryset = eligible_instructors(student)
        days = (now.date() + timedelta(days=i) for i in range(HORIZON + 1))
        self.fields["day"].choices = [
            (day.isoformat(), day.strftime("%A, %d %B %Y")) for day in days if fixed_slots(day, now)
        ]


class SlotForm(forms.Form):
    slot = forms.TypedChoiceField(
        label="Available times", widget=forms.RadioSelect, coerce=time.fromisoformat,
        error_messages={"invalid_choice": "This slot is unavailable. Choose another time."},
    )
    topic = forms.CharField(label="Meeting topic (optional)", max_length=160, required=False)


def office_scope(user):
    context = calendar_scope(user)
    if context["role"] not in ("student", "instructor"):
        raise PermissionDenied
    return context


def reservation_url(pk):
    return f"{reverse('office-hours')}#reservation-{pk}"


@login_required
@require_http_methods(["GET", "POST"])
def book(request):
    context = office_scope(request.user)
    if context["role"] != "student":
        raise PermissionDenied
    student = get_object_or_404(StudentProfile, user=request.user)
    now = timezone.localtime()
    submitting = request.method == "POST"
    data = request.POST if submitting else request.GET
    search = SearchForm(
        data if submitting or "instructor" in data else None, student=student, now=now,
        initial={"day": data.get("day"), "instructor": request.GET.get("selected")},
    )
    context.update(search=search, has_instructors=search.fields["instructor"].queryset.exists(),
                   zone=timezone.get_current_timezone_name())
    if search.is_valid():
        instructor, day = search.cleaned_data["instructor"], search.cleaned_data["day"]
        form = SlotForm(request.POST if submitting else None)
        slots = available_slots(student, instructor, day, now)
        form.fields["slot"].choices = [(slot.strftime("%H:%M"), slot.strftime("%H:%M")) for slot in slots]
        if submitting and form.is_valid():
            try:
                row = request_slot(request.user, instructor, day, **form.cleaned_data)
            except ValidationError as error:
                form.add_error(None, error)
            else:
                messages.success(request, "Request sent. Your instructor will review it.")
                return redirect(reservation_url(row.pk))
        context.update(instructor=instructor.user, day=day, form=form, slots=slots)
    return render(request, "academics/book.html", context)


@login_required
@require_safe
def office_hours(request):
    context = office_scope(request.user)
    now = timezone.localtime()
    pending, upcoming, history = [], [], []
    for row in participant_reservations(request.user, context["role"]):
        row.other = row.student.user if context["role"] == "instructor" else row.instructor.user
        row.future = is_future(row, now)
        if row.future and row.status == Status.PENDING:
            pending.append(row)
        elif row.future and row.status == Status.APPROVED:
            upcoming.append(row)
        else:
            history.append(row)
    context.update(pending=pending, upcoming=upcoming, history=reversed(history),
                   zone=timezone.get_current_timezone_name())
    return render(request, "academics/office_hours.html", context)


@login_required
@require_POST
def decide(request, pk, action):
    role = office_scope(request.user)["role"]
    try:
        row = change_status(request.user, role, pk, action)
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        messages.success(request, f"Reservation {row.status}.")
    return redirect(reservation_url(pk))
