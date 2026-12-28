"""Create-only import. Preview builds unsaved models. Confirmation repeats all checks."""
import csv
import re
from dataclasses import dataclass
from datetime import date
from io import StringIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import transaction

from academics.models import (
    AcademicTerm, Assessment, AssessmentLOMapping, Course, CourseOffering, Department,
    Enrollment, InstructorProfile, LearningOutcome, LOPOMapping, ProgramOutcome, StudentProfile,
)

from .formats import ACCOUNTS, FORMATS, OPTIONAL


MAX_ROWS = 500
MAX_BYTES = 512 * 1024


def read_csv(upload, spec):
    if not upload or not upload.name.lower().endswith(".csv") or upload.size > MAX_BYTES:
        raise ValidationError("Choose a CSV file up to 512 KiB.")
    try:
        text = upload.read(MAX_BYTES + 1).decode("utf-8-sig")
        if "\x00" in text:
            raise ValidationError("Remove null characters and save as UTF-8.")
        reader = csv.reader(StringIO(text, newline=""), strict=True)
        if next(reader, None) != spec.header:
            raise ValidationError("Use the template header exactly, including its column order.")
        records = []
        for values in reader:
            if len(records) >= MAX_ROWS:
                raise ValidationError("Use at most 500 records per file.")
            if len(values) != len(spec.header):
                raise ValidationError(f"Row {reader.line_num} needs {len(spec.header)} columns.")
            records.append((reader.line_num, values))
    except UnicodeDecodeError as exc:
        raise ValidationError("Save the CSV as UTF-8.") from exc
    except csv.Error as exc:
        raise ValidationError(f"Check quoting and field lengths near row {reader.line_num}.") from exc
    if not records:
        raise ValidationError("Add at least one data row below the header.")
    return records


@dataclass
class Row:
    number: int
    values: list
    error: str = ""
    warning: str = ""


def clean_values(spec, row):
    fields = dict(zip(spec.header, row.values))
    for name, value in fields.items():
        if name not in OPTIONAL and not value:
            raise ValidationError(f"Enter a value for {name}.")
        if name in ("lo", "po"):
            if not re.fullmatch(r"[0-9]{1,10}", value):
                raise ValidationError(f"Use a positive whole number for {name}.")
            fields[name] = int(value)
            if not 1 <= fields[name] <= (11 if name == "po" else 2147483647):
                raise ValidationError(f"{name.upper()} number is out of range.")
        if name == "weight":
            pattern = r"[0-9]+" if spec is FORMATS["lo_po"] else r"[0-9]+(?:[.][0-9]{1,4})?"
            if len(value) > 16 or not re.fullmatch(pattern, value):
                raise ValidationError("Use the weight format shown in the template guidance.")
        if name in ("start_date", "end_date") and not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            raise ValidationError(f"Use YYYY-MM-DD for {name}.")
        if name in ("start_date", "end_date"):
            try:
                fields[name] = date.fromisoformat(value)
            except ValueError as exc:
                raise ValidationError(f"Invalid calendar date for {name}.") from exc
        if name == "username" and get_user_model().normalize_username(value) != value:
            raise ValidationError("Use a normalized username without compatibility characters.")
    return fields


class Batch:
    def __init__(self, kind, *, locking=False):
        self.kind = kind
        self.spec = FORMATS[kind]
        self.locking = locking
        self.cache = {}
        self.seen = {}
        self.pending = []
        self.dependencies = []

    def resolve(self, model, label, **lookup):
        key = (model, tuple(lookup.items()))
        if key not in self.cache:
            query = model.objects.all()
            if model in (StudentProfile, InstructorProfile):
                query = query.select_related("user")
            if model is CourseOffering:
                query = query.select_related("course")
            if self.locking:
                query = query.select_for_update(no_key=True)
            try:
                self.cache[key] = query.get(**lookup)
            except ObjectDoesNotExist as exc:
                raise ValidationError(f"Unknown {label}. Check identifiers and import its prerequisites first.") from exc
        obj = self.cache[key]
        self.dependencies.append([model._meta.label, obj.pk])
        return obj

    def account(self, data, department):
        user = get_user_model()(username=data["username"], first_name=data["first_name"],
                                last_name=data["last_name"])
        user.set_unusable_password()
        user.full_clean()
        if self.kind == "heads":
            if department.head_id is not None:
                raise ValidationError("This department already has a head. No replacement is permitted.")
            return user, department
        if self.kind == "students":
            profile = StudentProfile(student_number=data["student_number"], department=department)
        else:
            profile = InstructorProfile()
        # A new account has no PK or group until confirmation. Validate both again after linking.
        profile.full_clean(exclude=["user"])
        return user, profile

    def build(self, d):
        kind = self.kind
        if kind == "departments":
            return Department(**d)
        if kind == "terms":
            return AcademicTerm(**d)
        dept = self.resolve(Department, "department", code=d["department"]) if "department" in d else None
        if kind in ACCOUNTS:
            return self.account(d, dept)
        if kind == "program":
            return ProgramOutcome(department=dept, number=d["po"], wording=d["wording"])
        if kind == "courses":
            return Course(department=dept, code=d["course"], title=d["title"])
        course = self.resolve(Course, "course in this department", department=dept, code=d["course"])
        term = self.resolve(AcademicTerm, "academic term", code=d["term"])
        if kind == "offerings":
            instructor = self.resolve(InstructorProfile, "instructor", user__username=d["instructor"])
            return CourseOffering(course=course, term=term, instructor=instructor)
        offering = self.resolve(CourseOffering, "course offering", course=course, term=term)
        if kind == "enrollments":
            student = self.resolve(StudentProfile, "student number", student_number=d["student_number"])
            return Enrollment(offering=offering, student=student)
        if kind == "learning":
            return LearningOutcome(offering=offering, number=d["lo"], description=d["description"])
        if kind == "assessments":
            return Assessment(offering=offering, title=d["assessment"], weight=d["weight"])
        lo = self.resolve(LearningOutcome, "LO in this offering", offering=offering, number=d["lo"])
        if kind == "assessment_lo":
            exam = self.resolve(Assessment, "assessment in this offering", offering=offering, title=d["assessment"])
            return AssessmentLOMapping(assessment=exam, learning_outcome=lo, weight=d["weight"])
        po = self.resolve(ProgramOutcome, "PO in this department", department=dept, number=d["po"])
        return LOPOMapping(learning_outcome=lo, program_outcome=po, weight=d["weight"])

    def validate(self, records):
        rows = []
        for number, raw in records:
            row = Row(number, [v.strip() for v in raw])
            rows.append(row)
            if raw != row.values:
                row.warning = "Outer whitespace trimmed."
            try:
                data = clean_values(self.spec, row)
                for key in self.spec.identities:
                    identity = (key, tuple(data[field] for field in key.split()))
                    if identity in self.seen:
                        raise ValidationError(f"Duplicate {key} from row {self.seen[identity]}.")
                    self.seen[identity] = number
                obj = self.build(data)
                if self.kind not in ACCOUNTS:
                    obj.full_clean()
                self.pending.append(obj)
            except ValidationError as exc:
                if hasattr(exc, "message_dict"):
                    row.error = " ".join(
                        ("" if field == "__all__" else field + " — ") + " ".join(messages)
                        for field, messages in exc.message_dict.items()
                    )
                else:
                    row.error = " ".join(exc.messages)
        return rows


def create_account(kind, user, target):
    # No CSV field can set a password, group name, staff or superuser privilege.
    user.save(force_insert=True)
    if kind == "heads":
        target.head = user
        target.full_clean()
        target.save(update_fields=["head"])
        return
    group = "Student" if kind == "students" else "Instructor"
    user.groups.add(Group.objects.get_or_create(name=group)[0])
    target.user = user
    target.full_clean()
    target.save(force_insert=True)


@transaction.atomic
def confirm(kind, records, dependencies):
    batch = Batch(kind, locking=True)
    rows = batch.validate(records)
    if any(row.error for row in rows) or batch.dependencies != dependencies:
        raise ValidationError("Records or dependencies changed. Review a fresh preview.")
    for obj in batch.pending:
        if kind in ACCOUNTS:
            create_account(kind, *obj)
        else:
            obj.save(force_insert=True)
    return len(rows)
