"""Cooperating POSIX writers on a trusted local filesystem."""

from collections.abc import Iterator
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path

from .model import Item, Key, check
from .store import Conflict, _publish, _same


class FileStore:
    """Store one item per JSON file. File names never contain caller-supplied path text."""

    def __init__(self, root: Path):
        self.root = root.resolve()
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)

    def path(self, key: Key) -> Path:
        digest = sha256(key.token().encode()).hexdigest()
        return self.root / digest[:2] / (digest + ".json")

    @contextmanager
    def _lock(self) -> Iterator[None]:
        import fcntl

        with (self.root / ".fjell.lock").open("a+b") as fp:
            fcntl.flock(fp, fcntl.LOCK_EX)
            yield

    def get(self, key: Key) -> Item | None:
        try:
            item = Item.from_json(self.path(key).read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        check(item.key == key, "file identity mismatch")
        return item

    def create(self, item: Item) -> None:
        path = self.path(item.key)
        with self._lock():
            path.parent.mkdir(mode=0o700, exist_ok=True)
            _publish(path, item.to_json(), replace=False)

    def replace(self, expected: Item, replacement: Item) -> None:
        _same(expected, replacement)
        with self._lock():
            if self.get(expected.key) != expected:
                raise Conflict
            _publish(self.path(expected.key), replacement.to_json(), replace=True)

    def remove(self, expected: Item) -> None:
        with self._lock():
            if self.get(expected.key) != expected:
                raise Conflict
            self.path(expected.key).unlink()
