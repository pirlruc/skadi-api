"""Create two teams on a running stack and write the seed file of common-tenant-outsider.

APP-TENANT-002: the job calls every route as a member of one team and as somebody of another.
It needs real identifiers, so this script makes them through the public routes, as a person does:
three accounts verified with the mail that Mailpit catches, a team for each of two admins, an
athlete in the first team, a race of that team, a sign-up, a trip, and a row of history.

    python api/scripts/tenant_seed.py --api http://127.0.0.1:8010 --mail http://127.0.0.1:8025 \
        --out .cache/tenant-seeds.json

The accounts of a person stay on the stack. Run it once on a new stack.
"""

import argparse
import http.client
import json
import re
import time
import urllib.parse
from pathlib import Path
from uuid import uuid4

PHRASE = "uma palavra comprida"
PAST = {"year": 2022, "name": "10 km da Aldeia", "athletes": 5}
UNPROVEN = ("envelope_id", "question_id", "result_id", "token")
TOKEN = re.compile(r"#(\S+)")
type Tree = dict[str, Tree] | list[Tree] | str | int | float | bool | None
Json = dict[str, object]


def parse(raw: bytes) -> Tree:
    """Read a JSON document."""
    tree: Tree = json.loads(raw)
    return tree


def obj(node: Tree) -> dict[str, Tree]:
    """Narrow a node to an object."""
    if not isinstance(node, dict):
        raise TypeError("an object was expected")
    return node


def rows(node: Tree) -> list[Tree]:
    """Narrow a node to a list."""
    if not isinstance(node, list):
        raise TypeError("a list was expected")
    return node


def key(node: Tree, name: str) -> str:
    """Read a text member of an object."""
    value = obj(node)[name]
    if not isinstance(value, str):
        raise TypeError("a text was expected")
    return value


class Stack:
    """The API and the mail catcher of a local stack."""

    def __init__(self, api: str, mail: str) -> None:
        """Remember the addresses, without a trailing slash."""
        self.api = api.rstrip("/") + "/api/v1"
        self.mail = mail.rstrip("/")
        self.used: set[str] = set()

    def call(self, method: str, path: str, body: object = None, bearer: str = "") -> Tree:
        """Send one request and return the JSON of the reply, or None when it has none.

        Args:
            method: HTTP method.
            path: Path below /api/v1.
            body: A document to send as JSON.
            bearer: Access token of the caller.

        Returns:
            The decoded reply.
        """
        headers = {"Content-Type": "application/json"}
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        data = None if body is None else json.dumps(body)
        raw = fetch(self.api + path, method, data, headers)
        return parse(raw) if raw else None

    def token_for(self, email: str) -> str:
        """Wait for the mail to an address and return the token in its link.

        Args:
            email: Address of the account.

        Returns:
            The token after the `#`.

        Raises:
            TimeoutError: No mail came in 30 seconds.
        """
        query = urllib.parse.quote(f"to:{email}")
        for _ in range(30):
            found = rows(obj(parse(fetch(f"{self.mail}/api/v1/search?query={query}")))["messages"])
            for message in found:
                text = key(parse(fetch(f"{self.mail}/api/v1/message/{key(message, 'ID')}")), "Text")
                link = TOKEN.search(text)
                if link and link.group(1) not in self.used:
                    self.used.add(link.group(1))
                    return link.group(1)
            time.sleep(1)
        raise TimeoutError(f"no mail to {email}")


def fetch(
    url: str, method: str = "GET", data: str | None = None, headers: dict[str, str] | None = None
) -> bytes:
    """Send one request to a local URL and return the body of a successful reply.

    Args:
        url: Address on this machine.
        method: HTTP method.
        data: Text of the body.
        headers: Request headers.

    Returns:
        The body.

    Raises:
        RuntimeError: The status is not 2xx.
    """
    parts = urllib.parse.urlsplit(url)
    connection = http.client.HTTPConnection(parts.hostname or "", parts.port, timeout=20)
    try:
        target = parts.path + (f"?{parts.query}" if parts.query else "")
        connection.request(method, target, data, headers or {})
        reply = connection.getresponse()
        body = reply.read()
    finally:
        connection.close()
    if not 200 <= reply.status < 300:
        raise RuntimeError(f"{method} {parts.path}: {reply.status} {body[:200]!r}")
    return body


def person(stack: Stack, name: str, run: str) -> tuple[str, str]:
    """Create an account, verify it, and sign in like a phone.

    Args:
        stack: The stack.
        name: Alias.
        run: A word that makes the address new on every run.

    Returns:
        The email and the access token.
    """
    email = f"{name.lower()}-{run}@example.org"
    stack.call("POST", "/auth/register", {"email": email, "alias": name, "password": PHRASE})
    stack.call("POST", "/auth/verify", {"token": stack.token_for(email)})
    login = {"email": email, "password": PHRASE, "client": "mobile", "device": "Seed"}
    tokens = obj(stack.call("POST", "/auth/login", login))["tokens"]
    return email, key(tokens, "access_token")


def race_body() -> Json:
    """Return a race that a team adds."""
    return {
        "name": "10 km da Aldeia 2027",
        "event_type": "road",
        "municipality": "Mafra",
        "district": "Lisboa",
        "start_date": "2027-05-09",
        "start_time": "09:30",
        "distances": [{"name": "Corrida", "distance_km": "10"}],
        "phases": [
            {
                "phase_name": "Única",
                "opens_at": "2027-01-01T00:00:00Z",
                "closes_at": "2027-05-01T00:00:00Z",
                "price_eur": "7.50",
            }
        ],
    }


def teams(stack: Stack, ana: str, rui: tuple[str, str], ze: str) -> dict[str, str]:
    """Make the teams, the athlete, the race, and the rows that hang from them.

    Args:
        stack: The stack.
        ana: Token of the admin of the first team.
        rui: Email and token of the athlete.
        ze: Token of the admin of the second team.

    Returns:
        The identifiers by the name of their path parameter.
    """
    team = key(stack.call("POST", "/teams", {"name": "Lobos da Serra"}, ana), "id")
    stack.call("POST", "/teams", {"name": "Gaivotas"}, ze)
    stack.call("POST", f"/teams/{team}/invitations", {"email": rui[0]}, ana)
    stack.call("POST", "/invitations/accept", {"token": stack.token_for(rui[0])}, rui[1])
    race = key(stack.call("POST", f"/teams/{team}/races", race_body(), ana), "id")
    stack.call("PUT", f"/teams/{team}/season/{race}", {}, ana)
    ids = {"team_id": team, "race_id": race, **sign_up(stack, team, race, (ana, rui[1]))}
    # An accepted invitation leaves the list, so a second one stays open.
    stack.call("POST", f"/teams/{team}/invitations", {"email": "open@example.org"}, ana)
    invitations = rows(stack.call("GET", f"/teams/{team}/invitations", None, ana))
    stack.call("POST", f"/teams/{team}/history", {"rows": [PAST]}, ana)
    past = rows(stack.call("GET", f"/teams/{team}/history", None, ana))
    return {**ids, "invitation_id": key(invitations[0], "id"), "past_id": key(past[0], "id")}


def sign_up(stack: Stack, team: str, race: str, tokens: tuple[str, str]) -> dict[str, str]:
    """Enroll the athlete and offer a trip. Return the distance, the enrollment, and the trip."""
    ana, rui = tokens
    cards = rows(stack.call("GET", f"/teams/{team}/races", None, ana))
    card = next(card for card in cards if key(card, "id") == race)
    distance = key(rows(obj(card)["distances"])[0], "id")
    body = {"distance_id": distance}
    enrolled = stack.call("PUT", f"/teams/{team}/season/{race}/me", body, rui)
    offer = {"kind": "car", "place": "Mafra", "places": 3}
    stack.call("POST", f"/teams/{team}/season/{race}/trips", offer, rui)
    trips = rows(stack.call("GET", f"/teams/{team}/season/{race}/trips", None, ana))
    return {
        "distance_id": distance,
        "enrollment_id": key(enrolled, "id"),
        "trip_id": key(trips[0], "id"),
    }


def seeds(stack: Stack) -> Json:
    """Build the seed file.

    Args:
        stack: The stack.

    Returns:
        The document that check_tenant_outsider.py reads.
    """
    run = uuid4().hex[:8]
    _, ana = person(stack, "Ana", run)
    rui = person(stack, "Rui", run)
    _, ze = person(stack, "Ze", run)
    params = teams(stack, ana, rui, ze)
    members = rows(stack.call("GET", f"/teams/{params['team_id']}/members", None, ana))
    params["user_id"] = next(
        key(row, "user_id") for row in members if key(row, "role") == "athlete"
    )
    params["session_id"] = key(rows(stack.call("GET", "/auth/sessions", None, ana))[0], "id")
    # Identifiers that no GET can prove: a vault needs keys, a result needs a past race.
    params.update({name: str(uuid4()) for name in UNPROVEN} | {"version": "1"})
    return {
        "outsider": {"Authorization": f"Bearer {ze}"},
        "member": {"Authorization": f"Bearer {ana}"},
        "params": params,
        "routes": {
            f"GET /api/v1/teams/{{team_id}}/{name}": {"query": {"year": 2027}}
            for name in ("season", "budget")
        },
    }


class Options(argparse.Namespace):
    """The options of the command line."""

    api: str
    mail: str
    out: Path


def main() -> None:
    """Read the options, seed the stack, and write the file."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", required=True)
    parser.add_argument("--mail", required=True)
    parser.add_argument("--out", type=Path, required=True)
    options = parser.parse_args(namespace=Options())
    options.out.parent.mkdir(parents=True, exist_ok=True)
    seeded = seeds(Stack(options.api, options.mail))
    options.out.write_text(json.dumps(seeded, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
