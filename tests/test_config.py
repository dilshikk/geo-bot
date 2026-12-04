import pytest
from pydantic import ValidationError

from app.config import Settings


@pytest.fixture(autouse=True)
def base_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    for name in ("ALLOWED_USER_IDS", "LOG_LEVEL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("BOT_TOKEN", "123:abc")
    return monkeypatch


def make() -> Settings:
    return Settings(_env_file=None)  # type: ignore[call-arg]


def test_allowed_user_ids_empty_means_open() -> None:
    assert make().allowed_user_ids == frozenset()


def test_allowed_user_ids_parsed_with_spaces(base_env: pytest.MonkeyPatch) -> None:
    base_env.setenv("ALLOWED_USER_IDS", " 1, 22 ,333,")
    assert make().allowed_user_ids == frozenset({1, 22, 333})


def test_allowed_user_ids_rejects_garbage(base_env: pytest.MonkeyPatch) -> None:
    base_env.setenv("ALLOWED_USER_IDS", "1,abc")
    with pytest.raises(ValidationError):
        make()


def test_log_level_normalized(base_env: pytest.MonkeyPatch) -> None:
    base_env.setenv("LOG_LEVEL", "debug")
    assert make().log_level == "DEBUG"


def test_missing_token_fails(base_env: pytest.MonkeyPatch) -> None:
    base_env.delenv("BOT_TOKEN")
    with pytest.raises(ValidationError):
        make()


def test_token_is_hidden_in_repr() -> None:
    assert "123:abc" not in repr(make())
