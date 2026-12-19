"""Enable case-insensitive text for e-mail addresses."""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create the extension."""
    op.execute("CREATE EXTENSION IF NOT EXISTS citext")


def downgrade() -> None:
    """Drop the extension."""
    op.execute("DROP EXTENSION IF EXISTS citext")
