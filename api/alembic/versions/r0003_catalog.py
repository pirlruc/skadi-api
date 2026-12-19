"""The race catalog and its change feed."""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade() -> None:
    """Apply the change."""
    op.create_table(
        "watermarks",
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("read_until", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("name", name=op.f("pk_watermarks")),
    )
    op.create_table(
        "races",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=True),
        sa.Column("team_id", sa.Uuid(), nullable=True),
        sa.Column("series_key", sa.Text(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("document", sa.Text(), nullable=False),
        sa.Column("withdrawn", sa.Boolean(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "(source_id is null) <> (team_id is null)", name=op.f("ck_races_origin")
        ),
        sa.ForeignKeyConstraint(
            ["team_id"], ["teams.id"], name=op.f("fk_races_team_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_races")),
        sa.UniqueConstraint("source_id", name=op.f("uq_races_source_id")),
    )
    op.create_index("ix_races_series_key", "races", ["series_key"], unique=False)
    op.create_index("ix_races_start_date", "races", ["start_date"], unique=False)
    op.create_index(op.f("ix_races_team_id"), "races", ["team_id"], unique=False)
    op.create_table(
        "race_changes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("race_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("old_value", sa.Text(), nullable=False),
        sa.Column("new_value", sa.Text(), nullable=False),
        sa.Column("detected_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["race_id"], ["races.id"], name=op.f("fk_race_changes_race_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_race_changes")),
    )
    op.create_index(op.f("ix_race_changes_race_id"), "race_changes", ["race_id"], unique=False)


def downgrade() -> None:
    """Undo the change."""
    op.drop_index(op.f("ix_race_changes_race_id"), table_name="race_changes")
    op.drop_table("race_changes")
    op.drop_index(op.f("ix_races_team_id"), table_name="races")
    op.drop_index("ix_races_start_date", table_name="races")
    op.drop_index("ix_races_series_key", table_name="races")
    op.drop_table("races")
    op.drop_table("watermarks")
