"""Verify a synthetic local PostgreSQL backup by restoring to a new random DB."""
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]


def fingerprint():
    sys.path.insert(0, str(ROOT))
    os.environ["DJANGO_SETTINGS_MODULE"] = "straitai.settings"
    import django
    django.setup()
    from django.apps import apps
    from django.db import connection
    from academics.models import StudentProfile, CourseOffering, GradeChange
    from outcomes.services import student_scores
    from reports.course import course_scores
    from reports.department import department_scores
    from psycopg import sql

    counts = {m._meta.db_table: m.objects.count() for m in apps.get_app_config("academics").get_models()}
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT child.relname, col.attname, parent.relname, ref.attname, c.convalidated
            FROM pg_constraint c
            JOIN pg_class child ON c.conrelid=child.oid
            JOIN pg_class parent ON c.confrelid=parent.oid
            JOIN pg_attribute col ON col.attrelid=c.conrelid AND col.attnum=c.conkey[1]
            JOIN pg_attribute ref ON ref.attrelid=c.confrelid AND ref.attnum=c.confkey[1]
            WHERE c.contype='f' AND child.relname LIKE 'academics_%' AND pg_table_is_visible(child.oid)
        """)
        keys = cursor.fetchall()
        if not keys:
            raise RuntimeError("No academic foreign keys")
        for table, column, parent, target, valid in keys:
            cursor.execute(sql.SQL("""
                SELECT 1 FROM {} t LEFT JOIN {} p ON t.{} = p.{}
                WHERE t.{} IS NOT NULL AND p.{} IS NULL LIMIT 1
            """).format(*(sql.Identifier(x) for x in (table, parent, column, target, column, target))))
            if not valid or cursor.fetchone():
                raise RuntimeError("Invalid academic foreign key")

    student = StudentProfile.objects.order_by("pk").first()
    course = CourseOffering.objects.order_by("pk").first()
    if not student or not course or not GradeChange.objects.exists():
        raise RuntimeError("Use a populated synthetic cohort including history")
    lo, po = student_scores(student, include_breakdown=True)
    values = [
        [(r.score, r.numerator, r.denominator, r.partial) for r in lo+po],
        course_scores(course),
        department_scores(course.course.department, course.term),
        list(GradeChange.objects.order_by("pk").values_list()),
    ]
    digest = hashlib.sha256(repr(values).encode()).hexdigest()
    print(json.dumps(dict(tables=counts, foreign_keys=len(keys), digest=digest)))


def verify():
    env = os.environ.copy()
    name = env.get("DB_NAME", "")
    host = env.get("DB_HOST", "")
    if (not re.fullmatch(r"p0_verify_[a-z0-9_]+", name) or not host.startswith("/")
            or "," in host or not Path(host).is_dir() or env.get("STRAITAI_SYNTHETIC") != "yes"):
        raise SystemExit("Requires STRAITAI_SYNTHETIC=yes, a p0_verify_ database and a local Unix socket.")
    for key in list(env):
        if key.startswith("PG"):
            del env[key]
    env.update(PGHOST=host, PGPORT=env["DB_PORT"], PGUSER=env["DB_USER"],
               PGPASSWORD=env.get("DB_PASSWORD", ""), PGDATABASE="postgres")
    target = "p0_restore_" + secrets.token_hex(10)

    def inspect(database):
        return json.loads(subprocess.check_output(
            [sys.executable, str(Path(__file__).resolve()), "--fingerprint"],
            env={**env, "DB_NAME": database}, cwd=ROOT,
        ))

    def run(*args):
        subprocess.run(args, env=env, cwd=ROOT, check=True)

    before = inspect(name)
    with tempfile.TemporaryDirectory(prefix="straitai-verify-") as directory:
        archive = Path(directory) / "synthetic.dump"
        run("pg_dump", "-Fc", "-Z0", "--file", archive, "--dbname", name)
        run("createdb", "--template=template0", target)
        try:
            run("pg_restore", "--exit-on-error", "--single-transaction", "--no-owner",
                "--no-privileges", "--dbname", target, archive)
            if inspect(target) != before:
                raise RuntimeError("Restored data differs")
            print(json.dumps({**before, "archive_bytes": archive.stat().st_size,
                              "verified": True}, indent=2))
        finally:
            run("dropdb", target)


if __name__ == "__main__":
    if sys.argv[1:] == ["--fingerprint"]:
        fingerprint()
    elif len(sys.argv) == 1:
        verify()
    else:
        raise SystemExit("No destination arguments permitted.")
