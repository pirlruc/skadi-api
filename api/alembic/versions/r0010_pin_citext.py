"""Pin the version of the citext extension that the database image provides (SQL-EXT-001)."""

from alembic import op

revision = "0010"
down_revision = "0009"

# The version of citext in postgres:18.6-alpine. A new image that ships another one needs a new
# revision that moves the extension on purpose.
CITEXT_VERSION = "1.8"


def upgrade() -> None:
    """Bring the extension to the pinned version, which is a no-op where it already is."""
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.execute(f"ALTER EXTENSION citext UPDATE TO '{CITEXT_VERSION}'")


def downgrade() -> None:
    """Keep the extension. It has no script back to an older version, and no table needs one."""
    op.execute("SET LOCAL lock_timeout = '5s'")
