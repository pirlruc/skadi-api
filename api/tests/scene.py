"""A team with a key, a chosen race, and one athlete who signed up."""

from dataclasses import dataclass
from datetime import timedelta

from cryptography.hazmat.primitives.asymmetric import ec

from skadi.season.views import EnrollmentView
from tests.kit import START, Town
from tests.people import Json
from tests.season import choose, join, rows
from tests.vaults import Device


@dataclass
class Scene:
    """A team with a key, a chosen race, and one athlete who signed up."""

    town: Town
    admin: Device
    athlete: Device
    team: str
    race: str
    key: ec.EllipticCurvePrivateKey
    mine: EnrollmentView

    @property
    def chosen(self) -> Json:
        """The enrollment, as admins name it."""
        return {"enrollment_ids": [str(self.mine.id)]}

    def state(self) -> str:
        """What the admin sees about the data."""
        return rows(self.admin.person, self.race)["Rui"].data


def make_scene(town: Town) -> Scene:
    """Prepare everything up to the decision to share."""
    admin, athlete = Device(town, town.person("Ana")), Device(town, town.person("Rui"))
    team = town.team(admin.person, athlete.person)
    admin.save_vault()
    key = admin.start_key(team)
    deadline = (START + timedelta(days=20)).isoformat()
    race = choose(town, admin.person, team, terms={"deadline": deadline})
    return Scene(town, admin, athlete, team, race, key, join(athlete.person, race))
