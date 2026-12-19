"""Requests and replies of the account routes."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from skadi.fields import Address, Body, Line, Password, Secret
from skadi.teams.queries import TeamSummary


class Registration(Body):
    """A new account."""

    email: Address
    alias: Line
    password: Password


class Login(Body):
    """Credentials. A phone asks for tokens, a browser gets a cookie."""

    email: Address
    password: Secret
    client: Literal["web", "mobile"] = "web"
    device: Line = "Navegador"


class LinkToken(Body):
    """The token of a mail link."""

    token: Secret


class AddressOnly(Body):
    """An address that asks for a mail."""

    email: Address


class NewPassword(Body):
    """A new password, allowed by a mail link."""

    token: Secret
    password: Password


class PasswordChange(Body):
    """A new password, allowed by the current one."""

    current: Secret
    password: Password


class PasswordOnly(Body):
    """The current password, as a confirmation."""

    password: Secret


class Refresh(Body):
    """The refresh token of a phone."""

    refresh_token: Secret


class AccountChange(Body):
    """What people may change about themselves."""

    alias: Line


class Tokens(BaseModel):
    """Tokens of a phone. Each refresh token works once."""

    access_token: str
    refresh_token: str
    expires_in: int


class SignedIn(BaseModel):
    """Result of a sign-in. A browser gets no tokens."""

    tokens: Tokens | None


class Me(BaseModel):
    """The signed-in account."""

    id: UUID
    email: str
    alias: str
    teams: list[TeamSummary]
    # Browsers send it as X-CSRF-Token with every change.
    csrf_token: str


class SessionView(BaseModel):
    """A signed-in browser or phone."""

    id: UUID
    device: str
    client: str
    created_at: datetime
    last_seen_at: datetime
    current: bool
