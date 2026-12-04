from typing import Any
from unittest.mock import AsyncMock, MagicMock

from aiogram.types import Message, User

from app.rate_limit import RateLimiter
from app.security import AccessMiddleware
from app.utils.formatters import RATE_LIMITED_TEXT


def user(user_id: int, *, is_bot: bool = False) -> User:
    return User(id=user_id, is_bot=is_bot, first_name="Test")


def message() -> MagicMock:
    msg = MagicMock(spec=Message)
    msg.answer = AsyncMock()
    return msg


async def call(mw: AccessMiddleware, msg: MagicMock, data: dict[str, Any]) -> AsyncMock:
    handler = AsyncMock(return_value="handled")
    await mw(handler, msg, data)
    return handler


async def test_open_bot_passes_any_user() -> None:
    mw = AccessMiddleware(frozenset(), RateLimiter(5))
    handler = await call(mw, message(), {"event_from_user": user(1)})
    handler.assert_awaited_once()


async def test_allowlist_blocks_strangers_silently() -> None:
    mw = AccessMiddleware(frozenset({42}), RateLimiter(5))
    msg = message()
    handler = await call(mw, msg, {"event_from_user": user(7)})
    handler.assert_not_awaited()
    msg.answer.assert_not_awaited()


async def test_allowlist_passes_listed_user() -> None:
    mw = AccessMiddleware(frozenset({42}), RateLimiter(5))
    handler = await call(mw, message(), {"event_from_user": user(42)})
    handler.assert_awaited_once()


async def test_bots_and_missing_user_ignored() -> None:
    mw = AccessMiddleware(frozenset(), RateLimiter(5))
    assert not (await call(mw, message(), {"event_from_user": user(1, is_bot=True)})).called
    assert not (await call(mw, message(), {})).called


async def test_rate_limit_warns_once() -> None:
    mw = AccessMiddleware(frozenset(), RateLimiter(1))
    data = {"event_from_user": user(1)}
    await call(mw, message(), data)
    first, second = message(), message()
    assert not (await call(mw, first, data)).called
    first.answer.assert_awaited_once_with(RATE_LIMITED_TEXT)
    assert not (await call(mw, second, data)).called
    second.answer.assert_not_awaited()
