"""Somebody who calls the API."""

from dataclasses import dataclass
from uuid import UUID

from fastapi.testclient import TestClient
from httpx2 import Response
from pydantic import BaseModel

from skadi.auth.schemas import Me, SignedIn, Tokens
from skadi.errors import Problem

PHRASE = "uma palavra comprida"


type Value = str | int | float | bool | None | list[str] | dict[str, str]
type Json = dict[str, Value | list[dict[str, str]]]


def plain(model: BaseModel) -> object:
    """Turn a model into values that a request can send."""
    return model.model_dump(mode="json")


@dataclass
class Person:
    """Somebody with a client of their own."""

    http: TestClient
    email: str = ""
    csrf: str = ""
    id: UUID = UUID(int=0)

    def call(self, method: str, path: str, body: Json | None = None, status: int = 200) -> Response:
        """Send a request and check the status."""
        headers = {"x-csrf-token": self.csrf} if self.csrf else {}
        reply: Response = self.http.request(method, f"/api/v1{path}", json=body, headers=headers)
        assert reply.status_code == status, f"{method} {path}: {reply.status_code} {reply.text}"
        return reply

    def get[T: BaseModel](self, path: str, model: type[T]) -> T:
        """Read one document."""
        return model.model_validate_json(self.call("GET", path).content)

    def send[T: BaseModel](
        self, method: str, path: str, body: Json | None, model: type[T], status: int = 200
    ) -> T:
        """Send a change and read the reply."""
        return model.model_validate_json(self.call(method, path, body, status).content)

    def post_json(self, path: str, body: object, status: int) -> bytes:
        """Send a nested document and return the raw reply."""
        return self.document("POST", path, body, status)

    def put_json(self, path: str, body: object, status: int) -> bytes:
        """Replace a nested document and return the raw reply."""
        return self.document("PUT", path, body, status)

    def document(self, method: str, path: str, body: object, status: int) -> bytes:
        """Send any document."""
        headers = {"x-csrf-token": self.csrf}
        reply: Response = self.http.request(method, f"/api/v1{path}", json=body, headers=headers)
        assert reply.status_code == status, f"{path}: {reply.status_code} {reply.text}"
        return reply.content

    def refused(self, method: str, path: str, body: Json | None = None, status: int = 403) -> str:
        """Expect a problem document and return its code."""
        reply = self.call(method, path, body, status)
        return Problem.model_validate_json(reply.content).code

    def sign_in(self, password: str = PHRASE) -> None:
        """Open a browser session."""
        self.csrf = ""
        body: Json = {"email": self.email, "password": password}
        assert self.send("POST", "/auth/login", body, SignedIn).tokens is None
        me = self.get("/auth/me", Me)
        self.csrf, self.id = me.csrf_token, me.id


def phone_tokens(person: Person, password: str = PHRASE) -> Tokens:
    """Sign in like the mobile app."""
    body: Json = {
        "email": person.email,
        "password": password,
        "client": "mobile",
        "device": "Pixel",
    }
    tokens = person.send("POST", "/auth/login", body, SignedIn).tokens
    assert tokens is not None
    return tokens
