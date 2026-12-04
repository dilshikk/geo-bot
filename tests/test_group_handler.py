from collections.abc import Iterator
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.types import User

from app.config import get_settings
from app.handlers.group import handle_group_text
from app.models import Point
from app.rate_limit import RateLimiter
from app.utils.formatters import NOT_FOUND_TEXT

BOT = User(id=999, is_bot=True, first_name="Geo", username="geo_bot")


@pytest.fixture(autouse=True)
def settings_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("BOT_TOKEN", "1:test")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def group_message(text: str, *, reply_to_bot: bool = False) -> MagicMock:
    msg = MagicMock()
    msg.text = text
    msg.chat.id = -100
    msg.chat.type = "supergroup"
    msg.from_user = User(id=1, is_bot=False, first_name="U")
    if reply_to_bot:
        msg.reply_to_message.from_user = BOT
    else:
        msg.reply_to_message = None
    msg.answer = AsyncMock()
    msg.reply = AsyncMock()
    msg.reply_location = AsyncMock()
    msg.answer_location = AsyncMock()
    return msg


def make_geocoder(point: Point | None = None) -> MagicMock:
    geocoder = MagicMock()
    geocoder.geocode = AsyncMock(return_value=point)
    return geocoder


async def run(
    msg: MagicMock,
    geocoder: MagicMock | None = None,
    *,
    chat_limiter: RateLimiter | None = None,
) -> MagicMock:
    geocoder = geocoder or make_geocoder()
    await handle_group_text(
        msg,
        bot_user=BOT,
        fetcher=AsyncMock(),
        geocoder=geocoder,
        user_limiter=RateLimiter(100),
        chat_limiter=chat_limiter or RateLimiter(100),
    )
    return geocoder


def assert_silent(msg: MagicMock) -> None:
    msg.reply.assert_not_awaited()
    msg.answer.assert_not_awaited()
    msg.reply_location.assert_not_awaited()
    msg.answer_location.assert_not_awaited()


async def test_chatter_is_ignored_without_geocoding() -> None:
    msg = group_message("всем привет, встречаемся у Чорсу")
    geocoder = await run(msg)
    assert_silent(msg)
    geocoder.geocode.assert_not_awaited()


async def test_coords_get_point_as_reply() -> None:
    msg = group_message("41.311081, 69.240562")
    await run(msg)
    msg.reply_location.assert_awaited_once()
    kwargs = msg.reply_location.await_args.kwargs
    assert (kwargs["latitude"], kwargs["longitude"]) == pytest.approx((41.311081, 69.240562))
    assert kwargs["reply_markup"] is not None


async def test_mention_geocodes_address() -> None:
    msg = group_message("@geo_bot Ташкент, Чорсу")
    geocoder = await run(msg, make_geocoder(Point(lat=41.3263, lon=69.2355)))
    geocoder.geocode.assert_awaited_once_with("Ташкент, Чорсу")
    msg.reply_location.assert_awaited_once()


async def test_addressed_not_found_replies() -> None:
    msg = group_message("@geo_bot ???")
    await run(msg)
    msg.reply.assert_awaited_once()
    assert msg.reply.await_args.args[0] == NOT_FOUND_TEXT


async def test_reply_to_bot_is_addressed() -> None:
    msg = group_message("Чорсу базар", reply_to_bot=True)
    geocoder = await run(msg, make_geocoder(Point(lat=41.3263, lon=69.2355)))
    geocoder.geocode.assert_awaited_once()
    msg.reply_location.assert_awaited_once()


async def test_chat_limit_is_silent() -> None:
    limiter = RateLimiter(1)
    first, second = group_message("41.31, 69.24"), group_message("41.31, 69.24")
    await run(first, chat_limiter=limiter)
    await run(second, chat_limiter=limiter)
    first.reply_location.assert_awaited_once()
    assert_silent(second)
