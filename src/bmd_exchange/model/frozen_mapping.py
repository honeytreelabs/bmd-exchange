"""An immutable mapping that supports :func:`copy.deepcopy`."""

import copy
from collections.abc import Iterator, Mapping
from typing import Any

# ``Any`` is intentional: this is a generic container mirroring ``dict``.
# ruff: noqa: ANN401


class FrozenMapping(Mapping[Any, Any]):
    """A read-only mapping backed by a private dict.

    Mutation attempts raise :class:`TypeError`, so raw field values cannot
    diverge from the parsed values of a journal entry. Copies made through
    :func:`copy.deepcopy` are :class:`FrozenMapping` instances as well, which
    keeps models immutable even when a deep copy bypasses ``__post_init__``.
    Plain dictionaries are only produced at the serialisation boundary; see
    :meth:`as_plain_dict` and
    :meth:`bmd_exchange.model.entry.JournalEntry.as_serializable`.

    :param data: initial key/value pairs.
    """

    __slots__ = ("_data",)

    def __init__(self, data: Mapping[Any, Any]) -> None:
        self._data: dict[Any, Any] = dict(data)

    def __getitem__(self, key: Any) -> Any:
        return self._data[key]

    def __iter__(self) -> Iterator[Any]:
        return iter(self._data)

    def __len__(self) -> int:
        return len(self._data)

    def __repr__(self) -> str:
        return repr(self._data)

    def __deepcopy__(self, memo: dict[int, Any]) -> "FrozenMapping":
        """Deep-copy into a new immutable snapshot.

        :param memo: deepcopy memo dictionary (per :mod:`copy` semantics).
        :returns: a new :class:`FrozenMapping` with deep-copied items.
        """
        return FrozenMapping(copy.deepcopy(self._data, memo))

    def as_plain_dict(self) -> dict[Any, Any]:
        """Return a plain, deep-copied dictionary of the same items.

        This is the serialisation boundary: JSON encoders and consumers of
        ``dataclasses.asdict`` output expect plain dictionaries, while model
        copies keep the immutable mapping type.

        :returns: a plain dictionary; the source stays immutable.
        """
        return copy.deepcopy(self._data)
