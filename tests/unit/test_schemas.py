import pytest
from pydantic import ValidationError

from app.schemas import LinkCreate
from app.shortcodes import generate_short_code


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/path",
        "http://example.com",
    ],
)
def test_link_create_accepts_http_urls(url: str) -> None:
    assert LinkCreate(target_url=url).target_url.startswith(("http://", "https://"))


@pytest.mark.parametrize(
    "url", ["ftp://example.com", "javascript:alert(1)", "not a URL"]
)
def test_link_create_rejects_non_http_urls(url: str) -> None:
    with pytest.raises(ValidationError):
        LinkCreate(target_url=url)


def test_short_code_is_seven_alphanumeric_characters() -> None:
    short_code = generate_short_code()

    assert len(short_code) == 7
    assert short_code.isalnum()
