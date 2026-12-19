"""Votes, ratings, trips, and past races."""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"


def upgrade() -> None:
    """Apply the change."""
    op.create_table(
        "past_races",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("team_id", sa.Uuid(), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("athletes", sa.Integer(), nullable=False),
        sa.Column("distances", sa.Text(), nullable=False),
        sa.Column("rating", sa.Double(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("series_key", sa.Text(), nullable=True),
        sa.Column("settled", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("athletes >= 0", name=op.f("ck_past_races_athletes")),
        sa.CheckConstraint("rating between 1 and 5", name=op.f("ck_past_races_rating")),
        sa.ForeignKeyConstraint(
            ["team_id"], ["teams.id"], name=op.f("fk_past_races_team_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_past_races")),
        sa.UniqueConstraint(
            "team_id", "year", "name", name=op.f("uq_past_races_team_id_year_name")
        ),
    )
    op.create_index(op.f("ix_past_races_team_id"), "past_races", ["team_id"], unique=False)
    op.create_table(
        "ratings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("team_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("series_key", sa.Text(), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("organizer", sa.Text(), nullable=True),
        sa.Column("overall", sa.Integer(), nullable=False),
        sa.Column("course", sa.Integer(), nullable=True),
        sa.Column("aid_stations", sa.Integer(), nullable=True),
        sa.Column("organization", sa.Integer(), nullable=True),
        sa.Column("value_for_money", sa.Integer(), nullable=True),
        sa.Column("tips", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("overall between 1 and 5", name=op.f("ck_ratings_overall")),
        sa.ForeignKeyConstraint(
            ["team_id"], ["teams.id"], name=op.f("fk_ratings_team_id"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_ratings_user_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ratings")),
        sa.UniqueConstraint(
            "team_id",
            "user_id",
            "series_key",
            "year",
            name=op.f("uq_ratings_team_id_user_id_series_key_year"),
        ),
    )
    op.create_index(op.f("ix_ratings_team_id"), "ratings", ["team_id"], unique=False)
    op.create_index(op.f("ix_ratings_user_id"), "ratings", ["user_id"], unique=False)
    op.create_table(
        "votes",
        sa.Column("team_id", sa.Uuid(), nullable=False),
        sa.Column("race_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("value", sa.Integer(), nullable=False),
        sa.CheckConstraint("value between 0 and 2", name=op.f("ck_votes_value")),
        sa.ForeignKeyConstraint(
            ["race_id"], ["races.id"], name=op.f("fk_votes_race_id"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["team_id"], ["teams.id"], name=op.f("fk_votes_team_id"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_votes_user_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("team_id", "race_id", "user_id", name=op.f("pk_votes")),
    )
    op.create_index(op.f("ix_votes_race_id"), "votes", ["race_id"], unique=False)
    op.create_index(op.f("ix_votes_user_id"), "votes", ["user_id"], unique=False)
    op.create_table(
        "trips",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("team_race_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("place", sa.Text(), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("places", sa.Integer(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.CheckConstraint("kind in ('car', 'lodging')", name=op.f("ck_trips_kind")),
        sa.CheckConstraint("places between 1 and 50", name=op.f("ck_trips_places")),
        sa.ForeignKeyConstraint(
            ["team_race_id"],
            ["team_races.id"],
            name=op.f("fk_trips_team_race_id"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_trips_user_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_trips")),
    )
    op.create_index(op.f("ix_trips_team_race_id"), "trips", ["team_race_id"], unique=False)
    op.create_index(op.f("ix_trips_user_id"), "trips", ["user_id"], unique=False)
    op.create_table(
        "trip_places",
        sa.Column("trip_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["trip_id"], ["trips.id"], name=op.f("fk_trip_places_trip_id"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_trip_places_user_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("trip_id", "user_id", name=op.f("pk_trip_places")),
    )
    op.create_index(op.f("ix_trip_places_user_id"), "trip_places", ["user_id"], unique=False)


def downgrade() -> None:
    """Undo the change."""
    op.drop_index(op.f("ix_trip_places_user_id"), table_name="trip_places")
    op.drop_table("trip_places")
    op.drop_index(op.f("ix_trips_user_id"), table_name="trips")
    op.drop_index(op.f("ix_trips_team_race_id"), table_name="trips")
    op.drop_table("trips")
    op.drop_index(op.f("ix_votes_user_id"), table_name="votes")
    op.drop_index(op.f("ix_votes_race_id"), table_name="votes")
    op.drop_table("votes")
    op.drop_index(op.f("ix_ratings_user_id"), table_name="ratings")
    op.drop_index(op.f("ix_ratings_team_id"), table_name="ratings")
    op.drop_table("ratings")
    op.drop_index(op.f("ix_past_races_team_id"), table_name="past_races")
    op.drop_table("past_races")
