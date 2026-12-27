from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("academics", "0009_history_lookup")]
    operations = [
        migrations.RunSQL(
            """
            CREATE VIEW straitai_assessment_live AS
            SELECT a.offering_id, a.id AS assessment_id, a.title,
                   SUM(g.score) AS score_sum,
                   COUNT(g.score) AS scored,
                   COUNT(roster.id) - COUNT(g.score) AS missing
              FROM academics_assessment a
              LEFT JOIN (
                  SELECT e.id, e.offering_id
                    FROM academics_enrollment e
                    JOIN academics_studentprofile s ON s.id = e.student_id
                    JOIN academics_courseoffering o ON o.id = e.offering_id
                    JOIN academics_course c ON c.id = o.course_id
                   WHERE s.department_id = c.department_id
              ) roster ON roster.offering_id = a.offering_id
              LEFT JOIN academics_grade g
                ON g.assessment_id = a.id AND g.enrollment_id = roster.id
             GROUP BY a.id;

            CREATE MATERIALIZED VIEW straitai_assessment_snapshot AS
            SELECT summary.*, statement_timestamp() AS refreshed_at
              FROM straitai_assessment_live summary
              WITH NO DATA;
            """,
            """
            DROP MATERIALIZED VIEW straitai_assessment_snapshot;
            DROP VIEW straitai_assessment_live;
            """,
        )
    ]
