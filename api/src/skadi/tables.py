"""Every table. Importing this module fills the metadata that Alembic compares."""

from skadi.auth import models as auth
from skadi.catalog import models as catalog
from skadi.history import models as history
from skadi.jobs import models as jobs
from skadi.models import Base
from skadi.notices import models as notices
from skadi.results import models as results
from skadi.scoring import models as scoring
from skadi.season import models as season
from skadi.social import models as social
from skadi.teams import models as teams
from skadi.vault import models as vault

TABLE_MODULES = (
    auth,
    catalog,
    history,
    jobs,
    notices,
    results,
    scoring,
    season,
    social,
    teams,
    vault,
)
metadata = Base.metadata
