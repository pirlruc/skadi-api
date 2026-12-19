"""Notices, the season of a team, and enrollments."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    """Apply the change."""
    op.create_table(
        "notices",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("team_id", sa.Uuid(), nullable=False),
        sa.Column("race_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("dedupe_key", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["race_id"], ["races.id"], name=op.f("fk_notices_race_id"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["team_id"], ["teams.id"], name=op.f("fk_notices_team_id"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_notices_user_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notices")),
        sa.UniqueConstraint("dedupe_key", name=op.f("uq_notices_dedupe_key")),
    )
    op.create_index(op.f("ix_notices_race_id"), "notices", ["race_id"], unique=False)
    op.create_index(op.f("ix_notices_team_id"), "notices", ["team_id"], unique=False)
    op.create_index(op.f("ix_notices_user_id"), "notices", ["user_id"], unique=False)
    op.create_table(
        "team_races",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("team_id", sa.Uuid(), nullable=False),
        sa.Column("race_id", sa.Uuid(), nullable=False),
        sa.Column("stage", sa.Text(), nullable=False),
        sa.Column("deadline", sa.DateTime(timezone=True), nullable=True),
        sa.Column("distance_ids", postgresql.ARRAY(sa.Uuid()), nullable=False),
        sa.Column("subsidy_kind", sa.Text(), nullable=False),
        sa.Column("subsidy_value", sa.Integer(), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("quality", sa.Integer(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "stage in ('candidate', 'selected', 'dropped')", name=op.f("ck_team_races_stage")
        ),
        sa.CheckConstraint(
            "subsidy_kind in ('none', 'percent', 'cap')", name=op.f("ck_team_races_subsidy_kind")
        ),
        sa.CheckConstraint("priority between -2 and 2", name=op.f("ck_team_races_priority")),
        sa.CheckConstraint("quality between -2 and 2", name=op.f("ck_team_races_quality")),
        sa.ForeignKeyConstraint(["race_id"], ["races.id"], name=op.f("fk_team_races_race_id")),
        sa.ForeignKeyConstraint(
            ["team_id"], ["teams.id"], name=op.f("fk_team_races_team_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_team_races")),
        sa.UniqueConstraint("team_id", "race_id", name=op.f("uq_team_races_team_id_race_id")),
    )
    op.create_index(op.f("ix_team_races_race_id"), "team_races", ["race_id"], unique=False)
    op.create_index(op.f("ix_team_races_team_id"), "team_races", ["team_id"], unique=False)
    op.create_table(
        "enrollments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("team_race_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("distance_id", sa.Uuid(), nullable=True),
        sa.Column("distance_name", sa.Text(), nullable=False),
        sa.Column("federated", sa.Boolean(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("bib", sa.Text(), nullable=True),
        sa.Column("tier_name", sa.Text(), nullable=False),
        sa.Column("quoted_price_cents", sa.Integer(), nullable=True),
        sa.Column("actual_price_cents", sa.Integer(), nullable=True),
        sa.Column("team_share_cents", sa.Integer(), nullable=False),
        sa.Column("team_share_fixed", sa.Boolean(), nullable=False),
        sa.Column("payment", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "payment in ('pending', 'paid_by_team', 'reimbursed', 'paid_by_athlete')",
            name=op.f("ck_enrollments_payment"),
        ),
        sa.CheckConstraint(
            "status in ('interested', 'approved', 'enrolled', 'confirmed', 'cancelled')",
            name=op.f("ck_enrollments_status"),
        ),
        sa.ForeignKeyConstraint(
            ["team_race_id"],
            ["team_races.id"],
            name=op.f("fk_enrollments_team_race_id"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_enrollments_user_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_enrollments")),
        sa.UniqueConstraint(
            "team_race_id", "user_id", name=op.f("uq_enrollments_team_race_id_user_id")
        ),
    )
    op.create_index(
        op.f("ix_enrollments_team_race_id"), "enrollments", ["team_race_id"], unique=False
    )
    op.create_index(op.f("ix_enrollments_user_id"), "enrollments", ["user_id"], unique=False)


def downgrade() -> None:
    """Undo the change."""
    op.drop_index(op.f("ix_enrollments_user_id"), table_name="enrollments")
    op.drop_index(op.f("ix_enrollments_team_race_id"), table_name="enrollments")
    op.drop_table("enrollments")
    op.drop_index(op.f("ix_team_races_team_id"), table_name="team_races")
    op.drop_index(op.f("ix_team_races_race_id"), table_name="team_races")
    op.drop_table("team_races")
    op.drop_index(op.f("ix_notices_user_id"), table_name="notices")
    op.drop_index(op.f("ix_notices_team_id"), table_name="notices")
    op.drop_index(op.f("ix_notices_race_id"), table_name="notices")
    op.drop_table("notices")
