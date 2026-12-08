"""Focused tests. None of them calls the real API."""
from types import SimpleNamespace

import httpx
import pytest
from openai import APIConnectionError, AuthenticationError
from pydantic import ValidationError

import product_generator_refactored as pg

REQUEST = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
GOOD_JSON = (
    '{"product_name": "Blue Shirt", "description": "A comfortable blue cotton shirt.", '
    '"category": "Clothing", "keywords": ["shirt", "blue", "cotton"]}'
)


# ---- fakes for the API edge --------------------------------------------------
class FakeCompletions:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = 0

    def create(self, **kwargs):
        self.calls += 1
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def fake_client(outcomes):
    return SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions(outcomes)))


def fake_response(text):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])


# ---- parse_listing_json ----------------------------------------------------------
def test_parse_plain_json():
    assert pg.parse_listing_json(GOOD_JSON)["category"] == "Clothing"


def test_parse_json_inside_code_fence():
    assert pg.parse_listing_json(f"```json\n{GOOD_JSON}\n```")["product_name"] == "Blue Shirt"


def test_parse_invalid_json_shows_location(capsys):
    with pytest.raises(Exception):
        pg.parse_listing_json('{"product_name": "Shirt",}')
    out = capsys.readouterr().out
    assert "ERROR in parse_listing_json(): JSONDecodeError" in out
    assert "line 1, column" in out


def test_parse_json_that_is_not_an_object():
    with pytest.raises(ValueError):
        pg.parse_listing_json("[1, 2, 3]")


# ---- validate_listing -------------------------------------------------------------
def test_validate_good_listing():
    listing = pg.validate_listing(pg.parse_listing_json(GOOD_JSON), "a.jpg")
    assert listing.keywords == ["shirt", "blue", "cotton"]


def test_validate_names_the_invalid_fields(capsys):
    bad = {"product_name": " ", "description": "short", "category": "Clothing", "keywords": []}
    with pytest.raises(ValidationError):
        pg.validate_listing(bad, "bad.jpg")
    out = capsys.readouterr().out
    assert "ERROR in validate_listing(): ValidationError" in out
    assert "bad.jpg" in out and "product_name" in out and "keywords" in out


# ---- encode_image / find_images ---------------------------------------------------
def test_encode_image_missing_file_shows_path_and_cwd(capsys):
    with pytest.raises(FileNotFoundError):
        pg.encode_image("does_not_exist.jpg")
    out = capsys.readouterr().out
    assert "ERROR in encode_image(): FileNotFoundError" in out
    assert "does_not_exist.jpg" in out and "current directory" in out


def test_encode_image_rejects_unknown_type(tmp_path):
    f = tmp_path / "notes.txt"
    f.write_text("hi")
    with pytest.raises(ValueError):
        pg.encode_image(f)


def test_encode_image_works(tmp_path):
    f = tmp_path / "x.jpg"
    f.write_bytes(b"abc")
    encoded, mime = pg.encode_image(f)
    assert encoded == "YWJj" and mime == "image/jpeg"


def test_find_images_missing_folder(capsys):
    with pytest.raises(FileNotFoundError):
        pg.find_images("no_such_folder")
    assert "ERROR in find_images(): FileNotFoundError" in capsys.readouterr().out


# ---- call_vision_api (retry logic, no network) -------------------------------------
def test_retry_then_success(monkeypatch):
    monkeypatch.setattr(pg.time, "sleep", lambda s: None)
    client = fake_client([APIConnectionError(request=REQUEST), fake_response(GOOD_JSON)])
    text = pg.call_vision_api(client, "p", "abc", "image/jpeg", max_retries=3)
    assert text == GOOD_JSON
    assert client.chat.completions.calls == 2


def test_gives_up_after_max_retries(monkeypatch, capsys):
    monkeypatch.setattr(pg.time, "sleep", lambda s: None)
    client = fake_client([APIConnectionError(request=REQUEST)] * 3)
    with pytest.raises(APIConnectionError):
        pg.call_vision_api(client, "p", "abc", "image/jpeg", max_retries=3)
    assert client.chat.completions.calls == 3
    assert "ERROR in call_vision_api(): APIConnectionError" in capsys.readouterr().out


def test_auth_error_is_not_retried(monkeypatch, capsys):
    monkeypatch.setattr(pg.time, "sleep", lambda s: None)
    err = AuthenticationError("bad key", response=httpx.Response(401, request=REQUEST), body=None)
    client = fake_client([err, fake_response(GOOD_JSON)])
    with pytest.raises(AuthenticationError):
        pg.call_vision_api(client, "p", "abc", "image/jpeg", max_retries=3)
    assert client.chat.completions.calls == 1
    assert "HTTP status 401" in capsys.readouterr().out


# ---- process_images ------------------------------------------------------------------
def test_one_bad_image_does_not_stop_the_run(monkeypatch):
    listing = pg.Listing(**pg.parse_listing_json(GOOD_JSON))

    def fake_generate(client, path):
        if path.name == "bad.jpg":
            raise ValueError("boom")
        return listing

    monkeypatch.setattr(pg, "generate_listing", fake_generate)
    results, failures = pg.process_images(None, ["ok1.jpg", "bad.jpg", "ok2.jpg"], delay=0)
    assert [r["image"] for r in results] == ["ok1.jpg", "ok2.jpg"]
    assert failures[0]["image"] == "bad.jpg" and failures[0]["error_type"] == "ValueError"


def test_auth_error_stops_the_whole_run(monkeypatch):
    err = AuthenticationError("bad key", response=httpx.Response(401, request=REQUEST), body=None)

    def fake_generate(client, path):
        raise err

    monkeypatch.setattr(pg, "generate_listing", fake_generate)
    with pytest.raises(AuthenticationError):
        pg.process_images(None, ["a.jpg", "b.jpg"], delay=0)


# ---- format_error ----------------------------------------------------------------------
def test_format_error_has_what_where_why():
    try:
        {}["x"]
    except KeyError as error:
        text = pg.format_error("demo_function", error, context="the demo", suggestion="do X")
    assert "ERROR in demo_function(): KeyError" in text
    assert "Location: the demo" in text and "Raised at:" in text and "Suggestion: do X" in text
