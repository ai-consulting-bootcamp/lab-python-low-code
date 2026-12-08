"""
Tests for product_generator_refactored.py.

No network and no API key needed: the OpenAI client is replaced by small fakes.
Run with:  pytest -v
"""

import json
import logging
from pathlib import Path
from types import SimpleNamespace

import httpx2
import openai
import pytest

import product_generator_refactored as g

REPO = Path(__file__).resolve().parent.parent
PRODUCTS = str(REPO / "products.json")
INVALID_PRODUCTS = str(REPO / "invalid_products.json")
MALFORMED = str(REPO / "malformed.json")

_REQUEST = httpx2.Request("POST", "https://api.openai.com/v1/chat/completions")


# --------------------------------------------------------------------------- fakes

def fake_response(content):
    """Object shaped like an OpenAI chat completion."""
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])


def status_error(cls, code, message="simulated"):
    return cls(message, response=httpx2.Response(code, request=_REQUEST), body=None)


def fake_client(*outcomes):
    """Client whose Nth create() call returns or raises the Nth outcome (last one repeats)."""
    calls = {"n": 0}

    def create(**kwargs):
        outcome = outcomes[min(calls["n"], len(outcomes) - 1)]
        calls["n"] += 1
        if isinstance(outcome, Exception):
            raise outcome
        return fake_response(outcome)

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    client.calls = calls
    return client


def fake_api(*outcomes, max_retries=0, sleeps=None):
    """OpenAIWrapper around a fake client. Sleeps are recorded instead of waited.

    max_retries=0 by default so non-retry tests see each error exactly once.
    """
    recorded = sleeps if sleeps is not None else []
    return g.OpenAIWrapper(client=fake_client(*outcomes), model="gpt-4o-mini",
                           max_retries=max_retries, base_delay=1.0, sleep=recorded.append)


@pytest.fixture
def product():
    return g.Product(id="P001", name="Wireless Bluetooth Headphones", category="Electronics",
                     price=99.99, features=["Bluetooth 5.0", "Noise Cancelling"])


@pytest.fixture
def three_products():
    return g.load_and_validate_products(PRODUCTS)


# --------------------------------------------------------------------------- load_json_file

def test_load_json_file_valid():
    data = g.load_json_file(PRODUCTS)
    assert len(data["products"]) == 3


def test_load_json_file_missing_shows_where(caplog):
    with pytest.raises(FileNotFoundError):
        g.load_json_file("does_not_exist.json")
    out = caplog.text
    assert "ERROR in load_json_file(): FileNotFoundError" in out
    assert "does_not_exist.json" in out
    assert "Suggestion:" in out


def test_load_json_file_malformed_shows_line_and_column(caplog):
    with pytest.raises(json.JSONDecodeError):
        g.load_json_file(MALFORMED)
    out = caplog.text
    assert "ERROR in load_json_file(): JSONDecodeError" in out
    assert "line 7, column 21" in out


# --------------------------------------------------------------------------- validate_product_data

def test_validate_product_data_valid():
    p = g.validate_product_data({"id": "X", "name": "N", "category": "C", "price": 1})
    assert isinstance(p, g.Product)
    assert p.features == []


@pytest.mark.parametrize("item, product_id, field", [
    ({"id": "P102", "name": "Mug", "category": "K", "price": -5.0}, "P102", "price"),
    ({"id": "P103", "category": "Office", "price": 12.5}, "P103", "name"),
    ({"id": "P104", "name": "Chair", "category": "F", "price": "cheap"}, "P104", "price"),
    ("not a product", "unknown", "(product)"),
])
def test_validate_product_data_invalid_names_product_and_field(caplog, item, product_id, field):
    assert g.validate_product_data(item) is None
    out = caplog.text
    assert "ERROR in validate_product_data(): ValidationError" in out
    assert f"product ID '{product_id}'" in out
    assert f"- {field}:" in out


# --------------------------------------------------------------------------- load_and_validate_products

def test_load_and_validate_products_skips_invalid(caplog):
    products = g.load_and_validate_products(INVALID_PRODUCTS)
    assert [p.id for p in products] == ["P101"]
    assert "Validated 1 of 4 products" in caplog.text


def test_load_and_validate_products_missing_key(tmp_path, caplog):
    path = tmp_path / "wrong_key.json"
    path.write_text('{"items": []}')
    with pytest.raises(KeyError):
        g.load_and_validate_products(str(path))
    assert "ERROR in load_and_validate_products(): KeyError" in caplog.text


# --------------------------------------------------------------------------- prompt / response / output

def test_create_product_prompt_contains_product_data(product):
    prompt = g.create_product_prompt(product)
    assert "Name: Wireless Bluetooth Headphones" in prompt
    assert "Price: $99.99" in prompt
    assert "Features: Bluetooth 5.0, Noise Cancelling" in prompt


def test_create_product_prompt_without_features():
    prompt = g.create_product_prompt(g.Product(id="X", name="Box", category="Misc", price=5))
    assert "Features: none listed" in prompt
    assert "Price: $5.00" in prompt


def test_parse_api_response_strips_text():
    assert g.parse_api_response(fake_response("  Great.  ")) == "Great."


@pytest.mark.parametrize("response", [
    fake_response(""),
    fake_response("   "),
    fake_response(None),
    SimpleNamespace(choices=[]),
    SimpleNamespace(),
])
def test_parse_api_response_rejects_empty_or_malformed(caplog, response):
    with pytest.raises(ValueError):
        g.parse_api_response(response)
    assert "ERROR in parse_api_response()" in caplog.text


def test_format_output_keeps_starter_shape(product):
    assert g.format_output(product, "Text") == {
        "product_id": "P001", "name": "Wireless Bluetooth Headphones", "description": "Text",
    }


# --------------------------------------------------------------------------- API errors

@pytest.mark.parametrize("error, expected_hint", [
    (status_error(openai.AuthenticationError, 401), "OPENAI_API_KEY"),
    (status_error(openai.PermissionDeniedError, 403), "no access"),
    (status_error(openai.NotFoundError, 404), "OPENAI_MODEL"),
    (status_error(openai.RateLimitError, 429), "Rate limit"),
    (status_error(openai.BadRequestError, 400), "rejected"),
    (status_error(openai.InternalServerError, 500), "retry later"),
    (openai.APITimeoutError(request=_REQUEST), "timed out"),
    (openai.APIConnectionError(request=_REQUEST), "internet connection"),
])
def test_api_error_suggestion_is_specific(error, expected_hint):
    assert expected_hint in g.api_error_suggestion(error)


def test_generate_description_success(product):
    assert g.generate_description(product, fake_api("A description.")) == "A description."


def test_generate_description_api_error_shows_where(caplog, product):
    with pytest.raises(openai.RateLimitError):
        g.generate_description(product, fake_api(status_error(openai.RateLimitError, 429)))
    out = caplog.text
    assert "ERROR in generate_description(): RateLimitError" in out
    assert "Product P001" in out
    assert "HTTP status 429" in out


def test_generate_description_network_error_has_no_status(caplog, product):
    with pytest.raises(openai.APIConnectionError):
        g.generate_description(product, fake_api(openai.APIConnectionError(request=_REQUEST)))
    assert "N/A (no response)" in caplog.text


# --------------------------------------------------------------------------- process_products

def test_process_products_all_succeed(three_products):
    results, failures = g.process_products(three_products, fake_api("ok"))
    assert [r["product_id"] for r in results] == ["P001", "P002", "P003"]
    assert failures == []


def test_process_products_skips_one_failure_and_continues(three_products):
    api = fake_api("ok", status_error(openai.RateLimitError, 429), "ok")
    results, failures = g.process_products(three_products, api)
    assert [r["product_id"] for r in results] == ["P001", "P003"]
    assert [f["product_id"] for f in failures] == ["P002"]


def test_process_products_empty_response_is_skipped(three_products):
    results, failures = g.process_products(three_products, fake_api("ok", "", "ok"))
    assert [f["product_id"] for f in failures] == ["P002"]
    assert len(results) == 2


def test_process_products_run_level_error_stops(caplog, three_products):
    api = fake_api("ok", status_error(openai.AuthenticationError, 401))
    results, failures = g.process_products(three_products, api)
    assert api.client.calls["n"] == 2                      # P003 was never sent
    assert [r["product_id"] for r in results] == ["P001"]
    assert failures[0]["product_id"] == "P002"
    assert failures[1] == {"product_id": "P003", "error": "Not attempted (run stopped)"}
    assert "Failed: P002. Not attempted: P003." in caplog.text


# --------------------------------------------------------------------------- save_results / client

def test_save_results_writes_json(tmp_path):
    out = tmp_path / "results.json"
    g.save_results([{"product_id": "P1", "name": "N", "description": "Café ’"}], str(out))
    assert json.loads(out.read_text(encoding="utf-8"))[0]["description"] == "Café ’"


def test_save_results_bad_folder_shows_where(tmp_path, caplog):
    with pytest.raises(OSError):
        g.save_results([], str(tmp_path / "no_such_folder" / "results.json"))
    assert "ERROR in save_results()" in caplog.text


def test_create_api_client_missing_key(monkeypatch, caplog):
    monkeypatch.setattr(g, "load_dotenv", lambda: None)   # do not read the real .env
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(OSError):
        g.create_api_client()
    assert "ERROR in create_api_client()" in caplog.text


# --------------------------------------------------------------------------- main (end to end, faked API)

def run_main(tmp_path, *args):
    """Call main() with the output and log file kept inside tmp_path."""
    return g.main([*args, "-o", str(tmp_path / "results.json"),
                   "--log-file", str(tmp_path / "run.log")])


def test_main_happy_path(tmp_path, monkeypatch):
    monkeypatch.setattr(g, "create_api_client", lambda: fake_api("Fake description."))
    assert run_main(tmp_path, PRODUCTS) == 0
    saved = json.loads((tmp_path / "results.json").read_text())
    assert [r["product_id"] for r in saved] == ["P001", "P002", "P003"]


def test_main_partial_failure_exit_code_2(tmp_path, monkeypatch):
    api = fake_api("ok", openai.APITimeoutError(request=_REQUEST), "ok")
    monkeypatch.setattr(g, "create_api_client", lambda: api)
    assert run_main(tmp_path, PRODUCTS) == 2
    assert len(json.loads((tmp_path / "results.json").read_text())) == 2   # successes still saved


@pytest.mark.parametrize("input_file", ["does_not_exist.json", MALFORMED])
def test_main_bad_input_exit_code_1(tmp_path, caplog, input_file):
    assert run_main(tmp_path, input_file) == 1
    assert "Run stopped." in caplog.text


# --------------------------------------------------------------------------- logging (Step 7)

def test_log_file_records_levels_function_and_line(tmp_path, monkeypatch):
    monkeypatch.setattr(g, "create_api_client", lambda: fake_api("ok", "", "ok"))
    assert run_main(tmp_path, PRODUCTS) == 2
    log = (tmp_path / "run.log").read_text(encoding="utf-8")
    assert "INFO - load_json_file:" in log                           # function name + line number
    assert "Validated 3 of 3 products" in log
    assert "ERROR - parse_api_response:" in log                      # empty response for P002
    assert "WARNING - process_products:" in log and "Skipped P002" in log
    assert "DEBUG - generate_description:" in log and "Prompt for P001" in log
    assert "Done: 2 succeeded, 1 failed" in log


def test_log_file_records_retries(tmp_path, monkeypatch):
    api = g.OpenAIWrapper(client=fake_client(status_error(openai.RateLimitError, 429), "ok"),
                          model="gpt-4o-mini", max_retries=1, sleep=lambda s: None)
    monkeypatch.setattr(g, "create_api_client", lambda: api)
    assert run_main(tmp_path, PRODUCTS) == 0
    log = (tmp_path / "run.log").read_text(encoding="utf-8")
    assert "openai_wrapper - WARNING - complete:" in log and "Retry 1/1 after RateLimitError" in log


def test_console_level_hides_info_but_file_keeps_it(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(g, "create_api_client", lambda: fake_api("ok"))
    assert run_main(tmp_path, PRODUCTS, "--log-level", "WARNING") == 0
    assert "Validated 3 of 3" not in capsys.readouterr().out          # console: WARNING and up only
    assert "Validated 3 of 3" in (tmp_path / "run.log").read_text(encoding="utf-8")


def test_setup_logging_twice_does_not_duplicate(tmp_path):
    g.setup_logging(str(tmp_path / "a.log"))
    g.setup_logging(str(tmp_path / "b.log"))
    assert len(logging.getLogger("product_generator").handlers) == 2  # one console + one file


def test_api_key_never_logged(tmp_path, monkeypatch):
    secret = "sk-test-SECRET-should-not-appear"
    monkeypatch.setattr(g, "load_dotenv", lambda: None)
    monkeypatch.setenv("OPENAI_API_KEY", secret)
    g.setup_logging(str(tmp_path / "run.log"), "DEBUG")
    g.create_api_client()                                            # no network call is made
    assert secret not in (tmp_path / "run.log").read_text(encoding="utf-8")
