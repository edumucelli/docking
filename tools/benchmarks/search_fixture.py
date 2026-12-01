"""Deterministic providers for the component and GTK Search workloads."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from docking.search.coordinator import SearchRequest
    from docking.search.types import SearchBatch


class FixtureSearchProvider:
    def __init__(
        self,
        provider_id: str,
        search: Callable[[SearchRequest], Iterable[SearchBatch]] | None = None,
    ) -> None:
        self.provider_id = provider_id
        self._search = search

    def search(self, request: SearchRequest) -> Iterable[SearchBatch]:
        return () if self._search is None else self._search(request)
