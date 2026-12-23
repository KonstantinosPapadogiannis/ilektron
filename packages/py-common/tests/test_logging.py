import io
import json
import logging

from pydantic import SecretStr

from ilektron_common.logging import JsonFormatter, RedactingFilter, truncate_ip
from ilektron_common.settings import Settings


def _capture(secrets: list[str]) -> tuple[logging.Logger, io.StringIO]:
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    handler.addFilter(RedactingFilter(secrets))
    logger = logging.getLogger(f"test.{id(stream)}")
    logger.handlers[:] = [handler]
    logger.propagate = False
    logger.setLevel(logging.INFO)
    return logger, stream


def test_configured_secret_never_reaches_the_log() -> None:
    settings = Settings(anthropic_api_key=SecretStr("sk-ant-api03-not-a-real-key-123456"))
    logger, stream = _capture(settings.secret_values())

    logger.info("calling anthropic with %s", settings.anthropic_api_key.get_secret_value())  # type: ignore[union-attr]

    line = json.loads(stream.getvalue())
    assert "not-a-real-key" not in line["msg"]
    assert "[REDACTED]" in line["msg"]


def test_configured_ratelimit_key_never_reaches_the_log() -> None:
    # No recognisable shape, unlike an Anthropic key: only secret_values() can catch it.
    settings = Settings(ratelimit_key=SecretStr("plain-words-as-a-rate-limit-key"), _env_file=None)  # type: ignore[call-arg]
    logger, stream = _capture(settings.secret_values())

    logger.info("hashing clients with %s", settings.ratelimit_key.get_secret_value())  # type: ignore[union-attr]

    assert "plain-words" not in stream.getvalue()


def test_key_shapes_are_redacted_even_when_unknown() -> None:
    logger, stream = _capture([])

    logger.info("header Authorization: Bearer abc.def-ghi and sk-ant-zzzzzzzzzzzzzz")
    logger.info("dsn postgresql+asyncpg://ilektron:hunter22@db:5432/ilektron")

    out = stream.getvalue()
    assert "abc.def-ghi" not in out
    assert "sk-ant-zzzz" not in out
    assert "hunter22" not in out
    assert "@db:5432" in out


def test_secrets_in_exceptions_are_redacted() -> None:
    logger, stream = _capture(["topsecretvalue"])
    try:
        raise RuntimeError("failed with topsecretvalue")
    except RuntimeError:
        logger.exception("boom")

    assert "topsecretvalue" not in stream.getvalue()


def test_settings_repr_hides_secrets() -> None:
    settings = Settings(postgres_password=SecretStr("pw-should-hide"))
    assert "pw-should-hide" not in repr(settings)


def test_truncate_ip() -> None:
    assert truncate_ip("192.168.17.42") == "192.168.17.0"
    assert truncate_ip("2a02:587:1234:5678::1") == "2a02:587:1234::"
    assert truncate_ip("not-an-ip") is None
    assert truncate_ip(None) is None
