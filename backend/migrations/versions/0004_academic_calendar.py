"""Add institution academic calendar.

Revision ID: 0004_calendar
Revises: 0003_versions
Create Date: 2026-12-23
"""

from alembic import op
import sqlalchemy as sa


revision = "0004_calendar"
down_revision = "0003_versions"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if inspector.has_table("academic_calendar"):
        return

    op.create_table(
        "academic_calendar",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("institution_id", sa.Integer(), nullable=False),
        sa.Column(
            "semester_name",
            sa.String(length=120),
            server_default="Semester",
            nullable=False,
        ),
        sa.Column("semester_start", sa.Date(), nullable=True),
        sa.Column("semester_end", sa.Date(), nullable=True),
        sa.Column(
            "working_days",
            sa.JSON(),
            server_default=sa.text("'[]'"),
            nullable=False,
        ),
        sa.Column(
            "holidays",
            sa.JSON(),
            server_default=sa.text("'[]'"),
            nullable=False,
        ),
        sa.Column(
            "exam_periods",
            sa.JSON(),
            server_default=sa.text("'[]'"),
            nullable=False,
        ),
        sa.Column(
            "restrictions",
            sa.JSON(),
            server_default=sa.text("'{}'"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["institution_id"], ["institution.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("institution_id"),
    )


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if inspector.has_table("academic_calendar"):
        op.drop_table("academic_calendar")
