"""Results and the names in result lists."""

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"


def upgrade() -> None:
    """Apply the change."""
    op.create_table(
        "result_names",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_result_names_user_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", "name", name=op.f("pk_result_names")),
    )
    op.create_table(
        "results",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("team_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("race_id", sa.Uuid(), nullable=False),
        sa.Column("distance_name", sa.Text(), nullable=False),
        sa.Column("distance_km", sa.Double(), nullable=False),
        sa.Column("elevation_gain_m", sa.Integer(), nullable=True),
        sa.Column("outcome", sa.Text(), nullable=False),
        sa.Column("seconds", sa.Integer(), nullable=True),
        sa.Column("overall_rank", sa.Integer(), nullable=True),
        sa.Column("gender_rank", sa.Integer(), nullable=True),
        sa.Column("category_rank", sa.Integer(), nullable=True),
        sa.Column("category", sa.Text(), nullable=False),
        sa.Column("finishers", sa.Integer(), nullable=True),
        sa.Column("confirmed", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "(outcome = 'finished') = (seconds is not null)", name=op.f("ck_results_seconds")
        ),
        sa.CheckConstraint(
            "outcome in ('finished', 'dnf', 'dns')", name=op.f("ck_results_outcome")
        ),
        sa.ForeignKeyConstraint(["race_id"], ["races.id"], name=op.f("fk_results_race_id")),
        sa.ForeignKeyConstraint(
            ["team_id"], ["teams.id"], name=op.f("fk_results_team_id"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_results_user_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_results")),
        sa.UniqueConstraint(
            "team_id", "race_id", "user_id", name=op.f("uq_results_team_id_race_id_user_id")
        ),
    )
    op.create_index(op.f("ix_results_race_id"), "results", ["race_id"], unique=False)
    op.create_index(op.f("ix_results_team_id"), "results", ["team_id"], unique=False)
    op.create_index(op.f("ix_results_user_id"), "results", ["user_id"], unique=False)


def downgrade() -> None:
    """Undo the change."""
    op.drop_index(op.f("ix_results_user_id"), table_name="results")
    op.drop_index(op.f("ix_results_team_id"), table_name="results")
    op.drop_index(op.f("ix_results_race_id"), table_name="results")
    op.drop_table("results")
    op.drop_table("result_names")
