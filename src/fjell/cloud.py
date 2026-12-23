"""Lazy imports keep each SDK and adapter optional."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from fjell_lib_firestore import Firestore
    from fjell_lib_gcs import Gcs
__all__ = ["Firestore", "Gcs"]


def __getattr__(name: str) -> object:
    if name == "Firestore":
        from fjell_lib_firestore import Firestore

        return Firestore
    if name == "Gcs":
        from fjell_lib_gcs import Gcs

        return Gcs
    raise AttributeError(name)
