"""Limits on attempts, and where a request comes from."""

from ipaddress import ip_network

import pytest

from skadi.auth.throttle import client_ip

PROXIES = [ip_network("10.0.0.0/8"), ip_network("fd00::/8")]


@pytest.mark.parametrize(
    ("peer", "header", "expected"),
    [
        # An unlisted peer can write any header, so only the peer counts.
        ("6.6.6.6", "1.2.3.4", "6.6.6.6"),
        # Through a listed proxy, the rightmost address that is not a proxy.
        ("10.0.0.1", "6.6.6.6, 1.2.3.4", "1.2.3.4"),
        ("10.0.0.1", "1.2.3.4, 10.0.0.7", "1.2.3.4"),
        ("10.0.0.1", "6.6.6.6, 1.2.3.4, 10.0.0.7, 10.0.0.8", "1.2.3.4"),
        # No header: the proxy itself.
        ("10.0.0.1", "", "10.0.0.1"),
        # Garbage after the last proxy: the last address that a proxy vouched for.
        ("10.0.0.1", "1.2.3.4, not-an-address, 10.0.0.7", "10.0.0.7"),
        ("10.0.0.1", "garbage", "10.0.0.1"),
        ("fd00::1", "2001:db8::1", "2001:db8::1"),
        # Only proxies in the chain: the leftmost of them.
        ("10.0.0.1", "10.0.0.2, 10.0.0.3", "10.0.0.2"),
    ],
)
def test_the_address_comes_only_from_listed_proxies(peer: str, header: str, expected: str) -> None:
    """A caller can write the first entries of the header, never the ones a proxy adds."""
    assert client_ip(peer, header, PROXIES, 10) == expected


def test_a_chain_is_followed_for_a_limited_number_of_hops() -> None:
    """Ten entries at most, and the last proxy that was read is the answer after that."""
    chain = ", ".join(["1.2.3.4", *[f"10.0.1.{number}" for number in range(10)]])
    assert client_ip("10.0.0.1", chain, PROXIES, 10) == "10.0.1.0"
