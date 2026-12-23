"""Small read-through cache. Create a separate instance per authorization scope."""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Callable
from math import isfinite
from threading import Lock
from time import monotonic

from .model import Item, Key, check
from .store import Reader, Store


class Cache:
    def __init__(
        self,
        reader: Reader,
        *,
        ttl: float = 30,
        capacity: int = 128,
        clock: Callable[[], float] = monotonic,
    ):
        check(
            isfinite(ttl) and ttl > 0 and type(capacity) is int and capacity > 0,
            "invalid cache bounds",
        )
        self._reader, self._clock, self._ttl, self._capacity = reader, clock, ttl, capacity
        self._lock = Lock()
        self._generation = 0
        self._items: OrderedDict[Key, tuple[float, Item]] = OrderedDict()

    def invalidate(self, key: Key | None = None) -> None:
        with self._lock:
            self._generation += 1
            if key is None:
                self._items.clear()
            else:
                self._items.pop(key, None)

    def get(self, key: Key) -> Item | None:
        with self._lock:
            generation = self._generation
            entry = self._items.pop(key, None)
            if entry and entry[0] > self._clock():
                self._items[key] = entry
                return entry[1]
        item = self._reader.get(key)
        if item is None:
            return None
        check(item.key == key, "reader returned a different identity")
        with self._lock:
            if self._generation == generation:
                self._items[key] = (self._clock() + self._ttl, item)
                self._items.move_to_end(key)
                if len(self._items) > self._capacity:
                    self._items.popitem(last=False)
        return item


class CachedStore(Cache):
    """Forward mutations and invalidate even after a write with an uncertain outcome."""

    def __init__(self, store: Store, *, ttl: float = 30, capacity: int = 128):
        super().__init__(store, ttl=ttl, capacity=capacity)
        self._store = store

    def create(self, item: Item) -> None:
        try:
            self._store.create(item)
        finally:
            self.invalidate(item.key)

    def replace(self, expected: Item, replacement: Item) -> None:
        try:
            self._store.replace(expected, replacement)
        finally:
            self.invalidate(expected.key)

    def remove(self, expected: Item) -> None:
        try:
            self._store.remove(expected)
        finally:
            self.invalidate(expected.key)
