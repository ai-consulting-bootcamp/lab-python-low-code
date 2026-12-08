"""Offline tests for product_generator_refactored.py (fake API client, temporary files, no cost).

Run from this folder:  python -m pytest test_product_generator.py -v
"""
from pathlib import Path

import pytest
from openai import APIConnectionError, APIError, APITimeoutError

from product_generator_refactored import (
    ApiCallFailed,
    ApiReply,
    DESCRIPTION_MAX_WORDS,
    DESCRIPTION_MIN_WORDS,
    FEATURES_MAX,
    FEATURES_MIN,
    KEYWORDS_MAX,
    KEYWORDS_MIN,
    MODEL,
    OpenAIWrapper,
    Product,
    RAW_ANSWER_MAX_CHARS,
    RETRY_WORD_TARGET,
    TITLE_MAX_CHARS,
    check_listing,
    create_product_listing_prompt,
    describe_parse_error,
    encode_image_to_base64,
    format_error,
    format_output,
    generate_checked,
    generate_listing,
    hide_home,
    load_and_validate_products,
    load_json_file,
    main,
    parse_api_response,
    process_products,
    save_results,
    setup_logging,
    validate_product_data,
)


@pytest.fixture(autouse=True)
def run_in_lab_folder(monkeypatch):
    """The tests read products.json / malformed.json next to this file."""
    monkeypatch.chdir(Path(__file__).parent)


# quick independent tests of each helper
import io
from contextlib import redirect_stdout


def test_format_error_has_function_product_and_line():
    try:
        1 / 0
    except ZeroDivisionError as e:
        msg = format_error("demo", "ZeroDivisionError", "test", str(e), "none", product_id=42, exc=e)
    assert "ERROR in demo(): ZeroDivisionError" in msg
    assert "Product ID: 42" in msg
    assert "Raised in: test_format_error_has_function_product_and_line(), line" in msg


def test_validate_product_data_reports_fields():
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        assert validate_product_data({"id": 7, "name": "", "category": "x"}) is None
    out = buffer.getvalue()
    assert "Product ID: 7" in out and "name" in out and "image_path" in out
    assert validate_product_data({"id": 1, "name": "a", "category": "b", "image_path": "c"}) is not None


# ---- tests for the remaining helpers ----
import base64
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from pydantic import ValidationError

VALID_LISTING = {
    "title": "Navy Blue Shirt",
    "description": "word " * 150,
    "features": ["a", "b", "c", "d", "e"],
    "keywords": "shirt, navy, men",
}


def expect_error(error_type, func, *args, **kwargs):
    """Run func and return the raised error; fail if the expected error type is not raised."""
    try:
        func(*args, **kwargs)
    except error_type as e:
        return e
    raise AssertionError(f"expected {error_type.__name__}, nothing was raised")


def test_encode_image_to_base64_roundtrip():
    content = b"\xff\xd8\xff fake image bytes"
    with TemporaryDirectory() as folder:
        path = Path(folder) / "tiny.jpg"
        path.write_bytes(content)
        assert base64.b64decode(encode_image_to_base64(path)) == content


def test_encode_image_to_base64_missing_file_names_the_path():
    error = expect_error(FileNotFoundError, encode_image_to_base64, "product_images/does_not_exist.jpg")
    assert "does_not_exist.jpg" in str(error)


def test_parse_api_response_plain_and_fenced():
    raw = json.dumps(VALID_LISTING)
    assert parse_api_response(raw)["title"] == "Navy Blue Shirt"
    assert parse_api_response(f"```json\n{raw}\n```")["title"] == "Navy Blue Shirt"
    assert parse_api_response(f"```\n{raw}\n```")["title"] == "Navy Blue Shirt"


def test_parse_api_response_rejects_bad_input():
    expect_error(json.JSONDecodeError, parse_api_response, "this is not json")
    missing_key = {k: v for k, v in VALID_LISTING.items() if k != "keywords"}
    expect_error(ValidationError, parse_api_response, json.dumps(missing_key))


def test_create_product_listing_prompt_contents():
    prompt = create_product_listing_prompt("Turtle Check Shirt", "Topwear")
    assert "Turtle Check Shirt" in prompt and "Topwear" in prompt
    assert "Additional guidance" not in prompt
    for limit in (TITLE_MAX_CHARS, DESCRIPTION_MIN_WORDS, DESCRIPTION_MAX_WORDS, FEATURES_MIN,
                  FEATURES_MAX, KEYWORDS_MIN, KEYWORDS_MAX):
        assert str(limit) in prompt
    with_extra = create_product_listing_prompt("Shirt", "Topwear", additional_info="Be brief")
    assert "Additional guidance: Be brief" in with_extra


def test_format_output_combines_product_and_listing():
    product = Product(id=5, name="Shirt", category="Topwear", image_path="x.jpg")
    out = format_output(product, VALID_LISTING)
    assert out["id"] == 5 and out["name"] == "Shirt"
    assert set(out) == {"id", "name", "title", "description", "features", "keywords"}


# ---- step 5: tests for load_json_file and describe_parse_error ----
def test_load_json_file_missing_file_shows_function_path_and_folder():
    error = expect_error(FileNotFoundError, load_json_file, "missing.json")
    message = str(error)
    assert "ERROR in load_json_file(): FileNotFoundError" in message
    assert "missing.json" in message and "current folder" in message and "Suggestion:" in message
    assert str(Path.home()).lower() not in message.lower()  # the user name must not appear in error messages


def test_hide_home_replaces_the_home_folder_whatever_the_drive_letter_case():
    import os
    assert hide_home(Path.home() / "work" / "lab") == str(Path("~") / "work" / "lab")
    assert hide_home(Path("elsewhere") / "lab") == str(Path("elsewhere") / "lab")  # not under home: unchanged
    if os.name == "nt":  # VS Code reports the folder as c:\..., Windows reports the home as C:\...
        lowercase_home = Path(str(Path.home()).lower()) / "work"
        assert hide_home(lowercase_home) == str(Path("~") / "work")


def test_load_json_file_malformed_file_shows_line_column_and_the_line():
    error = expect_error(json.JSONDecodeError, load_json_file, "malformed.json")
    message = str(error)
    assert "ERROR in load_json_file(): JSONDecodeError" in message
    assert "Raised in: load_json_file(), line" in message  # my code, not json/decoder.py
    assert "malformed.json" in message and f"line {error.lineno}" in message and f"column {error.colno}" in message
    assert '"price": 10.0,' in message  # the line where the decoder gave up
    assert "(char" not in message  # no duplicate position text after our suggestion
    assert error.lineno == 7 and "Expecting ',' delimiter" in message


def test_load_json_file_empty_file_does_not_crash_the_error_report():
    with TemporaryDirectory() as folder:
        path = Path(folder) / "empty.json"
        path.write_text("", encoding="utf-8")
        error = expect_error(json.JSONDecodeError, load_json_file, path)
    assert "ERROR in load_json_file(): JSONDecodeError" in str(error)


def test_load_json_file_rejects_a_top_level_number():
    with TemporaryDirectory() as folder:
        path = Path(folder) / "number.json"
        path.write_text("5", encoding="utf-8")
        error = expect_error(ValueError, load_json_file, path)
    assert "ERROR in load_json_file(): ValueError" in str(error) and "int" in str(error)


def test_describe_parse_error_for_json_and_for_structure():
    try:
        json.loads("not json")
    except json.JSONDecodeError as e:
        assert describe_parse_error(e) == "not valid JSON (line 1, column 1: Expecting value)"
    try:
        parse_api_response(json.dumps({"title": "T"}))
    except ValidationError as e:
        text = describe_parse_error(e)
        assert "wrong structure" in text and "description" in text and "features" in text and "keywords" in text


# tests for load_and_validate_products (temporary files, no API)
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

GOOD = {"id": 1, "name": "Shirt", "category": "Topwear", "image_path": "a.jpg"}
GOOD2 = {"id": 2, "name": "Watch", "category": "Watches", "image_path": "b.jpg"}
BAD = {"id": 3, "name": "", "category": "Bags"}


def run_loader(content):
    """Write content as JSON to a temp file, run the loader, return (products, printed text)."""
    with TemporaryDirectory() as folder:
        path = Path(folder) / "products_test.json"
        path.write_text(json.dumps(content), encoding="utf-8")
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            products = load_and_validate_products(path)
        return products, buffer.getvalue()


def test_loader_accepts_object_and_plain_list():
    for content in ({"products": [GOOD, GOOD2]}, [GOOD, GOOD2]):
        products, out = run_loader(content)
        assert [p.id for p in products] == [1, 2]
        assert "Validated 2 of 2 products" in out


def test_loader_skips_and_reports_invalid_products():
    products, out = run_loader({"products": [GOOD, BAD, GOOD2]})
    assert [p.id for p in products] == [1, 2]
    assert "products_test.json, item 2" in out and "Product ID: 3" in out
    assert "Validated 2 of 3 products" in out


def test_loader_reports_item_that_is_not_an_object():
    products, out = run_loader({"products": [GOOD, "just a string"]})
    assert len(products) == 1
    assert "TypeError" in out and "item 2" in out and "str" in out


def test_loader_rejects_wrong_structure():
    with TemporaryDirectory() as folder:
        path = Path(folder) / "wrong.json"
        path.write_text(json.dumps({"products": "not a list"}), encoding="utf-8")
        error = expect_error(ValueError, load_and_validate_products, path)
    assert "ERROR in load_and_validate_products(): ValueError" in str(error)


def test_loader_missing_file_names_the_function_and_path():
    error = expect_error(FileNotFoundError, load_and_validate_products, "no_such_file.json")
    assert "ERROR in load_json_file(): FileNotFoundError" in str(error) and "no_such_file.json" in str(error)


# tests for generate_listing with a fake client (no API call, no cost)
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace


class FakeClient:
    """Looks like the OpenAI client, but only records the request and returns a fixed reply."""

    def __init__(self, text='{"title": "T"}', tokens=123):
        self.calls = []
        self.responses = SimpleNamespace(create=self._create)
        self._reply = SimpleNamespace(output_text=text, usage=SimpleNamespace(total_tokens=tokens))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        return self._reply


def make_product(folder, image_name="shirt.jpg"):
    image = Path(folder) / image_name
    image.write_bytes(b"\xff\xd8\xff fake image")
    return Product(id=1, name="Turtle Check Shirt", category="Topwear", image_path=str(image))


def test_generate_listing_sends_prompt_image_and_model():
    client = FakeClient(text="the answer", tokens=99)
    with TemporaryDirectory() as folder:
        reply = generate_listing(make_product(folder), client)
    assert reply == ApiReply(text="the answer", total_tokens=99)
    request = client.calls[0]
    assert request["model"] == MODEL
    parts = request["input"][0]["content"]
    assert "Turtle Check Shirt" in parts[0]["text"] and "Topwear" in parts[0]["text"]
    assert parts[1]["image_url"].startswith("data:image/jpeg;base64,")


def test_generate_listing_passes_extra_guidance():
    client = FakeClient()
    with TemporaryDirectory() as folder:
        generate_listing(make_product(folder), client, extra="Write 180 words")
    assert "Additional guidance: Write 180 words" in client.calls[0]["input"][0]["content"][0]["text"]


def test_generate_listing_missing_image_fails_before_the_api_call():
    client = FakeClient()
    product = Product(id=2, name="Shirt", category="Topwear", image_path="product_images/does_not_exist.jpg")
    expect_error(FileNotFoundError, generate_listing, product, client)
    assert client.calls == []  # nothing was sent, so nothing was charged


# tests for check_listing (pure function, no API)
def make_listing(**changes):
    """A listing that passes every rule; change one field to break one rule."""
    listing = {
        "title": "x" * TITLE_MAX_CHARS,
        "description": " ".join(["word"] * DESCRIPTION_MIN_WORDS),
        "features": ["feature"] * FEATURES_MIN,
        "keywords": ", ".join(f"kw{i}" for i in range(KEYWORDS_MIN)),
    }
    listing.update(changes)
    return listing


def test_check_listing_passes_a_valid_listing_at_the_lower_limits():
    assert check_listing(make_listing()) == []


def test_check_listing_passes_at_the_upper_limits():
    upper = make_listing(
        description=" ".join(["word"] * DESCRIPTION_MAX_WORDS),
        features=["feature"] * FEATURES_MAX,
        keywords=", ".join(f"kw{i}" for i in range(KEYWORDS_MAX)),
    )
    assert check_listing(upper) == []


def test_check_listing_reports_each_broken_rule_with_numbers():
    too_long = check_listing(make_listing(title="x" * (TITLE_MAX_CHARS + 1)))
    assert too_long == [f"title has {TITLE_MAX_CHARS + 1} characters (max {TITLE_MAX_CHARS})"]

    short_description = check_listing(make_listing(description=" ".join(["word"] * (DESCRIPTION_MIN_WORDS - 1))))
    assert len(short_description) == 1 and f"{DESCRIPTION_MIN_WORDS - 1} words" in short_description[0]

    long_description = check_listing(make_listing(description=" ".join(["word"] * (DESCRIPTION_MAX_WORDS + 1))))
    assert len(long_description) == 1 and "description" in long_description[0]

    few_features = check_listing(make_listing(features=["a"] * (FEATURES_MIN - 1)))
    assert few_features == [f"{FEATURES_MIN - 1} features (need {FEATURES_MIN}-{FEATURES_MAX})"]

    many_keywords = check_listing(make_listing(keywords=", ".join(f"k{i}" for i in range(KEYWORDS_MAX + 1))))
    assert len(many_keywords) == 1 and f"{KEYWORDS_MAX + 1} keywords" in many_keywords[0]


def test_check_listing_ignores_empty_keyword_pieces():
    padded = ", ".join(f"kw{i}" for i in range(KEYWORDS_MIN - 1)) + ",, ,"  # one short, plus empty pieces
    assert len(check_listing(make_listing(keywords=padded))) == 1


def test_check_listing_reports_several_problems_at_once():
    bad = make_listing(title="x" * 100, features=[], keywords="")
    assert len(check_listing(bad)) == 3


# tests for generate_checked with a fake client that returns prepared answers (no API, no cost)
import json
from types import SimpleNamespace


class SequenceClient:
    """Fake OpenAI client: returns the prepared answers one by one and records every request."""

    def __init__(self, answers, tokens_each=100):
        self.calls = []
        self._answers = list(answers)
        self._tokens = tokens_each
        self.responses = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        text = self._answers[len(self.calls) - 1]
        return SimpleNamespace(output_text=text, usage=SimpleNamespace(total_tokens=self._tokens))


GOOD_ANSWER = json.dumps(make_listing())
SHORT_ANSWER = json.dumps(make_listing(description=" ".join(["word"] * 100)))


def prompt_of(call):
    return call["input"][0]["content"][0]["text"]


def run_checked(answers, **kwargs):
    client = SequenceClient(answers)
    with TemporaryDirectory() as folder:
        result = generate_checked(make_product(folder), client, **kwargs)
    return result, client


def test_generate_checked_passes_on_the_first_attempt():
    result, client = run_checked([GOOD_ANSWER])
    assert result.passed and result.attempts == 1 and result.total_tokens == 100
    assert len(client.calls) == 1 and "previous answer" not in prompt_of(client.calls[0])


def test_generate_checked_retries_with_the_problems_in_the_prompt():
    result, client = run_checked([SHORT_ANSWER, GOOD_ANSWER])
    assert result.passed and result.attempts == 2 and result.total_tokens == 200
    retry_prompt = prompt_of(client.calls[1])
    assert "description has 100 words" in retry_prompt and str(RETRY_WORD_TARGET) in retry_prompt


def test_generate_checked_failure_is_explicit_when_attempts_run_out():
    result, client = run_checked([SHORT_ANSWER, SHORT_ANSWER])
    assert not result.passed and result.attempts == 2 and len(client.calls) == 2
    assert result.listing is not None and "description has 100 words" in result.problems[0]


def test_generate_checked_retries_when_the_answer_cannot_be_parsed():
    result, client = run_checked(["this is not json", GOOD_ANSWER])
    assert result.passed and result.attempts == 2 and result.total_tokens == 200
    assert "could not be parsed" in prompt_of(client.calls[1])


def test_generate_checked_unparsable_last_answer_is_a_failure():
    result, _ = run_checked(["not json", "still not json"])
    assert not result.passed and result.listing is None
    assert "not valid JSON" in result.problems[0] and "line 1, column 1" in result.problems[0]
    assert result.last_answer == "still not json"


def test_generate_checked_names_the_missing_field_when_the_structure_is_wrong():
    no_keywords = json.dumps({k: v for k, v in make_listing().items() if k != "keywords"})
    result, _ = run_checked([no_keywords, no_keywords])
    assert not result.passed and "wrong structure" in result.problems[0] and "keywords" in result.problems[0]


def test_generate_checked_rejects_zero_attempts():
    expect_error(ValueError, run_checked, [GOOD_ANSWER], max_attempts=0)


# tests for process_products and save_results (fake client, temporary files, no API, no cost)
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace


class ScriptedClient(SequenceClient):
    """Like SequenceClient, but an answer that is an Exception is raised instead of returned."""

    def _create(self, **kwargs):
        answer = self._answers[len(self.calls)]
        if isinstance(answer, Exception):
            self.calls.append(kwargs)
            raise answer
        return super()._create(**kwargs)


def make_products(folder, count, bad_image_at=None):
    image = Path(folder) / "shirt.jpg"
    image.write_bytes(b"\xff\xd8\xff fake image")
    return [
        Product(id=i, name=f"Product {i}", category="Topwear",
                image_path="missing/nope.jpg" if i == bad_image_at else str(image))
        for i in range(1, count + 1)
    ]


def run_batch(answers, count=2, bad_image_at=None, **kwargs):
    client = ScriptedClient(answers)
    with TemporaryDirectory() as folder:
        batch = process_products(make_products(folder, count, bad_image_at), client, **kwargs)
    return batch, client


def test_process_products_all_pass():
    batch, client = run_batch([GOOD_ANSWER, GOOD_ANSWER])
    assert [r["id"] for r in batch.results] == [1, 2] and batch.failures == []
    assert batch.total_tokens == 200 and len(client.calls) == 2


def test_process_products_missing_image_is_recorded_and_the_batch_continues():
    batch, client = run_batch([GOOD_ANSWER, GOOD_ANSWER], count=3, bad_image_at=2)
    assert [r["id"] for r in batch.results] == [1, 3]
    failure = batch.failures[0]
    assert failure["kind"] == "exception" and failure["product_id"] == 2
    assert "ERROR in process_products(): FileNotFoundError" in failure["error"]
    assert "Raised in: encode_image_to_base64(), line" in failure["error"]
    assert "FileNotFoundError" in failure["traceback"] and "encode_image_to_base64" in failure["traceback"]
    assert len(client.calls) == 2  # the bad product was never sent to the API


def test_process_products_api_error_is_recorded_with_a_specific_hint():
    fake_request = SimpleNamespace(method="POST", url="https://example.com/v1/responses", headers={})  # the library only reads these
    timeout = APITimeoutError(request=fake_request)
    batch, _ = run_batch([timeout, GOOD_ANSWER])
    assert [r["id"] for r in batch.results] == [2]
    failure = batch.failures[0]
    assert "APITimeoutError" in failure["error"] and "timed out" in failure["error"]
    assert "Raised in:" in failure["error"]  # with a fake client the raising line is in the fake; with the real library it is in generate_listing


def test_process_products_rules_not_met_keeps_the_last_listing():
    batch, _ = run_batch([SHORT_ANSWER, SHORT_ANSWER], count=1)
    assert batch.results == [] and batch.total_tokens == 200
    failure = batch.failures[0]
    assert failure["kind"] == "rules_not_met" and failure["listing"] is not None
    assert "description has 100 words" in failure["problems"][0]
    assert failure["raw_answer"] == SHORT_ANSWER[:RAW_ANSWER_MAX_CHARS]


def test_process_products_does_not_hide_bugs():
    expect_error(ValueError, run_batch, [ValueError("a bug, not an expected failure")], count=1)


def test_save_results_round_trip_keeps_unicode():
    with TemporaryDirectory() as folder:
        path = Path(folder) / "out.json"
        save_results([{"id": 1, "title": "Café – ñandú"}], path)
        assert load_json_file(path) == [{"id": 1, "title": "Café – ñandú"}]


def test_save_results_bad_value_writes_nothing():
    with TemporaryDirectory() as folder:
        path = Path(folder) / "out.json"
        error = expect_error(TypeError, save_results, [{"id": {1, 2}}], path)
        assert "ERROR in save_results(): TypeError" in str(error) and not path.exists()


def test_save_results_bad_path_names_the_function_and_path():
    error = expect_error(OSError, save_results, [], "no_such_folder/out.json")
    assert "ERROR in save_results()" in str(error) and "no_such_folder" in str(error)


# tests for OpenAIWrapper (fake client that fails on purpose, no real waiting, no API, no cost)
class FlakyClient:
    """Raises the given errors one by one, then answers like FakeClient."""

    def __init__(self, errors, text="the answer"):
        self.errors = list(errors)
        self.attempts = 0
        self.responses = SimpleNamespace(create=self._create)
        self._ok = FakeClient(text=text)

    def _create(self, **kwargs):
        self.attempts += 1
        if self.errors:
            raise self.errors.pop(0)
        return self._ok._create(**kwargs)


FAKE_REQUEST = SimpleNamespace(method="POST", url="https://example.com/v1/responses", headers={})


def make_wrapper(errors, max_retries=3):
    delays = []
    client = FlakyClient(errors)
    return OpenAIWrapper(client=client, max_retries=max_retries, base_delay=1.0, sleep=delays.append), client, delays


def test_wrapper_without_errors_calls_once_and_never_waits():
    wrapper, client, delays = make_wrapper([])
    assert wrapper.responses.create(model="m").output_text == "the answer"
    assert client.attempts == 1 and delays == []


def test_wrapper_retries_temporary_errors_with_doubling_waits():
    wrapper, client, delays = make_wrapper([APITimeoutError(request=FAKE_REQUEST), APIConnectionError(request=FAKE_REQUEST)])
    assert wrapper.responses.create(model="m").output_text == "the answer"
    assert client.attempts == 3 and delays == [1.0, 2.0]


def test_wrapper_gives_up_after_max_retries_with_one_standard_error():
    errors = [APITimeoutError(request=FAKE_REQUEST) for _ in range(5)]
    wrapper, client, delays = make_wrapper(errors, max_retries=2)
    error = expect_error(ApiCallFailed, wrapper.responses.create, model="m")
    assert error.attempts == 3 and client.attempts == 3 and delays == [1.0, 2.0]
    assert isinstance(error.last_error, APITimeoutError) and error.__cause__ is error.last_error
    assert "APITimeoutError after 3 attempt(s)" in str(error)


def test_wrapper_does_not_retry_errors_that_retrying_cannot_fix():
    wrapper, client, delays = make_wrapper([APIError("wrong model name", request=FAKE_REQUEST, body=None)])
    error = expect_error(ApiCallFailed, wrapper.responses.create, model="m")
    assert error.attempts == 1 and client.attempts == 1 and delays == []
    assert "not retried" in str(error)


def test_wrapper_rejects_a_negative_retry_count():
    expect_error(ValueError, OpenAIWrapper, client=FlakyClient([]), max_retries=-1)


def test_process_products_records_an_exhausted_retry_with_the_original_hint():
    errors = [APITimeoutError(request=FAKE_REQUEST) for _ in range(2)]
    wrapper, client, delays = make_wrapper(errors, max_retries=1)
    with TemporaryDirectory() as folder:
        batch = process_products([make_product(folder)], wrapper)
    failure = batch.failures[0]
    assert batch.results == [] and failure["kind"] == "exception"
    assert "ApiCallFailed" in failure["error"] and "APITimeoutError after 2 attempt(s)" in failure["error"]
    assert "timed out" in failure["error"]  # the hint comes from the original error, not the wrapper

    # a network error (no connection) gets its own hint
    wrapper, client, delays = make_wrapper([APIConnectionError(request=FAKE_REQUEST)], max_retries=0)
    with TemporaryDirectory() as folder:
        batch = process_products([make_product(folder)], wrapper)
    assert "Could not reach the API" in batch.failures[0]["error"]


# tests for main (fake client, temporary files, no API, no cost)
import io
from contextlib import redirect_stdout


def run_main(answers, count=3, bad_image_at=None, **kwargs):
    """Run main() on temporary files with a fake client; return (batch, printed text, results, failures, client)."""
    client = ScriptedClient(answers)
    with TemporaryDirectory() as folder:
        products = make_products(folder, count, bad_image_at)
        input_path = Path(folder) / "in.json"
        input_path.write_text(json.dumps({"products": [p.model_dump() for p in products]}), encoding="utf-8")
        out, bad = Path(folder) / "out.json", Path(folder) / "failures.json"
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            batch = main(input_path, out, bad, api_client=client, **kwargs)
        results = load_json_file(out) if out.exists() else None
        failures = load_json_file(bad) if bad.exists() else None
    return batch, buffer.getvalue(), results, failures, client


def test_main_saves_results_and_an_empty_failures_file():
    batch, printed, results, failures, _ = run_main([GOOD_ANSWER] * 3)
    assert [r["id"] for r in results] == [1, 2, 3] and failures == []
    assert "Done: 3 listings saved" in printed and "0 failed" in printed and "300 tokens" in printed


def test_main_saves_failure_records_and_prints_them():
    batch, printed, results, failures, _ = run_main([GOOD_ANSWER] * 2, bad_image_at=2)
    assert [r["id"] for r in results] == [1, 3]
    assert failures[0]["product_id"] == 2 and "FileNotFoundError" in failures[0]["traceback"]
    assert "1 failed" in printed and "ERROR in process_products(): FileNotFoundError" in printed


def test_main_limit_processes_only_the_first_products():
    batch, _, results, _, client = run_main([GOOD_ANSWER] * 2, limit=2)
    assert [r["id"] for r in results] == [1, 2] and len(client.calls) == 2


def test_main_with_no_valid_products_makes_no_api_call_and_says_why():
    with TemporaryDirectory() as folder:
        input_path = Path(folder) / "in.json"
        input_path.write_text(json.dumps({"products": [{"id": 1, "name": ""}]}), encoding="utf-8")
        client = ScriptedClient([])
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            batch = main(input_path, Path(folder) / "out.json", Path(folder) / "f.json", api_client=client)
    assert batch.results == [] and client.calls == []
    assert "NoValidProducts" in buffer.getvalue() and not (Path(folder) / "out.json").exists()


# tests for logging (plain handler that collects the records, no log file needed)
import logging
from contextlib import contextmanager


@contextmanager
def captured_logs():
    """Collect what product_generator logs, at every level, while the block runs."""
    records = []

    class Collector(logging.Handler):
        def emit(self, record):
            records.append(record)

    log = logging.getLogger("product_generator")
    handler, old_level = Collector(), log.level
    log.addHandler(handler)
    log.setLevel(logging.DEBUG)
    try:
        yield records
    finally:
        log.removeHandler(handler)
        log.setLevel(old_level)


def test_process_products_logs_progress_and_failures_with_product_ids():
    wrapper, client, delays = make_wrapper([APITimeoutError(request=FAKE_REQUEST)], max_retries=0)
    with TemporaryDirectory() as folder, captured_logs() as records:
        process_products([make_product(folder)], wrapper)
    lines = [f"{r.levelname} {r.getMessage()}" for r in records]
    assert any(line.startswith("INFO Processing product 1 (1 of 1)") for line in lines)
    assert any(line.startswith("ERROR Product 1 failed: ApiCallFailed") for line in lines)


def test_wrapper_logs_each_retry_as_a_warning():
    wrapper, client, delays = make_wrapper([APITimeoutError(request=FAKE_REQUEST)])
    with captured_logs() as records:
        wrapper.responses.create(model="m")
    warnings = [r.getMessage() for r in records if r.levelno == logging.WARNING]
    assert len(warnings) == 1 and "APITimeoutError" in warnings[0] and "waiting 1.0 s" in warnings[0]


def test_log_lines_never_contain_the_prompt_or_the_image_data():
    client = FakeClient(text="the answer")
    with TemporaryDirectory() as folder, captured_logs() as records:
        generate_listing(make_product(folder), client)
    text = " ".join(r.getMessage() for r in records)
    assert "API call: product 1" in text and "API reply: product 1" in text
    assert "base64" not in text and "Turtle Check Shirt" not in text  # no prompt, no image data
    assert max(len(r.getMessage()) for r in records) < 300


def test_logged_paths_do_not_contain_the_home_folder():
    with TemporaryDirectory(dir=Path.home()) as folder:  # a folder under the home folder, like Windows temp folders
        path = Path(folder) / "products_test.json"
        path.write_text(json.dumps([{"id": 1, "name": "", "category": "x"}, "not an object"]), encoding="utf-8")
        with captured_logs() as records, redirect_stdout(io.StringIO()):
            load_and_validate_products(path)
    text = " ".join(r.getMessage() for r in records)
    assert "Skipped invalid product" in text and "Skipped item" in text
    assert str(Path.home()).lower() not in text.lower()  # the user name must not appear in the log


def test_setup_logging_writes_a_file_and_does_not_duplicate_lines():
    log = logging.getLogger("product_generator")
    old_handlers, old_level, old_propagate = list(log.handlers), log.level, log.propagate
    for handler in old_handlers:
        log.removeHandler(handler)
    try:
        with TemporaryDirectory() as folder:
            path = Path(folder) / "test.log"
            setup_logging(path); setup_logging(path)  # twice on purpose
            log.info("hello from the test")
            for handler in list(log.handlers):
                handler.flush(); log.removeHandler(handler); handler.close()
            content = path.read_text(encoding="utf-8")
    finally:
        for handler in old_handlers:
            log.addHandler(handler)
        log.setLevel(old_level); log.propagate = old_propagate
    assert content.count("hello from the test") == 1 and "INFO" in content
