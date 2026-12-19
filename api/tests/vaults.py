"""What a client does with keys. Only tests can decrypt."""

import secrets
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from pydantic import TypeAdapter

from skadi.season.views import EnrollmentView
from skadi.vault.documents import EnvelopeBody, Sealed
from skadi.vault.envelope_routes import SharedView
from skadi.vault.key_routes import KeyView
from skadi.vault.own_routes import VaultView
from skadi.vault.question_routes import QuestionView
from tests import reference as ref
from tests.kit import Town
from tests.people import Json, Person

ENVELOPES = TypeAdapter(list[EnvelopeBody])
SHARED = TypeAdapter(list[SharedView])
QUESTIONS = TypeAdapter(list[QuestionView])
DETAILS = {"full_name": "Marca Pessoal Silva", "tax_number": "299999990"}


def new_key() -> ec.EllipticCurvePrivateKey:
    """Create a key pair."""
    return ec.generate_private_key(ec.SECP256R1())


def sealed_json(message: ref.Sealed) -> dict[str, str | int]:
    """Write a sealed message as its document."""
    return {
        "version": 1,
        "ephemeral_key": ref.b64(message.ephemeral_key),
        "iv": ref.b64(message.nonce),
        "ciphertext": ref.b64(message.ciphertext),
    }


def read_sealed(document: Sealed) -> ref.Sealed:
    """Read a sealed message."""
    parts = (document.ephemeral_key, document.iv, document.ciphertext)
    return ref.Sealed(*(ref.unb64(part) for part in parts))


def seal(receiver: bytes, plaintext: bytes, bound: bytes) -> dict[str, str | int]:
    """Seal to a public key with fresh randomness."""
    return sealed_json(ref.seal(receiver, plaintext, bound, new_key(), secrets.token_bytes(12)))


def moment(value: datetime) -> str:
    """Write a time as the protocol does."""
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class Device:
    """The device of one person."""

    town: Town
    person: Person
    key: ec.EllipticCurvePrivateKey = field(default_factory=new_key)
    revision: int = 0

    def save_vault(self) -> VaultView:
        """Send the state of the vault."""
        body: Json = {
            "based_on": self.revision,
            "revision": self.revision + 1,
            "public_key": ref.b64(ref.public_bytes(self.key)),
            "checksum": ref.b64(ref.checksum(b"salt", DETAILS)),
            "filled_fields": ["tax_number", "full_name"],
        }
        self.revision += 1
        return self.person.send("PUT", "/me/vault", body, VaultView)

    def start_key(self, team: str, *others: "Device") -> ec.EllipticCurvePrivateKey:
        """Create the next team key for this admin and others."""
        version = self.person.get(f"{team}/key", KeyView).version + 1
        key = new_key()
        body = {
            "version": version,
            "public_key": ref.b64(ref.public_bytes(key)),
            "wraps": [self.wrap(team, version, key, admin) for admin in (self, *others)],
        }
        self.person.post_json(f"{team}/key", body, 201)
        return key

    def wrap(
        self, team: str, version: int, key: ec.EllipticCurvePrivateKey, admin: "Device"
    ) -> dict[str, object]:
        """Seal the private team key to an admin."""
        team_id = team.removeprefix("/teams/")
        bound = ref.context("skadi/team-key/1", team_id, version, str(admin.person.id))
        sealed = seal(ref.public_bytes(admin.key), ref.pkcs8(key), bound)
        return {"user_id": str(admin.person.id), "sealed": sealed}

    def read_key(self, team: str) -> ec.EllipticCurvePrivateKey:
        """Open the own copy of the team key."""
        view = self.person.get(f"{team}/key", KeyView)
        assert view.own_wrap is not None
        team_id = team.removeprefix("/teams/")
        bound = ref.context("skadi/team-key/1", team_id, view.version, str(self.person.id))
        raw = ref.unseal(self.key, read_sealed(view.own_wrap), bound)
        key = serialization.load_der_private_key(raw, None)
        assert isinstance(key, ec.EllipticCurvePrivateKey)
        return key

    def envelope(self, race: str, mine: EnrollmentView, hours: int = 48) -> dict[str, object]:
        """Encrypt the details for one race."""
        team, _, race_id = race.partition("/season/")
        team_id = team.removeprefix("/teams/")
        key = self.person.get(f"{team}/key", KeyView)
        assert key.public_key is not None
        ident, distance = str(uuid4()), str(mine.distance_id or race_id)
        until, names = moment(self.town.world.now + timedelta(hours=hours)), sorted(DETAILS)
        bound = envelope_context(
            team_id, key.version, race_id, distance, str(self.person.id), ident, names, until
        )
        sealed = seal(ref.unb64(key.public_key), ref.padded(DETAILS), bound)
        return {
            "id": ident,
            "team_id": team_id,
            "team_key_version": key.version,
            "race_id": race_id,
            "distance_id": distance,
            "athlete_id": str(self.person.id),
            "fields": names,
            "expires_at": until,
            "sealed": sealed,
        }

    def share(self, race: str, mine: EnrollmentView, hours: int = 48) -> UUID:
        """Encrypt, send, and return the id."""
        reply = self.person.post_json("/me/envelopes", self.envelope(race, mine, hours), 201)
        return SharedView.model_validate_json(reply).id


def envelope_context(*lines: str | int | list[str]) -> bytes:
    """Build the authenticated values of an envelope."""
    plain = [",".join(line) if isinstance(line, list) else line for line in lines]
    return ref.context("skadi/envelope/1", *plain)


def read_envelope(key: ec.EllipticCurvePrivateKey, body: EnvelopeBody) -> bytes:
    """Decrypt like the browser of an admin."""
    bound = envelope_context(
        str(body.team_id),
        body.team_key_version,
        str(body.race_id),
        str(body.distance_id),
        str(body.athlete_id),
        str(body.id),
        list(body.fields),
        moment(body.expires_at),
    )
    return ref.unseal(key, read_sealed(body.sealed), bound)
