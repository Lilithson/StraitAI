from calendar import Calendar, monthrange
from dataclasses import dataclass
from datetime import date, time, timedelta
from zlib import crc32

from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from academics.models import AcademicTerm, CalendarEvent, CourseOffering, Department, Reservation
from academics.office_hours import participant_reservations
from academics.views import workspace_name


def calendar_scope(user):
    departments = Department.objects.all()
    offerings = CourseOffering.objects.all()
    role = "superuser" if user.is_superuser else workspace_name(user)
    if role == "department-dashboard":
        departments = departments.filter(head=user)
        offerings = offerings.filter(course__department__in=departments)
    elif role == "instructor-dashboard":
        offerings = offerings.filter(instructor__user=user)
        departments = departments.filter(courses__offerings__in=offerings).distinct()
    elif role == "student-dashboard":
        departments = departments.filter(students__user=user)
        offerings = offerings.filter(enrollments__student__user=user, course__department__in=departments)
    elif role != "superuser":
        raise PermissionDenied
    events = CalendarEvent.objects.filter(department__in=departments).filter(
        Q(offering=None) | Q(offering__in=offerings)
    ).select_related("term", "department", "offering__course")
    return {
        "role": role.split("-")[0],
        "workspace": f"workspace/{role.split('-')[0]}.html",
        "can_manage": role in ("superuser", "department-dashboard"),
        "departments": departments, "offerings": offerings, "events": events,
    }


@dataclass
class TermDate:
    term: AcademicTerm
    title: str
    start_date: date
    offering = None
    start_time = None

    @property
    def end_date(self):
        return self.start_date


@dataclass
class OfficeHoursEntry:
    reservation: Reservation
    counterpart: str
    offering = None
    title = "Office Hours"

    @property
    def start_date(self):
        return self.reservation.start_date

    end_date = start_date

    @property
    def start_time(self):
        return self.reservation.start_time

    @property
    def end_time(self):
        return self.reservation.end_time


def academic_entries(terms, events, meetings=()):
    entries = [*events, *meetings]
    for term in terms:
        entries.extend([
            TermDate(term, "Term begins", term.start_date),
            TermDate(term, "Term ends", term.end_date),
        ])
    return sorted(entries, key=lambda item: (item.start_date, item.start_time or time.min))


def calendar_weeks(dates, entries):
    # Keep each range on the same row across week boundaries. Reuse a row
    # only after its previous event has ended.
    lanes = []
    for item in entries:
        lane = next((i for i, previous in enumerate(lanes)
                     if previous.end_date < item.start_date), len(lanes))
        item.lane = lane
        if isinstance(item, OfficeHoursEntry):
            item.color = "office"
        elif item.offering:
            item.color = "exam"
        else:
            preferred = crc32(item.title.encode()) % 6
            used = {other.color for other in lanes if other.end_date >= item.start_date}
            if lane < len(lanes) and (item.start_date - lanes[lane].end_date).days == 1:
                used.add(lanes[lane].color)
            item.color = preferred
            for offset in range(6):
                color = (preferred + offset) % 6
                if color not in used:
                    item.color = color
                    break
        if lane == len(lanes):
            lanes.append(item)
        else:
            lanes[lane] = item

    weeks = []
    for week in dates:
        bands = []
        for item in entries:
            if item.start_date > week[-1] or item.end_date < week[0]:
                continue
            bands.append({
                "item": item,
                "first": max(item.start_date, week[0]).isoweekday(),
                "last": min(item.end_date, week[-1]).isoweekday(),
                "starts": item.start_date >= week[0],
                "ends": item.end_date <= week[-1],
            })
        weeks.append({
            "days": [
                (day, [band["item"] for band in bands
                       if band["first"] <= day.isoweekday() <= band["last"]])
                for day in week
            ],
            "bands": bands,
            "rows": max((band["item"].lane + 1 for band in bands), default=1),
        })
    return weeks


def parse_day(value):
    try:
        day = date.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return day if 2 <= day.year <= 9998 else None


@login_required
@require_safe
def calendar(request):
    context = calendar_scope(request.user)
    today = timezone.localdate()
    month = (parse_day(request.GET.get("month")) or today).replace(day=1)
    last = month.replace(day=monthrange(month.year, month.month)[1])
    view = request.GET.get("view")
    if view not in ("academic", "exams"):
        view = "month"
    terms = list(AcademicTerm.objects.all())
    selected = next((term for term in terms if str(term.pk) == request.GET.get("term")), None)
    if not selected and terms:
        selected = next((term for term in terms if term.start_date <= last and term.end_date >= month), terms[0])
    events = context["events"]
    context.update(view=view, today=today, month=month, terms=terms, selected=selected)
    if view == "month":
        dates = Calendar().monthdatescalendar(month.year, month.month)
        meetings = []
        reservations = participant_reservations(request.user, context["role"]).filter(
            status=Reservation.Status.APPROVED, start_date__range=(dates[0][0], dates[-1][-1]),
        )
        for row in reservations:
            other = row.student.user if context["role"] == "instructor" else row.instructor.user
            meetings.append(OfficeHoursEntry(row, other.get_full_name() or other.get_username()))
        entries = academic_entries(
            terms, events.filter(start_date__lte=dates[-1][-1], end_date__gte=dates[0][0]), meetings,
        )
        day = parse_day(request.GET.get("day"))
        if day and not month <= day <= last:
            day = None
        context.update(
            previous=month - timedelta(days=1), following=last + timedelta(days=1),
            day=day,
            weeks=calendar_weeks(dates, entries),
            entries=[item for item in entries if item.start_date <= (day or last)
                     and item.end_date >= (day or month)],
        )
    elif view == "academic":
        context["entries"] = academic_entries(
            [selected] if selected else [], events.filter(term=selected, offering=None)
        )
    else:
        context["entries"] = events.filter(term=selected, offering__isnull=False)
    return render(request, "academics/calendar.html", context)


class EventForm(forms.ModelForm):
    class Meta:
        model = CalendarEvent
        fields = ("department", "term", "offering", "title", "start_date", "end_date",
                  "start_time", "end_time", "location", "notes")
        widgets = {
            "start_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "end_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "start_time": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
            "end_time": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, scope, exam, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["department"].queryset = scope["departments"]
        if exam:
            del self.fields["department"]
            del self.fields["term"]
            self.fields["offering"].queryset = scope["offerings"].select_related("course", "term")
            self.fields["offering"].label_from_instance = lambda row: f"{row.course} · {row.term}"
            self.fields["offering"].label = "Course offering"
            self.fields["offering"].required = True
            self.fields["title"].label = "Exam name"
            self.fields["start_date"].label = "Exam date"
            for field in ("start_time", "end_time", "location"):
                self.fields[field].required = True
            del self.fields["end_date"]
        else:
            for field in ("offering", "start_time", "end_time"):
                del self.fields[field]
            self.fields["end_date"].required = False
            self.fields["end_date"].help_text = "Leave blank for a single day."

    def clean(self):
        data = super().clean()
        if offering := data.get("offering"):
            self.instance.department_id = offering.course.department_id
            self.instance.term_id = offering.term_id
        if data.get("start_date") and not data.get("end_date"):
            self.instance.end_date = data["start_date"]
            data["end_date"] = data["start_date"]
        return data


@login_required
@require_safe
def event_detail(request, pk):
    context = calendar_scope(request.user)
    context["event"] = get_object_or_404(context["events"], pk=pk)
    return render(request, "academics/calendar_detail.html", context)


@login_required
@require_http_methods(["GET", "POST"])
def event_form(request, pk=None):
    context = calendar_scope(request.user)
    if not context["can_manage"]:
        raise PermissionDenied
    event = get_object_or_404(context["events"], pk=pk) if pk else None
    exam = bool(event.offering_id) if event else request.GET.get("type") == "exam"
    initial = {}
    if not event:
        initial = {"start_date": parse_day(request.GET.get("day")), "term": request.GET.get("term")}
        if len(context["departments"]) == 1:
            initial["department"] = context["departments"][0]
    form = EventForm(request.POST if request.method == "POST" else None, instance=event,
                     scope=context, exam=exam, initial=initial)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                saved = form.save()
        except IntegrityError:
            form.add_error(None, "An event with this name and date already exists.")
        else:
            return redirect("calendar-detail", pk=saved.pk)
    context.update(form=form, event=event, exam=exam)
    return render(request, "academics/calendar_form.html", context)


@login_required
@require_POST
def event_delete(request, pk):
    context = calendar_scope(request.user)
    if not context["can_manage"]:
        raise PermissionDenied
    event = get_object_or_404(context["events"], pk=pk)
    month = event.start_date.isoformat()
    event.delete()
    return redirect(f"{reverse('calendar')}?month={month}")
