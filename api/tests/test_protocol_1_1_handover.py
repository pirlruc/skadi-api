"""The vectors of protocol 1.1, and the reference code that makes them."""

import reference as ref
from vectors_1_1 import committed


def test_the_old_audit_key_hands_over_to_the_new_one() -> None:
    """The signature fits the new key and the sequence, and nothing else."""
    file = committed()
    handover = file.handover
    old, new = ref.unb64(handover.old_public_key), ref.unb64(handover.public_key)
    signature = ref.unb64(handover.signature)
    assert ref.endorsed(old, handover.from_sequence, new, signature)
    assert not ref.endorsed(old, handover.from_sequence + 1, new, signature)
    assert not ref.endorsed(new, handover.from_sequence, new, signature)
