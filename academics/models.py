from datetime import datetime, time, timedelta
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Department(models.Model):
    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=200)
    head = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="headed_departments",
    )

    class Meta:
        ordering = ("code",)

    def __str__(self):
        return f"{self.code} — {self.name}"


class AcademicTerm(models.Model):
    code = models.CharField(max_length=30, unique=True)
    name = models.CharField(max_length=100)
    start_date = models.DateField()
    end_date = models.DateField()

    class Meta:
        ordering = ("-start_date", "code")
        constraints = [
            models.CheckConstraint(
                condition=models.Q(end_date__gt=models.F("start_date")),
                name="academic_term_end_after_start",
            ),
        ]

    def clean(self):
        super().clean()
        if self.start_date and self.end_date and self.end_date <= self.start_date:
            raise ValidationError({"end_date": "End date must be after start date."})

    def __str__(self):
        return self.name


class ProgramOutcome(models.Model):
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="program_outcomes"
    )
    number = models.PositiveSmallIntegerField(
        validators=(MinValueValidator(1), MaxValueValidator(11))
    )
    wording = models.TextField()

    class Meta:
        ordering = ("department__code", "number")
        constraints = [
            models.UniqueConstraint(
                fields=("department", "number"), name="unique_department_po_number"
            ),
            models.CheckConstraint(
                condition=models.Q(number__gte=1, number__lte=11),
                name="program_outcome_number_1_to_11",
            ),
        ]

    def __str__(self):
        return f"{self.department.code} PO {self.number}"


class InstructorProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="instructor_profile"
    )

    def __str__(self):
        return self.user.get_username()

    @classmethod
    def eligible(cls):
        return cls.objects.filter(user__is_active=True, user__groups__name="Instructor")


class Course(models.Model):
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="courses")
    code = models.CharField(max_length=30)
    title = models.CharField(max_length=200)

    class Meta:
        ordering = ("department__code", "code")
        constraints = [
            models.UniqueConstraint(fields=("department", "code"), name="unique_department_course_code")
        ]

    def __str__(self):
        return f"{self.code} — {self.title}"


class CourseOffering(models.Model):
    course = models.ForeignKey(Course, on_delete=models.PROTECT, related_name="offerings")
    term = models.ForeignKey(AcademicTerm, on_delete=models.PROTECT, related_name="offerings")
    instructor = models.ForeignKey(
        InstructorProfile, on_delete=models.PROTECT, related_name="offerings"
    )

    class Meta:
        ordering = ("-term__start_date", "course__code")
        constraints = [
            models.UniqueConstraint(fields=("course", "term"), name="unique_course_term_offering")
        ]

    def __str__(self):
        return f"{self.course.code} — {self.term.code}"

    def clean(self):
        super().clean()
        if self.instructor_id and not InstructorProfile.eligible().filter(pk=self.instructor_id).exists():
            raise ValidationError({"instructor": "Select an active instructor."})


class CalendarEvent(models.Model):
    department = models.ForeignKey(Department, on_delete=models.PROTECT)
    term = models.ForeignKey(AcademicTerm, on_delete=models.PROTECT)
    offering = models.ForeignKey(CourseOffering, on_delete=models.PROTECT, blank=True, null=True)
    title = models.CharField(max_length=120)
    start_date = models.DateField()
    end_date = models.DateField()
    start_time = models.TimeField(blank=True, null=True)
    end_time = models.TimeField(blank=True, null=True)
    location = models.CharField(max_length=120, blank=True)
    notes = models.TextField(max_length=1000, blank=True)

    class Meta:
        ordering = ("start_date", "start_time", "title", "pk")
        constraints = [
            models.CheckConstraint(
                condition=models.Q(end_date__gte=models.F("start_date")),
                name="calendar_event_date_order",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(offering=None, start_time=None, end_time=None)
                    | models.Q(
                        offering__isnull=False, start_time__isnull=False, end_time__isnull=False,
                        end_time__gt=models.F("start_time"), end_date=models.F("start_date"),
                    )
                ),
                name="calendar_event_exam_times",
            ),
            models.UniqueConstraint(
                fields=("department", "term", "offering", "title", "start_date"),
                nulls_distinct=False, name="calendar_event_unique",
            ),
        ]

    def __str__(self):
        return self.title

    def clean(self):
        super().clean()
        errors = {}
        if self.term_id and self.start_date and self.end_date:
            if self.start_date < self.term.start_date or self.end_date > self.term.end_date:
                errors["start_date"] = "Choose dates within the selected academic term."
            if self.end_date < self.start_date:
                errors["end_date"] = "End date must be on or after the start date."
        if self.offering_id:
            if self.offering.term_id != self.term_id or self.offering.course.department_id != self.department_id:
                errors["offering"] = "Choose a course from the selected department and term."
            if self.start_date != self.end_date:
                errors["end_date"] = "An exam must finish on the same day."
            if not self.start_time or not self.end_time or self.end_time <= self.start_time:
                errors["end_time"] = "Enter a start time and a later end time."
        elif self.start_time or self.end_time:
            errors["start_time"] = "Choose a course to schedule an exam."
        if errors:
            raise ValidationError(errors)


class LearningOutcome(models.Model):
    offering = models.ForeignKey(
        CourseOffering, on_delete=models.PROTECT, related_name="learning_outcomes"
    )
    number = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    description = models.TextField()

    class Meta:
        ordering = ("number",)
        constraints = [
            models.UniqueConstraint(
                fields=("offering", "number"), name="unique_offering_lo_number"
            ),
            models.CheckConstraint(condition=models.Q(number__gte=1), name="positive_lo_number"),
        ]

    def __str__(self):
        return f"{self.offering} LO {self.number}"


class LOPOMapping(models.Model):
    learning_outcome = models.ForeignKey(
        LearningOutcome, on_delete=models.PROTECT, related_name="program_mappings"
    )
    program_outcome = models.ForeignKey(
        ProgramOutcome, on_delete=models.PROTECT, related_name="learning_mappings"
    )
    weight = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )

    class Meta:
        ordering = ("learning_outcome__number", "program_outcome__number")
        constraints = [
            models.UniqueConstraint(
                fields=("learning_outcome", "program_outcome"), name="unique_lo_po_mapping"
            ),
            models.CheckConstraint(
                condition=models.Q(weight__range=(1, 5)), name="valid_lo_po_weight"
            ),
        ]

    def clean(self):
        super().clean()
        if self.learning_outcome_id and self.program_outcome_id:
            department_id = self.learning_outcome.offering.course.department_id
            if self.program_outcome.department_id != department_id:
                raise ValidationError({"program_outcome": "Choose an outcome from the course department."})

    def save(self, *args, **kwargs):
        self.clean()
        return super().save(*args, **kwargs)


class Assessment(models.Model):
    offering = models.ForeignKey(
        CourseOffering, on_delete=models.PROTECT, related_name="assessments"
    )
    title = models.CharField(max_length=200)
    weight = models.DecimalField(
        max_digits=7, decimal_places=4,
        validators=[MinValueValidator(Decimal("0.0001")), MaxValueValidator(100)],
    )

    class Meta:
        ordering = ("title",)
        constraints = [
            models.UniqueConstraint(fields=("offering", "title"), name="unique_offering_assessment"),
            models.CheckConstraint(
                condition=models.Q(weight__gt=0, weight__lte=100), name="valid_assessment_weight"
            ),
        ]

    def __str__(self):
        return f"{self.offering} — {self.title}"


class AssessmentLOMapping(models.Model):
    assessment = models.ForeignKey(Assessment, on_delete=models.PROTECT, related_name="mappings")
    learning_outcome = models.ForeignKey(
        LearningOutcome, on_delete=models.PROTECT, related_name="assessment_mappings"
    )
    weight = models.DecimalField(
        max_digits=7, decimal_places=4,
        validators=[MinValueValidator(Decimal("0.0001")), MaxValueValidator(100)],
    )

    class Meta:
        ordering = ("learning_outcome__number",)
        constraints = [
            models.UniqueConstraint(
                fields=("assessment", "learning_outcome"), name="unique_assessment_lo_mapping"
            ),
            models.CheckConstraint(
                condition=models.Q(weight__gt=0, weight__lte=100), name="valid_assessment_lo_weight"
            ),
        ]

    def clean(self):
        super().clean()
        if self.assessment_id and self.learning_outcome_id:
            if self.assessment.offering_id != self.learning_outcome.offering_id:
                raise ValidationError({"learning_outcome": "Choose an outcome from this offering."})

    def save(self, *args, **kwargs):
        self.clean()
        return super().save(*args, **kwargs)


class StudentProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="student_profile",
    )
    student_number = models.CharField(max_length=30, unique=True)
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="students")

    def __str__(self):
        return f"{self.student_number} — {self.user.get_username()}"

    def clean(self):
        super().clean()
        if self.user_id and (
            not self.user.is_active or not self.user.groups.filter(name="Student").exists()
        ):
            raise ValidationError({"user": "Student must be active and in the Student group."})


class Enrollment(models.Model):
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.PROTECT,
        related_name="enrollments",
    )
    offering = models.ForeignKey(
        CourseOffering,
        on_delete=models.PROTECT,
        related_name="enrollments",
    )

    class Meta:
        ordering = ("offering__course__code", "student__student_number")
        constraints = [
            models.UniqueConstraint(
                fields=("student", "offering"), name="unique_student_offering_enrollment"
            )
        ]

    def __str__(self):
        return f"{self.student.student_number} — {self.offering}"

    def clean(self):
        super().clean()
        if self.student_id:
            user = self.student.user
            if not user.is_active or not user.groups.filter(name="Student").exists():
                raise ValidationError({"student": "Student must be active and in the Student group."})
            if self.offering_id and self.student.department_id != self.offering.course.department_id:
                raise ValidationError({"student": "Select a student from the offering's department."})


class Grade(models.Model):
    enrollment = models.ForeignKey(Enrollment, on_delete=models.PROTECT, related_name="grades")
    assessment = models.ForeignKey(Assessment, on_delete=models.PROTECT, related_name="grades")
    score = models.DecimalField(
        max_digits=5, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(100)]
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("enrollment", "assessment"), name="unique_enrollment_assessment_grade"
            ),
            models.CheckConstraint(condition=models.Q(score__range=(0, 100)), name="valid_grade_score"),
        ]

    def clean(self):
        super().clean()
        if self.enrollment_id and self.assessment_id:
            if self.enrollment.offering_id != self.assessment.offering_id:
                raise ValidationError({"enrollment": "Select an enrollment in the assessment's offering."})

    def save(self, *args, **kwargs):
        self.clean()
        return super().save(*args, **kwargs)


class GradeChange(models.Model):
    """Point-in-time identifiers survive removal or reassignment of a grade."""

    grade_id = models.BigIntegerField()
    enrollment_id = models.BigIntegerField()
    assessment_id = models.BigIntegerField()
    offering_id = models.BigIntegerField()
    student_id = models.BigIntegerField()
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    changed_at = models.DateTimeField()
    source = models.CharField(max_length=12)
    operation = models.CharField(max_length=8)
    previous = models.DecimalField(max_digits=5, decimal_places=2, null=True)
    current = models.DecimalField(max_digits=5, decimal_places=2, null=True)

    class Meta:
        ordering = ("-changed_at", "-pk")
        default_permissions = ()
        indexes = [
            models.Index(
                fields=["enrollment_id", "assessment_id", "-changed_at", "-id"],
                name="grade_event_lookup",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(operation="create", previous=None, current__isnull=False)
                    | models.Q(operation="delete", current=None, previous__isnull=False)
                    | (models.Q(operation="update", previous__isnull=False, current__isnull=False)
                       & ~models.Q(previous=models.F("current")))
                ),
                name="grade_change_valid_transition",
            ),
            models.CheckConstraint(
                condition=models.Q(source__in=("manual", "csv", "database")),
                name="grade_change_known_source",
            ),
            models.CheckConstraint(
                condition=models.Q(previous__range=(0, 100), current__range=(0, 100)),
                name="grade_change_valid_scores",
            ),
        ]


OFFICE_TIMES = tuple(
    time(hour, minute)
    for hour in (9, 10, 11, 13, 14, 15)
    for minute in (0, 30)
)


class Reservation(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        CANCELLED = "cancelled", "Cancelled"

    student = models.ForeignKey(StudentProfile, on_delete=models.PROTECT, related_name="reservations")
    instructor = models.ForeignKey(InstructorProfile, on_delete=models.PROTECT, related_name="reservations")
    start_date = models.DateField()
    start_time = models.TimeField()
    topic = models.CharField(max_length=160, blank=True)
    status = models.CharField(max_length=10, choices=Status, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("start_date", "start_time", "pk")
        constraints = [
            models.CheckConstraint(
                condition=models.Q(start_date__iso_week_day__lte=5, start_time__in=OFFICE_TIMES),
                name="office_weekday_fixed_slot",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=("pending", "approved", "rejected", "cancelled")),
                name="office_valid_status",
            ),
        ] + [
            models.UniqueConstraint(
                fields=(participant, "start_date", "start_time"),
                condition=models.Q(status__in=("pending", "approved")),
                name=f"office_unique_active_{participant}",
            ) for participant in ("student", "instructor")
        ]

    @property
    def end_time(self):
        return (datetime.combine(self.start_date, self.start_time) + timedelta(minutes=30)).time()


class Notification(models.Model):
    class Kind(models.TextChoices):
        REQUEST = "request", "New office hours request"
        APPROVED = "approved", "Office hours approved"
        REJECTED = "rejected", "Office hours rejected"
        CANCELLED = "cancelled", "Office hours cancelled"
        OFFICE_DAY = "office_day", "Office hours in 1 day"
        EXAM_WEEK = "exam_week", "Exam in 7 days"
        EXAM_DAY = "exam_day", "Exam in 1 day"

    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    kind = models.CharField(max_length=12, choices=Kind)
    reservation = models.ForeignKey(Reservation, on_delete=models.CASCADE, null=True)
    exam = models.ForeignKey(CalendarEvent, on_delete=models.CASCADE, null=True)
    # Remember the schedule that triggered an exam reminder, even after a reschedule.
    exam_date = models.DateField(null=True)
    exam_time = models.TimeField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True)

    class Meta:
        ordering = ("-created_at", "-pk")
        indexes = [models.Index(fields=("recipient", "-created_at", "-id"), name="notice_inbox")]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(reservation__isnull=False, exam__isnull=True,
                             exam_date__isnull=True, exam_time__isnull=True)
                    | models.Q(reservation__isnull=True, exam__isnull=False,
                               exam_date__isnull=False, exam_time__isnull=False)
                ),
                name="notice_one_source",
            ),
            models.UniqueConstraint(
                fields=("recipient", "reservation", "kind"), name="unique_reservation_notice",
            ),
            models.UniqueConstraint(
                fields=("recipient", "exam", "exam_date", "exam_time", "kind"),
                name="unique_exam_reminder",
            ),
        ]
