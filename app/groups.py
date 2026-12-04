"""Работа в группах: когда бот должен реагировать на сообщение.

В группе бот не отвечает на обычную переписку. Он реагирует только если:

- в сообщении ссылка на поддерживаемый сервис карт или само сообщение — координаты
  (молча: при неудаче ничего не пишет);
- бота упомянули (``@bot адрес``) или ответили на его сообщение — тогда
  ищется и текстовый адрес, а ошибки показываются.

Модуль без зависимостей от aiogram, чтобы его было легко тестировать.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.parsers.coords import parse_coords
from app.parsers.links import detect_provider, find_link

GROUP_CHAT_TYPES = frozenset({"group", "supergroup"})


@dataclass(frozen=True, slots=True)
class GroupRequest:
    """Текст для обработки (без упоминания бота) и было ли обращение к боту."""

    text: str
    addressed: bool


def is_group_chat(chat_type: str) -> bool:
    return chat_type in GROUP_CHAT_TYPES


def parse_group_message(
    text: str,
    *,
    bot_username: str | None,
    bot_id: int,
    reply_to_user_id: int | None,
) -> GroupRequest | None:
    """Что обработать в групповом сообщении или ``None``, если бот должен промолчать."""
    addressed = reply_to_user_id == bot_id
    cleaned = text
    if bot_username:
        # (?<!\w) и \b: «mail@geo_bot.com» и «@geo_botik» — не упоминание.
        mention = re.compile(rf"(?<!\w)@{re.escape(bot_username)}\b", re.IGNORECASE)
        cleaned, count = mention.subn(" ", text)
        addressed = addressed or count > 0
    cleaned = " ".join(cleaned.split())

    if addressed:
        return GroupRequest(text=cleaned, addressed=True)
    if parse_coords(cleaned) is not None:
        return GroupRequest(text=cleaned, addressed=False)
    url = find_link(cleaned)
    # Чужие ссылки (YouTube и т.п.) в группе обычны — на них не реагируем.
    if url is not None and detect_provider(url) is not None:
        return GroupRequest(text=cleaned, addressed=False)
    return None
