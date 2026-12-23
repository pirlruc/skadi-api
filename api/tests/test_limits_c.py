"""Limits on attempts, and where a request comes from."""

from skadi.auth.throttle import client_ip, proxy_policy
from skadi.config import Settings


def test_the_old_count_means_private_networks_and_that_many_hops() -> None:
    """TRUSTED_PROXIES=1 keeps working, and it is a deprecated setting."""
    networks, hops = proxy_policy(Settings(trusted_proxies=1))
    assert hops == 1
    assert client_ip("172.18.0.5", "6.6.6.6, 1.2.3.4", networks, hops) == "1.2.3.4"
    assert client_ip("172.18.0.5", "1.2.3.4, 10.9.9.9", networks, hops) == "10.9.9.9"
    assert client_ip("6.6.6.6", "1.2.3.4", networks, hops) == "6.6.6.6"
    assert proxy_policy(Settings()) == ([], 0)


def test_the_list_is_read_from_a_comma_separated_value() -> None:
    """One variable in Compose, and a list in the settings."""
    given = Settings(trusted_proxy_networks="172.30.0.5/32, fd00::/8")
    assert [str(network) for network in given.trusted_proxy_networks] == [
        "172.30.0.5/32",
        "fd00::/8",
    ]
    assert proxy_policy(given)[1] == 10
