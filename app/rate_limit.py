"""Ограничение частоты запросов в памяти (скользящее окно, без БД)."""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable, Hashable
from enum import Enum


class Decision(Enum):
    ALLOWED = "allowed"
    # Лимит превышен впервые в этом окне — стоит один раз предупредить пользователя.
    LIMITED_NOTIFY = "limited_notify"
    # Лимит превышен повторно — молча игнорируем, чтобы бот сам не спамил.
    LIMITED_SILENT = "limited_silent"


class RateLimiter:
    """Не больше ``limit`` событий за ``window`` секунд на ключ (например, user_id)."""

    def __init__(
        self,
        limit: int,
        window: float = 60.0,
        *,
        max_keys: int = 10_000,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if limit < 1 or window <= 0:
            raise ValueError("limit >= 1 и window > 0")
        self._limit = limit
        self._window = window
        self._max_keys = max_keys
        self._clock = clock
        self._hits: dict[Hashable, deque[float]] = {}
        self._notified_until: dict[Hashable, float] = {}

    def check(self, key: Hashable) -> Decision:
        now = self._clock()
        hits = self._hits.get(key)
        if hits is None:
            if len(self._hits) >= self._max_keys:
                self._evict_stale(now)
            hits = self._hits[key] = deque()
        self._drop_old(hits, now)

        if len(hits) < self._limit:
            hits.append(now)
            return Decision.ALLOWED

        if self._notified_until.get(key, 0.0) > now:
            return Decision.LIMITED_SILENT
        # Следующее предупреждение — не раньше, чем освободится слот.
        self._notified_until[key] = hits[0] + self._window
        return Decision.LIMITED_NOTIFY

    def __len__(self) -> int:
        return len(self._hits)

    def _drop_old(self, hits: deque[float], now: float) -> None:
        border = now - self._window
        while hits and hits[0] <= border:
            hits.popleft()

    def _evict_stale(self, now: float) -> None:
        # Защита памяти: удаляем пользователей без запросов в текущем окне.
        for key in list(self._hits):
            hits = self._hits[key]
            self._drop_old(hits, now)
            if not hits:
                del self._hits[key]
                self._notified_until.pop(key, None)
        # Если все активны — вытесняем самых старых, чтобы не расти бесконечно.
        while len(self._hits) >= self._max_keys:
            oldest = min(self._hits, key=lambda k: self._hits[k][-1])
            del self._hits[oldest]
            self._notified_until.pop(oldest, None)
