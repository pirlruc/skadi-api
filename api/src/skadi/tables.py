"""Every table. Importing this module fills the metadata that Alembic compares."""

from skadi.auth import models as auth
from skadi.jobs import models as jobs
from skadi.models import Base
from skadi.teams import models as teams

TABLE_MODULES = (auth, jobs, teams)
metadata = Base.metadata
