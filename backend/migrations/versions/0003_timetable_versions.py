"""Add timetable version snapshots.

Revision ID: 0003_versions
Revises: 0002_settings
Create Date: 2026-12-23
"""

from alembic import op
import sqlalchemy as sa


revision = "0003_versions"
down_revision = "0002_settings"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not inspector.has_table("timetable_version"):
        op.create_table(
            "timetable_version",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("institution_id", sa.Integer(), nullable=False),
            sa.Column("name", sa.String(length=120), nullable=False),
            sa.Column(
                "status",
                sa.String(length=20),
                server_default="draft",
                nullable=False,
            ),
            sa.Column(
                "source",
                sa.String(length=20),
                server_default="manual",
                nullable=False,
            ),
            sa.Column("created_by", sa.Integer(), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(),
                server_default=sa.text("CURRENT_TIMESTAMP"),
                nullable=False,
            ),
            sa.Column("published_at", sa.DateTime(), nullable=True),
            sa.Column("notes", sa.String(length=500), nullable=True),
            sa.ForeignKeyConstraint(["institution_id"], ["institution.id"]),
            sa.ForeignKeyConstraint(["created_by"], ["app_user.id"]),
            sa.PrimaryKeyConstraint("id"),
        )

    expected_entry_columns = {
        "id",
        "version_id",
        "institution_id",
        "course_id",
        "group_id",
        "lecturer_id",
        "venue_id",
        "day",
        "start_time",
        "end_time",
    }
    entry_columns = (
        {
            column["name"]
            for column in inspector.get_columns("timetable_version_entry")
        }
        if inspector.has_table("timetable_version_entry")
        else set()
    )

    if entry_columns and not expected_entry_columns.issubset(entry_columns):
        op.drop_table("timetable_version_entry")
        entry_columns = set()

    if not entry_columns:
        op.create_table(
            "timetable_version_entry",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("version_id", sa.Integer(), nullable=False),
            sa.Column("institution_id", sa.Integer(), nullable=False),
            sa.Column("course_id", sa.Integer(), nullable=False),
            sa.Column("group_id", sa.Integer(), nullable=False),
            sa.Column("lecturer_id", sa.Integer(), nullable=True),
            sa.Column("venue_id", sa.Integer(), nullable=True),
            sa.Column("day", sa.String(length=15), nullable=False),
            sa.Column("start_time", sa.String(length=5), nullable=False),
            sa.Column("end_time", sa.String(length=5), nullable=False),
            sa.ForeignKeyConstraint(["version_id"], ["timetable_version.id"]),
            sa.ForeignKeyConstraint(["institution_id"], ["institution.id"]),
            sa.ForeignKeyConstraint(["course_id"], ["course.id"]),
            sa.ForeignKeyConstraint(["group_id"], ["student_group.id"]),
            sa.ForeignKeyConstraint(["lecturer_id"], ["lecturer.id"]),
            sa.ForeignKeyConstraint(["venue_id"], ["classroom.id"]),
            sa.PrimaryKeyConstraint("id"),
        )


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if inspector.has_table("timetable_version_entry"):
        op.drop_table("timetable_version_entry")

    if inspector.has_table("timetable_version"):
        op.drop_table("timetable_version")
