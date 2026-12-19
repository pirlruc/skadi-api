"""Read and check the log of an athlete, like a client."""

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, utils
from pydantic import BaseModel

from skadi.vault.audit_routes import AuditPage
from tests import reference as ref
from tests.people import Person


class Entry(BaseModel):
    """The part of an entry that the tests read."""

    sequence: int
    action: str
    actor_id: str | None
    fields: list[str]


def check(page: AuditPage, previous: str = "0" * 64) -> list[Entry]:
    """Check the chain and every signature, like a client."""
    public = ec.EllipticCurvePublicKey.from_encoded_point(
        ec.SECP256R1(), ref.unb64(page.public_key)
    )
    for line in page.items:
        previous = ref.audit_hash(previous, line.entry.encode())
        assert line.hash == previous
        raw = ref.unb64(line.signature)
        signature = utils.encode_dss_signature(int.from_bytes(raw[:32]), int.from_bytes(raw[32:]))
        public.verify(signature, bytes.fromhex(line.hash), ec.ECDSA(hashes.SHA256()))
    return [Entry.model_validate_json(line.entry) for line in page.items]


def read_log(person: Person, after: int = 0) -> AuditPage:
    """Read the log."""
    return person.get(f"/me/audit?after={after}", AuditPage)
