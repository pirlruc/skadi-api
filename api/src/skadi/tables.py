"""Every table. Importing this module fills the metadata that Alembic compares."""

from skadi.auth import models as auth
from skadi.catalog import models as catalog
from skadi.jobs import models as jobs
from skadi.models import Base
from skadi.notices import models as notices
from skadi.season import models as season
from skadi.teams import models as teams
from skadi.vault import models as vault

TABLE_MODULES = (auth, catalog, jobs, notices, season, teams, vault)
metadata = Base.metadata
