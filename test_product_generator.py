"""Tests for the refactored generator. No API key or network needed:
the OpenAI client is replaced by small fakes.

Run:  python -m pytest -v
"""

import json
import logging
from types import SimpleNamespace

import pytest

try:  # newer openai SDKs ship on httpx2
    import httpx2 as httpx
except ImportError:
    import httpx
from openai import APIConnectionError, AuthenticationError, RateLimitError

import product_generator as pg

DATA = "data"
REQ = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")


# ---------- fakes ----------------------------------------------------------
def fake_response(text):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])


class FakeCompletions:
    """Returns/raises the queued outcomes in order."""

    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = 0

    def create(self, **kwargs):
        self.calls += 1
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return fake_response(outcome)


def fake_wrapper(outcomes, max_retries=3):
    completions = FakeCompletions(outcomes)
    client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    wrapper = pg.OpenAIWrapper(client=client, max_retries=max_retries, sleep=lambda s: None)
    return wrapper, completions


def rate_limit_error():
    return RateLimitError("Rate limit reached", response=httpx.Response(429, request=REQ), body=None)


def auth_error():
    return AuthenticationError("Incorrect API key", response=httpx.Response(401, request=REQ), body=None)


PRODUCT = pg.Product(id="P001", name="Smart Watch", category="Wearables",
                     price=249.99, features=["GPS", "Sleep Tracking"])


# ---------- loading --------------------------------------------------------
def test_load_valid_file():
    data = pg.load_json_file("products.json")
    assert len(data["products"]) == 3


def test_missing_file_reports_path(caplog):
    with pytest.raises(FileNotFoundError):
        pg.load_json_file("does_not_exist.json")
    assert "ERROR in load_json_file(): FileNotFoundError" in caplog.text
    assert "does_not_exist.json" in caplog.text


def test_malformed_json_reports_line_and_column(caplog):
    with pytest.raises(json.JSONDecodeError):
        pg.load_json_file(f"{DATA}/malformed.json")
    assert "ERROR in load_json_file(): JSONDecodeError" in caplog.text
    assert "line 7, column 7" in caplog.text


def test_wrong_top_level_key_is_not_silent(caplog):
    with pytest.raises(KeyError):
        pg.load_and_validate_products(f"{DATA}/wrong_key.json")
    assert "missing key 'products'" in caplog.text


# ---------- validation -----------------------------------------------------
def test_validate_valid_product():
    assert pg.validate_product_data({"id": "X", "name": "N", "category": "C", "price": 1}) is not None


def test_negative_price_names_the_field(caplog):
    assert pg.validate_product_data({"id": "X", "name": "N", "category": "C", "price": -1}) is None
    assert "ERROR in validate_product_data(): ValidationError" in caplog.text
    assert "price: Value error, Price must be positive" in caplog.text


def test_invalid_file_keeps_valid_products_and_counts_skipped(caplog):
    products, skipped = pg.load_and_validate_products(f"{DATA}/invalid_products.json")
    assert [p.id for p in products] == ["P101"]
    assert skipped == 3
    assert "products[2], product ID: P103" in caplog.text
    assert "name: Field required" in caplog.text


# ---------- pure helpers ---------------------------------------------------
def test_prompt_contains_product_details():
    prompt = pg.create_product_prompt(PRODUCT)
    assert "Smart Watch" in prompt and "$249.99" in prompt and "GPS, Sleep Tracking" in prompt


def test_parse_api_response_ok():
    assert pg.parse_api_response(fake_response("  Great watch.  ")) == "Great watch."


def test_parse_api_response_empty_is_an_error():
    with pytest.raises(ValueError):
        pg.parse_api_response(fake_response(""))


def test_format_output():
    assert pg.format_output(PRODUCT, "Desc") == {
        "product_id": "P001", "name": "Smart Watch", "description": "Desc"}


# ---------- API wrapper ----------------------------------------------------
def test_wrapper_retries_temporary_errors_then_succeeds():
    wrapper, completions = fake_wrapper([rate_limit_error(), APIConnectionError(request=REQ), "OK"])
    assert pg.parse_api_response(wrapper.complete("hi")) == "OK"
    assert completions.calls == 3


def test_wrapper_gives_up_after_max_retries():
    wrapper, completions = fake_wrapper([rate_limit_error()] * 3)
    with pytest.raises(RateLimitError):
        wrapper.complete("hi")
    assert completions.calls == 3


def test_wrapper_does_not_retry_auth_errors():
    wrapper, completions = fake_wrapper([auth_error()])
    with pytest.raises(AuthenticationError):
        wrapper.complete("hi")
    assert completions.calls == 1


# ---------- business logic -------------------------------------------------
def test_api_error_reports_product_and_status(caplog):
    wrapper, _ = fake_wrapper([rate_limit_error()], max_retries=1)
    with pytest.raises(RateLimitError):
        pg.generate_description(PRODUCT, wrapper)
    assert "ERROR in generate_description(): RateLimitError" in caplog.text
    assert "Product: Smart Watch (ID: P001)" in caplog.text
    assert "[status 429]" in caplog.text


def test_one_failing_product_does_not_stop_the_run():
    other = PRODUCT.model_copy(update={"id": "P002"})
    wrapper, _ = fake_wrapper([APIConnectionError(request=REQ), "Second ok"], max_retries=1)
    results, failures = pg.process_products([PRODUCT, other], wrapper)
    assert [r["product_id"] for r in results] == ["P002"]
    assert failures[0]["product_id"] == "P001"


def test_auth_error_stops_the_whole_run():
    wrapper, completions = fake_wrapper([auth_error(), "never used"])
    with pytest.raises(AuthenticationError):
        pg.process_products([PRODUCT, PRODUCT], wrapper)
    assert completions.calls == 1


def test_end_to_end_with_fake_api(tmp_path):
    wrapper, _ = fake_wrapper(["D1", "D2", "D3"])
    out = tmp_path / "results.json"
    results, failures = pg.generate_product_descriptions("products.json", str(out), api_client=wrapper)
    assert [r["product_id"] for r in results] == ["P001", "P002", "P003"]
    assert failures == []
    assert json.loads(out.read_text())[2]["description"] == "D3"


def test_save_results_to_unwritable_path_reports_where(caplog, tmp_path):
    with pytest.raises(OSError):
        pg.save_results([], str(tmp_path))  # a directory, not a file
    assert "ERROR in save_results()" in caplog.text


def test_partial_failure_exit_code_is_nonzero(monkeypatch, tmp_path):
    def fake_generate(*args, **kwargs):
        return [], [{"product_id": "P001", "error": "APIConnectionError: Connection error."}]
    monkeypatch.setattr(pg, "generate_product_descriptions", fake_generate)
    monkeypatch.setattr(pg, "configure_logging", lambda level: tmp_path / "x.log")
    assert pg.main(["products.json"]) == 2
