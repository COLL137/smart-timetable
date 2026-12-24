"""Create the initial SmartTime schema.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-23
"""

from alembic import op
import sqlalchemy as sa


revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not inspector.has_table("app_user"):
        op.create_table(
            "app_user",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("name", sa.String(length=120), nullable=False),
            sa.Column("email", sa.String(length=120), nullable=False),
            sa.Column("password_hash", sa.String(length=255), nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(),
                server_default=sa.text("CURRENT_TIMESTAMP"),
                nullable=False,
            ),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("email"),
        )

    if not inspector.has_table("institution"):
        op.create_table(
            "institution",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("name", sa.String(length=150), nullable=False),
            sa.Column("institution_type", sa.String(length=20), nullable=False),
            sa.Column("location", sa.String(length=150), nullable=True),
            sa.Column("email", sa.String(length=120), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(),
                server_default=sa.text("CURRENT_TIMESTAMP"),
                nullable=False,
            ),
            sa.Column(
                "is_active",
                sa.Boolean(),
                server_default=sa.text("1"),
                nullable=False,
            ),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("email"),
        )

    if not inspector.has_table("lecturer"):
        op.create_table(
            "lecturer",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("institution_id", sa.Integer(), nullable=True),
            sa.Column("name", sa.String(length=120), nullable=False),
            sa.Column("department", sa.String(length=100), nullable=False),
            sa.ForeignKeyConstraint(["institution_id"], ["institution.id"]),
            sa.PrimaryKeyConstraint("id"),
        )

    if not inspector.has_table("course"):
        op.create_table(
            "course",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("institution_id", sa.Integer(), nullable=True),
            sa.Column("code", sa.String(length=20), nullable=False),
            sa.Column("title", sa.String(length=120), nullable=False),
            sa.Column("department", sa.String(length=100), nullable=False),
            sa.Column("level", sa.String(length=20), nullable=False),
            sa.Column("duration", sa.Integer(), server_default=sa.text("1"), nullable=False),
            sa.Column("lecturer_id", sa.Integer(), nullable=True),
            sa.ForeignKeyConstraint(["institution_id"], ["institution.id"]),
            sa.ForeignKeyConstraint(["lecturer_id"], ["lecturer.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint(
                "institution_id",
                "code",
                name="uq_course_institution_code",
            ),
        )

    if not inspector.has_table("classroom"):
        op.create_table(
            "classroom",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("institution_id", sa.Integer(), nullable=True),
            sa.Column("name", sa.String(length=60), nullable=False),
            sa.Column("capacity", sa.Integer(), server_default=sa.text("50"), nullable=False),
            sa.ForeignKeyConstraint(["institution_id"], ["institution.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint(
                "institution_id",
                "name",
                name="uq_venue_institution_name",
            ),
        )

    if not inspector.has_table("student_group"):
        op.create_table(
            "student_group",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("institution_id", sa.Integer(), nullable=True),
            sa.Column("institution_type", sa.String(length=20), nullable=False),
            sa.Column("name", sa.String(length=100), nullable=False),
            sa.Column("department", sa.String(length=100), nullable=True),
            sa.Column("level", sa.String(length=30), nullable=False),
            sa.Column("student_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
            sa.ForeignKeyConstraint(["institution_id"], ["institution.id"]),
            sa.PrimaryKeyConstraint("id"),
        )

    if not inspector.has_table("timetable_entry"):
        op.create_table(
            "timetable_entry",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("institution_id", sa.Integer(), nullable=False),
            sa.Column("course_id", sa.Integer(), nullable=False),
            sa.Column("group_id", sa.Integer(), nullable=False),
            sa.Column("lecturer_id", sa.Integer(), nullable=True),
            sa.Column("venue_id", sa.Integer(), nullable=False),
            sa.Column("day", sa.String(length=15), nullable=False),
            sa.Column("start_time", sa.String(length=5), nullable=False),
            sa.Column("end_time", sa.String(length=5), nullable=False),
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

    for table_name in (
        "timetable_entry",
        "student_group",
        "classroom",
        "course",
        "lecturer",
        "institution",
        "app_user",
    ):
        if inspector.has_table(table_name):
            op.drop_table(table_name)
