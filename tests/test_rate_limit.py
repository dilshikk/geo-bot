import pytest

from app.rate_limit import Decision, RateLimiter


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_allows_up_to_limit_then_notifies_once() -> None:
    clock = FakeClock()
    limiter = RateLimiter(3, 60, clock=clock)
    assert [limiter.check(1) for _ in range(3)] == [Decision.ALLOWED] * 3
    assert limiter.check(1) is Decision.LIMITED_NOTIFY
    assert limiter.check(1) is Decision.LIMITED_SILENT


def test_users_are_independent() -> None:
    limiter = RateLimiter(1, 60, clock=FakeClock())
    assert limiter.check(1) is Decision.ALLOWED
    assert limiter.check(2) is Decision.ALLOWED


def test_window_slides() -> None:
    clock = FakeClock()
    limiter = RateLimiter(2, 60, clock=clock)
    limiter.check(1)
    clock.now = 30
    limiter.check(1)
    assert limiter.check(1) is Decision.LIMITED_NOTIFY
    clock.now = 60  # первый запрос вышел из окна
    assert limiter.check(1) is Decision.ALLOWED
    assert limiter.check(1) is Decision.LIMITED_NOTIFY


def test_memory_is_bounded() -> None:
    clock = FakeClock()
    limiter = RateLimiter(1, 10, max_keys=3, clock=clock)
    for user_id in range(50):
        clock.now = user_id
        limiter.check(user_id)
    assert len(limiter) <= 3


def test_stale_users_are_evicted() -> None:
    clock = FakeClock()
    limiter = RateLimiter(1, 10, max_keys=2, clock=clock)
    limiter.check(1)
    limiter.check(2)
    clock.now = 100
    limiter.check(3)
    assert len(limiter) == 1


@pytest.mark.parametrize(("limit", "window"), [(0, 60), (1, 0)])
def test_invalid_arguments(limit: int, window: float) -> None:
    with pytest.raises(ValueError):
        RateLimiter(limit, window)
