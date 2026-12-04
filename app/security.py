"""Middleware доступа: allowlist по user_id и rate limit в памяти."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import Chat, Message, TelegramObject, User

from app.groups import is_group_chat
from app.rate_limit import Decision, RateLimiter
from app.utils.formatters import RATE_LIMITED_TEXT

logger = logging.getLogger(__name__)

Handler = Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]]


class AccessMiddleware(BaseMiddleware):
    """Подключается как outer-middleware, чтобы отсекать запросы до фильтров."""

    def __init__(self, allowed_user_ids: frozenset[int], limiter: RateLimiter) -> None:
        self._allowed = allowed_user_ids
        self._limiter = limiter

    async def __call__(
        self,
        handler: Handler,
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if not isinstance(user, User) or user.is_bot:
            return None  # каналы, анонимные админы, боты — не обслуживаем

        if self._allowed and user.id not in self._allowed:
            # Молча: не подтверждаем постороннему, что бот работает.
            logger.info("Доступ запрещён для user_id=%s", user.id)
            return None

        chat = data.get("event_chat")
        if isinstance(chat, Chat) and is_group_chat(chat.type):
            # В группе лимит считает app/handlers/group.py и только для сообщений,
            # на которые бот отвечает: иначе обычная переписка тратила бы лимит,
            # а бот писал бы в чат «слишком много запросов».
            return await handler(event, data)

        decision = self._limiter.check(user.id)
        if decision is Decision.ALLOWED:
            return await handler(event, data)

        if decision is Decision.LIMITED_NOTIFY and isinstance(event, Message):
            logger.info("Rate limit для user_id=%s", user.id)
            await event.answer(RATE_LIMITED_TEXT)
        return None
