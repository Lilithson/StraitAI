"""Serialize already-authorized report contexts. No separate data access or scoring."""
import csv
from decimal import Decimal

from django.http import HttpResponse
from django.utils.cache import add_never_cache_headers


def cell(value):
    if value is None:
        return ""
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, str):
        # Quoting CSV is not sufficient to disarm spreadsheet formulas.
        stripped = value.lstrip().lstrip("\ufeff").lstrip()
        if value.startswith(("\t", "\r", "\n")) or stripped.startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠")):
            return "'" + value
    return value


def download(filename, rows):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="straitai-{filename}.csv"'
    add_never_cache_headers(response)
    response.write("\ufeff")
    writer = csv.writer(response, quoting=csv.QUOTE_ALL)
    for row in rows:
        writer.writerow([cell(value) for value in row])
    return response


def course_rows(context):
    offering, section = context["offering"], context["section"]
    yield ["Course", "Term", "Section", "Item", "Average / 100", "Scored", "Partial", "Missing", "Enrolled"]
    for key in ("assessments", "learning_outcomes", "program_outcomes"):
        if section != "all" and (section == "assessments") != (key == "assessments"):
            continue
        for row in context[key]:
            yield [offering.course.code, offering.term.code, key, row.label, row.average, row.scored,
                   row.partial if key != "assessments" else None, row.missing, context["student_count"]]


def department_rows(context):
    target = context["target"]
    scope = [context["department"].code, context["term"].code]
    yield ["Department", "Term", "Scope", "Outcome", "Description", "Average / 100", "Scored",
           "Partial", "Missing", "Mapped courses", "Department target", "Target status"]
    for row in context["rows"]:
        status = ""
        if row.average is not None and target is not None:
            status = "Target met" if row.average >= target else "Below target"
        yield scope + ["Department", f"PO {row.outcome.number}", row.outcome.wording, row.average,
                       row.scored, row.partial, row.missing, ", ".join(row.courses), target, status]
    for row in context.get("course_rows", []):
        yield scope + ["Course", row.label, "", row.average, row.scored, row.partial, row.missing, "", "", ""]


def student_rows(enrollments, learning_scores, program_scores):
    yield ["Course", "Term", "Type", "Item", "Description", "Score / 100", "Status",
           "Assessment weight", "Included inputs", "Total inputs", "Weighted sum", "Included weight"]
    for enrollment in enrollments:
        offering = enrollment.offering
        for exam in offering.assessments.all():
            yield [offering.course.code, offering.term.code, "Assessment", exam.title, "",
                   exam.student_score, "Not entered" if exam.student_score is None else "Recorded",
                   exam.weight, "", "", "", ""]
    for kind, scores in (("LO", learning_scores), ("PO", program_scores)):
        for result in scores:
            outcome = result.outcome
            if kind == "LO":
                course = outcome.offering
                scope = [course.course.code, course.term.code]
                text = outcome.description
            else:
                scope = ["All enrolled courses", "All terms"]
                text = outcome.wording
            status = "No data" if result.score is None else ("Partial" if result.partial else "Calculated")
            yield scope + [kind, outcome.number, text, result.score, status, "", result.available,
                           result.total, result.numerator, result.denominator]
