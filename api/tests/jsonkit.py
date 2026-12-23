"""Read the JSON of a reply without an `Any` in the tests."""

from httpx2 import Response
from pydantic import TypeAdapter

type Tree = dict[str, Tree] | list[Tree] | str | int | float | bool | None

_TREE: TypeAdapter[Tree] = TypeAdapter(Tree)
_OBJECT = TypeAdapter(dict[str, object])
_ROWS = TypeAdapter(list[dict[str, object]])


def doc(reply: Response) -> dict[str, object]:
    """Read a reply that holds one object."""
    return _OBJECT.validate_json(reply.content)


def rows(reply: Response) -> list[dict[str, object]]:
    """Read a reply that holds a list of objects."""
    return _ROWS.validate_json(reply.content)


def code(reply: Response) -> object:
    """Read the code of a problem."""
    return doc(reply)["code"]


def line(text: str) -> dict[str, object]:
    """Read one line of the log."""
    return _OBJECT.validate_json(text)


def tree(text: str | bytes) -> Tree:
    """Read any JSON document."""
    return _TREE.validate_json(text)


def obj(node: Tree) -> dict[str, Tree]:
    """Narrow a node to an object."""
    assert isinstance(node, dict)
    return node


def at(node: Tree, *keys: str) -> Tree:
    """Follow a path of keys down an object tree."""
    for key in keys:
        node = obj(node)[key]
    return node
