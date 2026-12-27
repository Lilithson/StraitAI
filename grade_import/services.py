import csv
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from io import StringIO

from django.core.exceptions import ValidationError

from academics.models import Grade


HEADER = ["student_number", "score"]
MAX_BYTES = 1024 * 1024
MAX_ROWS = 5000


@dataclass
class PreviewRow:
    number: int
    student_number: str
    enrollment_id: int | None = None
    original: Decimal | None = None
    score: Decimal | None = None
    error: str = ""


def read_csv(upload):
    if not upload.name.lower().endswith(".csv") or upload.size > MAX_BYTES:
        raise ValidationError("Choose a CSV file up to 1 MB.")
    try:
        text = upload.read().decode("utf-8-sig")
        if "\x00" in text:
            raise ValidationError("The CSV contains a null character. Save it as UTF-8 text.")
        reader = csv.reader(StringIO(text, newline=""), strict=True)
        if next(reader, None) != HEADER:
            raise ValidationError("Use the header student_number,score.")
        records = []
        for fields in reader:
            if len(records) >= MAX_ROWS:
                raise ValidationError("Use at most 5,000 rows per file.")
            records.append((reader.line_num, fields))
    except (UnicodeDecodeError, csv.Error) as exc:
        raise ValidationError("Check the CSV quoting and save the file as UTF-8.") from exc
    if not records:
        raise ValidationError("Add at least one grade row.")
    return records


def preview_rows(assessment, records):
    numbers = Counter(fields[0].strip() for _, fields in records if fields)
    roster = dict(assessment.offering.enrollments.filter(
        student__student_number__in=numbers,
        student__department_id=assessment.offering.course.department_id,
    ).values_list("student__student_number", "pk"))
    grades = dict(assessment.grades.filter(enrollment_id__in=roster.values()).values_list(
        "enrollment_id", "score"
    ))
    score_field = Grade._meta.get_field("score")
    rows = []
    for number, fields in records:
        student_number = fields[0].strip() if fields else ""
        row = PreviewRow(number, student_number)
        rows.append(row)
        if len(fields) != 2:
            row.error = "Expected two columns."
        elif not student_number:
            row.error = "Enter a student number."
        elif numbers[student_number] > 1:
            row.error = "Duplicate student number."
        elif student_number not in roster:
            row.error = "Student is not enrolled in this offering."
        else:
            row.enrollment_id = roster[student_number]
            row.original = grades.get(row.enrollment_id)
            try:
                row.score = score_field.clean(fields[1].strip(), None)
            except ValidationError as exc:
                row.error = " ".join(exc.messages)
    return rows


def save_batch(assessment, rows):
    """Called inside the same offering lock used by individual grade entry."""
    ids = [enrollment_id for _, enrollment_id, _, _, _ in rows]
    enrollments = dict(assessment.offering.enrollments.filter(
        pk__in=ids, student__department_id=assessment.offering.course.department_id,
    ).select_for_update(of=("self",)).order_by("pk").values_list("pk", "student__student_number"))
    grades = {
        grade.enrollment_id: grade
        for grade in assessment.grades.filter(enrollment_id__in=ids).select_for_update()
    }
    created, updated = [], []
    for number, enrollment_id, student_number, original, score in rows:
        if enrollments.get(enrollment_id) != student_number:
            raise ValidationError(f"Row {number}: Enrollment changed. Upload the file again.")
        grade = grades.get(enrollment_id)
        previous = Decimal(original) if original is not None else None
        if (grade.score if grade else None) != previous:
            raise ValidationError(f"Row {number}: Grade changed. Upload the file again.")
        value = Decimal(score)
        if grade is None:
            created.append(Grade(enrollment_id=enrollment_id, assessment=assessment, score=value))
        elif grade.score != value:
            grade.score = value
            updated.append(grade)
    Grade.objects.bulk_create(created)
    Grade.objects.bulk_update(updated, ["score"])
    return len(created), len(updated), len(rows) - len(created) - len(updated)
