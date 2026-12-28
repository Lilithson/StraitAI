"""Build structured facts using local labels. No academic free text goes to Gemini."""
import json
import re
from collections import defaultdict
from decimal import Decimal
from itertools import count

from django.conf import settings
from django.db.models import F, Prefetch, Q, prefetch_related_objects
from django.db.models.functions import Lower
from django.template.defaultfilters import floatformat

from academics.models import (
    AssessmentLOMapping, InstructorProfile, LearningOutcome, LOPOMapping, StudentProfile,
)
from academics.views import student_enrollments
from outcomes.services import student_scores
from reports.course import summarize_course
from reports.queries import report_rosters

from .provider import UnverifiedReply


class InsufficientData(Exception):
    pass


def number(value, places=4):
    # Match the existing score template's rounding and avoid localized JSON values.
    return None if value is None else float(floatformat(value, f"-{places}u"))


def result(item):
    status = ("unmapped" if not item.total else "no scores" if item.score is None
              else "partial" if item.partial else "complete")
    return dict(score=number(item.score, 1), status=status, available=item.available, inputs=item.total)


def aggregate(row):
    data = dict(scored=row.scored, missing=row.missing, partial=row.partial)
    if 0 < row.scored < 3:
        data["suppressed"] = True
    else:
        data["average"] = number(row.average, 1)
    return data


def display(label, values, cited):
    """Insert official values locally, never from generated prose."""
    details = []
    if "score" in values:
        if values["score"] is not None:
            details.append(f"{values['score']:g}/100")
        if values.get("status") != "complete":
            details.append(values.get("status", "not entered"))
    if "inputs" in values and values["inputs"]:
        details.append(f"{values['available']} of {values['inputs']} inputs")
    if "missing" in values:
        if values.get("average") is not None:
            details.append(f"mean {values['average']:g}/100")
        elif values.get("suppressed"):
            details.append("mean withheld")
        details.append(f"{values['scored']} scored, {values['missing']} missing")
        if values["partial"]:
            details.append(f"{values['partial']} partial")
    if "weight" in values:
        details.append(f"weight {values['weight']:g}")
    if values.get("mapped") is False:
        details.append("unmapped")
    for target, weight in values.get("links", {}).items():
        if target in cited:
            lo = target.split(".")[-1]
            details.append(f"{lo} mapping weight {weight:g}")
    if "enrolled" in values:
        details.append(f"{values['enrolled']} enrolled")
    return f"{label} ({', '.join(details)})" if details else label


REFERENCE = re.compile(r"\[([A-Z0-9.]+)\]")
# Accept common model formatting only before resolving against the current facts.
CITATION = re.compile(
    r"\[([^\[\]\n]*)\]|(?<![\w.])"
    r"((?:C[0-9]+\.)?(?:LO|PO)[ \t]*[0-9]+|C[0-9]+\.A[0-9]+|[A-Z][A-Z0-9_-]*[0-9])"
    r"(?!\w|\.\w)", re.I
)
LIST_MARKER = re.compile(r"(?m)^[ \t]*([1-9][0-9]?)[.)][ \t]+(?=\S)")
PERCENT = r"([0-9]{1,3}(?:\.[0-9]{1,4})?)[ \t]*%"
SCORE_ECHO = re.compile(REFERENCE.pattern + rf"[ \t]*(?:\({PERCENT}\)|:[ \t]*{PERCENT})")
PRIVATE = re.compile(r"\S+@\S+|@\w+|\b\w*\d{5,}\w*\b|(?:\+?\d[ .()-]*){7,}")


def dialogue_filter(workspace, text):
    """Match typed identifiers locally within the authorized scope, never export a roster."""
    user = workspace.user
    identities = {user.get_username(), user.first_name, user.last_name, user.email}
    if workspace.student:
        identities.add(workspace.student.student_number)
        people = InstructorProfile.objects.filter(offerings__in=workspace.offerings)
        fields = ["user__username", "user__first_name", "user__last_name"]
    else:
        people = StudentProfile.objects.filter(enrollments__offering__in=workspace.offerings)
        fields = ["user__username", "user__first_name", "user__last_name", "student_number"]
    words = set(re.findall(r"[\w.+-]+", text.lower())) | set(re.findall(r"\w+", text.lower()))
    match = Q()
    for i, field in enumerate(fields):
        key = f"identifier_{i}"
        people = people.alias(**{key: Lower(field)})
        match |= Q(**{f"{key}__in": words})
    for row in people.filter(match).order_by().values_list(*fields).distinct():
        identities.update(row)
    names = {part for identity in identities if identity for part in identity.split()}
    names.update(x for x in identities if x)
    pattern = re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, sorted(names, key=len, reverse=True)))
                         + r")(?!\w)", flags=re.I)

    def redact(value):
        return pattern.sub("[private]", PRIVATE.sub("[private]", value))

    return redact


class Context:
    def __init__(self, workspace, offering_id, question, history=()):
        if not workspace.offerings:
            raise InsufficientData("No authorized courses are available.")
        self.facts = {}
        self.labels = {}
        self.aliases = {}
        self.redact = dialogue_filter(workspace, " ".join([question, *(m.body[:600] for m in history)]))
        self.question = self.redact(question)
        courses = ([workspace.offerings[offering_id]] if offering_id
                   else list(workspace.offerings.values()))
        if len(courses) > 12:
            raise InsufficientData("Too many courses for one reply. Select a single course.")
        self.keys = {course.pk: f"C{i}" for i, course in enumerate(courses, 1)}
        self.exams = {}
        for course in courses:
            self.add(self.keys[course.pk], str(course), {})
            self.aliases.setdefault(course.course.code, set()).add(self.keys[course.pk])
        if workspace.role == "student":
            self.personal(workspace.student, courses, offering_id is None)
        else:
            self.cohorts(courses)
        self.question = self.mask_labels(self.question)
        if len(self.question) > settings.AI_INPUT_CHARS:
            raise InsufficientData("Please shorten your question.")
        self.focus(question)
        if not self.facts.keys() - set(self.keys.values()):
            raise InsufficientData("No assessments or outcomes are available for this question.")
        if len(json.dumps(self.facts).encode()) > settings.AI_CONTEXT_BYTES:
            raise InsufficientData("Too many results. Choose a course or ask about a specific LO or PO.")

    def add(self, key, label, values):
        self.facts[key] = values
        if len(self.keys) > 1 and "." in key:
            label = f"{self.labels[key.split('.')[0]]} · {label}"
        self.labels[key] = label

    def mask_labels(self, text):
        # A shared title such as "Midterm" must not silently select the first course.
        for label, keys in self.aliases.items():
            if label and len(keys) == 1:
                text = re.sub(r"(?<!\w)" + re.escape(label) + r"(?!\w)",
                              f"[{next(iter(keys))}]", text, flags=re.I)
        return text

    def assessments(self, course, exams, summaries=None):
        for i, exam in enumerate(exams, 1):
            key = f"{self.keys[course.pk]}.A{i}"
            self.exams[exam.pk] = key
            values = {"weight": number(exam.weight), "links": {}}
            if summaries is None:
                values.update(score=number(exam.student_score),
                              status="not entered" if exam.student_score is None else "complete")
            else:
                values.update(aggregate(summaries[i - 1]))
            self.add(key, exam.title, values)
            self.aliases.setdefault(exam.title, set()).add(key)

    def personal(self, student, courses, all_terms):
        enrollments = student_enrollments(student).filter(offering__in=courses)
        for row in enrollments:
            self.assessments(row.offering, row.offering.assessments.all())
        learning, program = student_scores(student, include_breakdown=True)
        selected = {}
        for item in learning:
            lo = item.outcome
            if lo.offering_id not in self.keys:
                continue
            key = f"{self.keys[lo.offering_id]}.LO{lo.number}"
            selected[lo.pk] = key
            self.add(key, f"LO {lo.number}", result(item))
            for link in item.contributions:
                if link.source.pk in self.exams:
                    self.facts[self.exams[link.source.pk]]["links"][key] = number(link.weight)
        for item in program:
            links = {selected[c.source.pk]: c.weight for c in item.contributions if c.source.pk in selected}
            if links or all_terms:
                po = item.outcome.number
                self.add(f"PO{po}", f"PO {po} · all terms", {**result(item), "links": links})

    def cohorts(self, courses):
        # The report queries can load mixed departments in one batch by matching
        # each enrollment to its own offering's department.
        rosters = report_rosters(courses, F("offering__course__department_id"))
        outcomes = LearningOutcome.objects.prefetch_related(
            Prefetch("assessment_mappings", queryset=AssessmentLOMapping.objects.filter(
                assessment__offering_id=F("learning_outcome__offering_id"))),
            Prefetch("program_mappings", queryset=LOPOMapping.objects.select_related(
                "program_outcome").filter(
                program_outcome__department_id=F("learning_outcome__offering__course__department_id"))),
        )
        prefetch_related_objects(courses, "assessments", "course__department__program_outcomes",
                                 Prefetch("learning_outcomes", queryset=outcomes))
        for course in courses:
            prefix = self.keys[course.pk]
            exams = list(course.assessments.all())
            los = list(course.learning_outcomes.all())
            report = summarize_course(exams, los, rosters[course.pk])
            self.facts[prefix]["enrolled"] = report["student_count"]
            self.assessments(course, exams, report["assessments"])
            mapped = {}
            for lo, row in zip(los, report["learning_outcomes"]):
                key = f"{prefix}.LO{lo.number}"
                self.add(key, f"LO {lo.number}", dict(aggregate(row), mapped=bool(lo.assessment_mappings.all())))
                for link in lo.assessment_mappings.all():
                    self.facts[self.exams[link.assessment_id]]["links"][key] = number(link.weight)
                for link in lo.program_mappings.all():
                    mapped.setdefault(link.program_outcome_id, {})[key] = link.weight
            rows = iter(report["program_outcomes"])
            for po in course.course.department.program_outcomes.all():
                links = mapped.get(po.pk, {})
                values = aggregate(next(rows)) if links and report["student_count"] else {}
                self.add(f"{prefix}.PO{po.number}", f"PO {po.number}", dict(values, links=links, mapped=bool(links)))

    def focus(self, question):
        """For a named outcome send only that outcome and its immediate dependencies."""
        targets = {kind.upper() + n for kind, n in re.findall(r"\b(LO|PO)\s*(\d+)\b", question, re.I)}
        courses = set(REFERENCE.findall(self.question)).intersection(self.keys.values())
        if not targets and not courses:
            return
        keep = {
            k for k, values in self.facts.items()
            if (not targets or k.split(".")[-1] in targets)
            and (not courses or k.split(".")[0] in courses or
                 (k.startswith("PO") and any(link.split(".")[0] in courses for link in values["links"])))
        }
        if not keep:
            raise InsufficientData("That outcome is unavailable in the selected scope.")
        for key in list(keep):
            keep.update(k for k in self.facts[key].get("links", {})
                        if not courses or k.split(".")[0] in courses)
        dependencies = {k for k, v in self.facts.items() if keep.intersection(v.get("links", {}))}
        keep.update(dependencies)
        keep.update(k.split(".")[0] for k in list(keep))
        self.facts = {k: v for k, v in self.facts.items() if k in keep}
        for values in self.facts.values():
            if "links" in values:
                values["links"] = {k: v for k, v in values["links"].items() if k in keep}

    def validate_reply(self, answer):
        """Return a canonical template and its locally rendered, scoped references."""
        if not answer or not answer.strip() or len(answer) > 8000 or "\x00" in answer:
            raise UnverifiedReply("unusable_reply")

        aliases = defaultdict(set)
        for key in self.facts:
            aliases[key].add(key)
            aliases[key.split(".")[-1]].add(key)
        courses = set(self.keys.values()).intersection(self.facts)
        for label, keys in self.aliases.items():
            if keys & courses and re.fullmatch(r"[A-Z][A-Z0-9_-]*[0-9]", label, re.I):
                aliases[label.upper()].update(keys & courses)

        def citation(match):
            resolved = []
            for part in (match[1] or match[2] or "").split(","):
                name = re.sub(r"\b(LO|PO)[ \t]+(?=[0-9])", r"\1", part.strip().upper())
                if not aliases[name]:
                    raise UnverifiedReply("unknown_reference")
                if len(aliases[name]) != 1:
                    raise UnverifiedReply("ambiguous_reference")
                resolved.append(f"[{next(iter(aliases[name]))}]")
            return ", ".join(resolved)

        def score_echo(match):
            # Only a direct, exact echo of this citation's visible result can be
            # replaced. A matching weight, count or another outcome's score is irrelevant.
            fact = self.facts[match[1]]
            score = fact.get("score", fact.get("average"))
            if score is None or Decimal(match[2] or match[3]) != Decimal(str(score)):
                raise UnverifiedReply("score_mismatch")
            return f"[{match[1]}]"

        # Only sequential markers at the start of a line are list formatting.
        sequence = count(1)
        answer = LIST_MARKER.sub(lambda m: "- " if int(m[1]) == next(sequence) else m[0], answer)
        answer = CITATION.sub(citation, answer)
        answer = SCORE_ECHO.sub(score_echo, answer)
        matches = REFERENCE.findall(answer)
        keys = set(matches)
        if len(matches) > 32:
            raise UnverifiedReply("too_many_references")
        if not keys <= self.facts.keys():
            raise UnverifiedReply("unknown_reference")
        if re.search(r"\d", REFERENCE.sub("", answer)):
            raise UnverifiedReply("unverified_number")
        # A model may include both the human label and its citation, e.g. LO 1 [C1.LO1].
        answer = re.sub(r"(\[[A-Z0-9.]+\])(?:[ \t]+\1)+", r"\1", answer)
        return answer, {
            key: {"label": self.labels[key], "figure": display(self.labels[key], self.facts[key], keys)}
            for key in keys
        }
