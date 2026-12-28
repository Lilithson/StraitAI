"""One source of truth for the template, parser, preview and business keys."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Format:
    label: str
    columns: str
    identities: tuple
    example: str
    guidance: str

    @property
    def header(self):
        return self.columns.split()


FORMATS = {
    "departments": Format("Departments", "code name", ("code",),
                          "CSE,Computer Engineering", "Start here. Department codes must be unique."),
    "terms": Format("Academic terms", "code name start_date end_date", ("code",),
                    "2025F,Fall 2025,2025-09-15,2026-01-16", "Use YYYY-MM-DD dates. End must follow start."),
    "students": Format("Students", "department student_number username first_name last_name",
                       ("student_number", "username"), "CSE,S001,student01,Ada,Deniz",
                       "Create the department first. Both student number and username must be new."),
    "instructors": Format("Instructors", "username first_name last_name", ("username",),
                          "teacher01,Ece,Akay", "Creates an Instructor account and profile. No department field exists."),
    "heads": Format("Department heads", "department username first_name last_name", ("department", "username"),
                    "CSE,head01,Ali,Deniz", "Creates a new head for a department with no head. Staff access requires separate review."),
    "courses": Format("Courses", "department course title", ("department course",),
                      "CSE,CSE311,Software Engineering", "Course codes must be unique within the department."),
    "offerings": Format("Offerings and instructor assignments", "department course term instructor",
                        ("department course term",), "CSE,CSE311,2025F,teacher01",
                        "Use an existing course, term and active instructor username. One offering per course and term."),
    "enrollments": Format("Enrollments", "department course term student_number",
                          ("department course term student_number",), "CSE,CSE311,2025F,S001",
                          "The student must be active and belong to the offering’s department."),
    "program": Format("Program outcomes", "department po wording", ("department po",),
                      "CSE,1,Model a technical problem", "Use an existing department and a PO number from 1 to 11."),
    "learning": Format("Learning outcomes", "department course term lo description",
                       ("department course term lo",), "CSE,CSE311,2025F,1,Translate requirements into acceptance tests",
                       "Use a positive LO number unique to this offering."),
    "assessments": Format("Assessments", "department course term assessment weight",
                          ("department course term assessment",), "CSE,CSE311,2025F,Midterm,25",
                          "Titles must be unique per offering. Use positive weights up to 100 with up to four decimals."),
    "assessment_lo": Format("Assessment → LO mappings", "department course term assessment lo weight",
                            ("department course term assessment lo",), "CSE,CSE311,2025F,Midterm,1,0.6",
                            "Use the exact assessment title and LO number in the same offering. Weight must be positive, at most 100, with up to four decimals."),
    "lo_po": Format("LO → PO mappings", "department course term lo po weight",
                    ("department course term lo po",), "CSE,CSE311,2025F,1,1,3",
                    "Link an offering LO to a PO in its department. Use a whole weight from 1 to 5."),
}

ACCOUNTS = {"students", "instructors", "heads"}
OPTIONAL = {"first_name", "last_name"}
HELP = {
    "department": "Existing department code",
    "term": "Existing term code",
    "course": "Course code in this department",
    "instructor": "Active instructor username",
    "username": "New, unique account name",
    "student_number": "Unique student identifier",
    "assessment": "Assessment title in this offering",
    "lo": "Learning outcome number",
    "po": "Program outcome number",
}
