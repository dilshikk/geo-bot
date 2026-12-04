import pytest

from app.groups import GroupRequest, is_group_chat, parse_group_message

BOT_ID = 999


def parse(text: str, *, reply_to: int | None = None, username: str | None = "geo_bot"):
    return parse_group_message(
        text, bot_username=username, bot_id=BOT_ID, reply_to_user_id=reply_to
    )


@pytest.mark.parametrize(
    "text",
    [
        "всем привет, встречаемся у Чорсу",
        "Ташкент, проспект Амира Темура, 107Б",
        "смотрите https://youtube.com/watch?v=1",
        "пишите на mail@geo_bot.com",
        "@geo_botik Чорсу",
    ],
)
def test_ordinary_chatter_is_ignored(text: str) -> None:
    assert parse(text) is None


def test_coords_are_handled_silently() -> None:
    assert parse("41.311081, 69.240562") == GroupRequest("41.311081, 69.240562", False)


def test_map_link_inside_text_is_handled() -> None:
    request = parse("вот место https://maps.app.goo.gl/abc до встречи")
    assert request is not None
    assert not request.addressed


def test_mention_is_stripped_and_addressed() -> None:
    assert parse("@Geo_Bot  Ташкент, Чорсу") == GroupRequest("Ташкент, Чорсу", True)


def test_mention_in_the_middle() -> None:
    assert parse("где это @geo_bot Чорсу?") == GroupRequest("где это Чорсу?", True)


def test_bare_mention_gives_empty_text() -> None:
    assert parse("@geo_bot") == GroupRequest("", True)


def test_reply_to_bot_is_addressed() -> None:
    assert parse("Чорсу", reply_to=BOT_ID) == GroupRequest("Чорсу", True)


def test_reply_to_someone_else_is_not_addressed() -> None:
    assert parse("Чорсу", reply_to=1) is None


def test_without_username_only_reply_works() -> None:
    assert parse("@geo_bot Чорсу", username=None) is None
    assert parse("Чорсу", reply_to=BOT_ID, username=None) == GroupRequest("Чорсу", True)


@pytest.mark.parametrize(
    ("chat_type", "expected"),
    [("group", True), ("supergroup", True), ("private", False), ("channel", False)],
)
def test_is_group_chat(chat_type: str, expected: bool) -> None:
    assert is_group_chat(chat_type) is expected
