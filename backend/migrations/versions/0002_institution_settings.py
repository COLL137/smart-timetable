"""Add institution scheduling settings.

Revision ID: 0002_settings
Revises: 6896aec017dd
Create Date: 2026-12-23
"""

from alembic import op
import sqlalchemy as sa


revision = "0002_settings"
down_revision = "6896aec017dd"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if inspector.has_table("institution_setting"):
        return

    op.create_table(
        "institution_setting",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("institution_id", sa.Integer(), nullable=False),
        sa.Column(
            "timezone",
            sa.String(length=60),
            server_default="Africa/Lagos",
            nullable=False,
        ),
        sa.Column(
            "school_days",
            sa.JSON(),
            server_default=sa.text("'[\"Monday\",\"Tuesday\",\"Wednesday\",\"Thursday\",\"Friday\"]'"),
            nullable=False,
        ),
        sa.Column(
            "day_start",
            sa.String(length=5),
            server_default="08:00",
            nullable=False,
        ),
        sa.Column(
            "day_end",
            sa.String(length=5),
            server_default="18:00",
            nullable=False,
        ),
        sa.Column(
            "period_minutes",
            sa.Integer(),
            server_default=sa.text("60"),
            nullable=False,
        ),
        sa.Column(
            "break_rules",
            sa.JSON(),
            server_default=sa.text("'[]'"),
            nullable=False,
        ),
        sa.Column(
            "scheduling_rules",
            sa.JSON(),
            server_default=sa.text("'{}'"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("CURRENT_TIMESTAMP"),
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

    if inspector.has_table("institution_setting"):
        op.drop_table("institution_setting")
