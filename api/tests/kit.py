"""A typed client, a movable clock, and a mailbox."""

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from fastapi import FastAPI
from fastapi.testclient import TestClient

from skadi.deps import Context
from skadi.jobs.worker import run_one
from skadi.mail import Mail
from skadi.teams.routes import TeamView
from tests.calendar_kit import Calendar
from tests.people import PHRASE, Json, Person

START = datetime(2027, 1, 10, 12, 0, tzinfo=UTC)


_LINK = re.compile(r"#(\S+)")


@dataclass
class World:
    """The state that tests move by hand."""

    now: datetime = START
    mails: list[Mail] = field(default_factory=list)
    mail_works: bool = True
    pushes: list[tuple[str, str]] = field(default_factory=list)
    push_status: int = 201
    calendar: Calendar = field(default_factory=Calendar)

    def clock(self) -> datetime:
        """Return the time of the test."""
        return self.now

    def push(self, address: str, header: str) -> int:
        """Keep a push and answer like a push service."""
        self.pushes.append((address, header))
        return self.push_status

    def send(self, mail: Mail) -> None:
        """Keep a mail, or fail like a server that is down."""
        if not self.mail_works:
            raise ConnectionError("mail server is down")
        self.mails.append(mail)


@dataclass
class Town:
    """The application, its worker, and the people who use it."""

    http_app: FastAPI
    app: Context
    world: World

    def visitor(self) -> Person:
        """Return somebody who is not signed in."""
        return Person(TestClient(self.http_app, base_url="https://testserver"))

    def work(self) -> None:
        """Run every job that is due."""
        while run_one(self.app):
            pass

    def pass_time(self, **span: float) -> None:
        """Move the clock."""
        self.world.now += timedelta(**span)

    def sync(self) -> None:
        """Wait for the next read of the calendar."""
        self.pass_time(minutes=15)
        self.work()

    def link(self, email: str) -> str:
        """Deliver the mail and return the token of the last link to an address."""
        self.work()
        mail = [mail for mail in self.world.mails if mail.to == email][-1]
        found = _LINK.search(mail.text)
        assert found is not None
        return found.group(1)

    def person(self, name: str) -> Person:
        """Create an account through the public routes and sign in."""
        somebody = self.visitor()
        somebody.email = f"{name.lower()}@example.org"
        body: Json = {"email": somebody.email, "alias": name, "password": PHRASE}
        somebody.call("POST", "/auth/register", body, 202)
        somebody.call("POST", "/auth/verify", {"token": self.link(somebody.email)}, 204)
        somebody.sign_in()
        return somebody

    def team(self, admin: Person, *athletes: Person) -> str:
        """Create a team and bring its athletes in by invitation."""
        team = admin.send("POST", "/teams", {"name": "Lobos da Serra"}, TeamView, 201)
        for athlete in athletes:
            invited: Json = {"email": athlete.email}
            admin.call("POST", f"/teams/{team.id}/invitations", invited, 201)
            athlete.call("POST", "/invitations/accept", {"token": self.link(athlete.email)})
        return f"/teams/{team.id}"
