"""Vault keys, envelopes, questions, and the audit log."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0005"
down_revision = "0004"


def upgrade() -> None:
    """Apply the change."""
    op.create_table(
        "audit_entries",
        sa.Column("athlete_id", sa.Uuid(), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("entry", sa.Text(), nullable=False),
        sa.Column("hash", sa.Text(), nullable=False),
        sa.Column("signature", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["athlete_id"],
            ["users.id"],
            name=op.f("fk_audit_entries_athlete_id"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("athlete_id", "sequence", name=op.f("pk_audit_entries")),
    )
    op.create_table(
        "team_keys",
        sa.Column("team_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("public_key", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("retired_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["team_id"], ["teams.id"], name=op.f("fk_team_keys_team_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("team_id", "version", name=op.f("pk_team_keys")),
    )
    op.create_table(
        "user_vaults",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("public_key", sa.Text(), nullable=False),
        sa.Column("checksum", sa.Text(), nullable=False),
        sa.Column("filled_fields", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column("backup", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_user_vaults_user_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_user_vaults")),
    )
    op.create_table(
        "team_key_wraps",
        sa.Column("team_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("sealed", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["team_id", "version"],
            ["team_keys.team_id", "team_keys.version"],
            name=op.f("fk_team_key_wraps_team_id_version"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_team_key_wraps_user_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("team_id", "version", "user_id", name=op.f("pk_team_key_wraps")),
    )
    op.create_index(op.f("ix_team_key_wraps_user_id"), "team_key_wraps", ["user_id"], unique=False)
    op.create_table(
        "data_requests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("enrollment_id", sa.Uuid(), nullable=False),
        sa.Column("team_id", sa.Uuid(), nullable=False),
        sa.Column("fields", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["enrollment_id"],
            ["enrollments.id"],
            name=op.f("fk_data_requests_enrollment_id"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["team_id"], ["teams.id"], name=op.f("fk_data_requests_team_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_data_requests")),
        sa.UniqueConstraint("enrollment_id", name=op.f("uq_data_requests_enrollment_id")),
    )
    op.create_index(
        op.f("ix_data_requests_expires_at"), "data_requests", ["expires_at"], unique=False
    )
    op.create_index(op.f("ix_data_requests_team_id"), "data_requests", ["team_id"], unique=False)
    op.create_table(
        "envelopes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("enrollment_id", sa.Uuid(), nullable=False),
        sa.Column("team_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("race_id", sa.Uuid(), nullable=False),
        sa.Column("distance_id", sa.Uuid(), nullable=False),
        sa.Column("key_version", sa.Integer(), nullable=False),
        sa.Column("fields", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sealed", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("opened_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["enrollment_id"],
            ["enrollments.id"],
            name=op.f("fk_envelopes_enrollment_id"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["race_id"], ["races.id"], name=op.f("fk_envelopes_race_id"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["team_id"], ["teams.id"], name=op.f("fk_envelopes_team_id"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_envelopes_user_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_envelopes")),
        sa.UniqueConstraint("enrollment_id", name=op.f("uq_envelopes_enrollment_id")),
    )
    op.create_index(op.f("ix_envelopes_expires_at"), "envelopes", ["expires_at"], unique=False)
    op.create_index(op.f("ix_envelopes_race_id"), "envelopes", ["race_id"], unique=False)
    op.create_index(op.f("ix_envelopes_team_id"), "envelopes", ["team_id"], unique=False)
    op.create_index(op.f("ix_envelopes_user_id"), "envelopes", ["user_id"], unique=False)


def downgrade() -> None:
    """Undo the change."""
    op.drop_index(op.f("ix_envelopes_user_id"), table_name="envelopes")
    op.drop_index(op.f("ix_envelopes_team_id"), table_name="envelopes")
    op.drop_index(op.f("ix_envelopes_race_id"), table_name="envelopes")
    op.drop_index(op.f("ix_envelopes_expires_at"), table_name="envelopes")
    op.drop_table("envelopes")
    op.drop_index(op.f("ix_data_requests_team_id"), table_name="data_requests")
    op.drop_index(op.f("ix_data_requests_expires_at"), table_name="data_requests")
    op.drop_table("data_requests")
    op.drop_index(op.f("ix_team_key_wraps_user_id"), table_name="team_key_wraps")
    op.drop_table("team_key_wraps")
    op.drop_table("user_vaults")
    op.drop_table("team_keys")
    op.drop_table("audit_entries")
