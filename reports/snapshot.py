"""Experimental assessment aggregates. Never used to serve a live report."""
from django.db import connection


LIVE = """
SELECT title, score_sum, scored, missing FROM straitai_assessment_live
WHERE offering_id = %s ORDER BY title
"""
SNAPSHOT = LIVE.replace("straitai_assessment_live", "straitai_assessment_snapshot")


def refresh():
    with connection.cursor() as cursor:
        cursor.execute("REFRESH MATERIALIZED VIEW straitai_assessment_snapshot")


def read(offering_id, *, materialized):
    with connection.cursor() as cursor:
        cursor.execute(SNAPSHOT if materialized else LIVE, [offering_id])
        return cursor.fetchall()


def verify(rows, authoritative):
    if len(rows) != len(authoritative):
        raise ValueError("Assessment count differs")
    for (label, total, count, missing), row in zip(rows, authoritative):
        # Compare exact numeric sums before any display rounding.
        average = total / count if count else None
        if (label, average, count, missing) != (row.label, row.average, row.scored, row.missing):
            raise ValueError("Assessment summary differs from the course report")
