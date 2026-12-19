"""The published vectors. Clients run the same file."""

import json

import pytest
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils
from pydantic import BaseModel

from tests import reference as ref
from tests import vectors


class _Sealed(BaseModel):
    """Document of a sealed message."""

    version: int
    ephemeral_key: str
    iv: str
    ciphertext: str

    def message(self) -> ref.Sealed:
        """Decode the document."""
        return ref.Sealed(*map(ref.unb64, (self.ephemeral_key, self.iv, self.ciphertext)))


class _TeamKey(BaseModel):
    """Vector of a team key."""

    admin_private_key: str
    private_key: str
    public_key: str
    fingerprint: str
    context: str
    sealed: _Sealed


class _Envelope(BaseModel):
    """Vector of an envelope."""

    context: str
    plaintext: str
    sealed: _Sealed


class _Audit(BaseModel):
    """Vector of an audit entry."""

    previous: str
    entry: str
    hash: str
    public_key: str
    signature: str


class _File(BaseModel):
    """The parts of the file that these tests open."""

    team_key: _TeamKey
    envelope: _Envelope
    audit: _Audit


@pytest.fixture(scope="module", name="file")
def _file() -> _File:
    """Read the committed vectors."""
    return _File.model_validate_json(vectors.TARGET.read_bytes())


def _private(text: str) -> ec.EllipticCurvePrivateKey:
    """Load a private key."""
    key = serialization.load_der_private_key(ref.unb64(text), None)
    assert isinstance(key, ec.EllipticCurvePrivateKey)
    return key


def test_the_committed_vectors_are_reproduced() -> None:
    """Every deterministic value equals the file. Only a signature is random."""
    built = json.dumps(vectors.build(), indent=2, ensure_ascii=False).splitlines()
    stored = vectors.TARGET.read_text(encoding="utf-8").splitlines()
    changed = [line.split(":")[0].strip() for line in set(built) ^ set(stored)]
    assert set(changed) <= {'"signature"'}


def test_an_admin_opens_the_team_key(file: _File) -> None:
    """The sealed key is the private half of the published key."""
    key = file.team_key
    opened = ref.unseal(_private(key.admin_private_key), key.sealed.message(), key.context.encode())
    assert ref.b64(opened) == key.private_key
    assert ref.b64(ref.public_bytes(_private(ref.b64(opened)))) == key.public_key
    assert ref.fingerprint(vectors.TEAM, ref.unb64(key.public_key)) == key.fingerprint


def test_the_team_opens_the_envelope(file: _File) -> None:
    """The plaintext is padded, so its length does not tell the values."""
    team, sealed = _private(file.team_key.private_key), file.envelope.sealed.message()
    opened = ref.unseal(team, sealed, vectors.envelope_context())
    assert opened.decode() == file.envelope.plaintext
    assert len(opened) == ref.PADDING


def test_the_audit_entry_is_chained_and_signed(file: _File) -> None:
    """A changed entry has another hash, and the signature does not fit it."""
    entry = file.audit
    assert ref.audit_hash(entry.previous, entry.entry.encode()) == entry.hash
    public = ec.EllipticCurvePublicKey.from_encoded_point(
        ec.SECP256R1(), ref.unb64(entry.public_key)
    )
    raw = ref.unb64(entry.signature)
    der = utils.encode_dss_signature(int.from_bytes(raw[:32]), int.from_bytes(raw[32:]))
    public.verify(der, bytes.fromhex(entry.hash), ec.ECDSA(hashes.SHA256()))
    changed = ref.audit_hash(entry.previous, entry.entry.replace("opened", "shared").encode())
    with pytest.raises(InvalidSignature):
        public.verify(der, bytes.fromhex(changed), ec.ECDSA(hashes.SHA256()))
