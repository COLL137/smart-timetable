"""Add institution ownership and membership.

Revision ID: 6896aec017dd
revises: 0001_initial
Create Date: 2026-12-23
"""

from alembic import op
import sqlalchemy as sa


revision = "6896aec017dd"
down_revision = "0001_initial"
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

    if not inspector.has_table("institution_member"):
        op.create_table(
            "institution_member",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("institution_id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("role", sa.String(length=20), nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(),
                server_default=sa.text("CURRENT_TIMESTAMP"),
                nullable=False,
            ),
            sa.ForeignKeyConstraint(["institution_id"], ["institution.id"]),
            sa.ForeignKeyConstraint(["user_id"], ["app_user.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint(
                "institution_id",
                "user_id",
                name="uq_institution_member",
            ),
        )

    inspector = sa.inspect(bind)
    institution_columns = {
        column["name"] for column in inspector.get_columns("institution")
    }

    if "owner_id" not in institution_columns:
        if bind.dialect.name == "sqlite":
            op.execute(
                "ALTER TABLE institution "
                "ADD COLUMN owner_id INTEGER REFERENCES app_user(id)"
            )
        else:
            op.add_column(
                "institution",
                sa.Column("owner_id", sa.Integer(), nullable=True),
            )
            op.create_foreign_key(
                "fk_institution_owner_id_app_user",
                "institution",
                "app_user",
                ["owner_id"],
                ["id"],
            )


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    institution_columns = {
        column["name"] for column in inspector.get_columns("institution")
    }

    if "owner_id" in institution_columns:
        if bind.dialect.name == "sqlite":
            op.execute("ALTER TABLE institution DROP COLUMN owner_id")
        else:
            op.drop_constraint(
                "fk_institution_owner_id_app_user",
                "institution",
                type_="foreignkey",
            )
            op.drop_column("institution", "owner_id")

    if inspector.has_table("institution_member"):
        op.drop_table("institution_member")
