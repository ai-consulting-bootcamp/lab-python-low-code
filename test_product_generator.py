
"""
Product Generator — Integration Tests

Author: Ha Son Phuong
Ironhack Day 7 — Python for Low Code
"""

import json
import pytest
import openai
import httpx

from unittest.mock import Mock
from pydantic import ValidationError

from product_helpers import load_json_file

import product_generator_refactored as generator

from product_generator_refactored import (
    generate_product_listing
)


# ==========================================
# Step 4.9 — Test Modularized Application
# ==========================================


# Prepare valid product input

@pytest.fixture
def product_data():

    return load_json_file("products.json")[0]


# Prepare a valid simulated AI response

@pytest.fixture
def valid_listing():

    return {
        "title": "Navy Blue Shirt",
        "description": " ".join(["word"] * 160),
        "features": [
            "Blue colour",
            "Long sleeves",
            "Button closure",
            "Checked pattern",
            "Casual design"
        ],
        "keywords": (
            "shirt, blue, navy, casual, men, "
            "fashion, checked, sleeves, buttons, apparel"
        )
    }


# Test 10 — Successful generation workflow

def test_successful_generation(product_data, valid_listing):

    api_client = Mock()

    api_client.responses.create.return_value.output_text = (
        json.dumps(valid_listing)
    )

    result = generate_product_listing(
        **product_data,
        api_client=api_client
    )

    assert result == valid_listing

    api_client.responses.create.assert_called_once()


# Test 11 — Reject invalid AI output

def test_invalid_api_output(product_data):

    api_client = Mock()

    invalid_listing = load_json_file(
        "sample_listing.json"
    )

    api_client.responses.create.return_value.output_text = (
        json.dumps(invalid_listing)
    )

    with pytest.raises(ValidationError) as error:

        generate_product_listing(
            **product_data,
            api_client=api_client
        )

    assert "description" in str(error.value)

    api_client.responses.create.assert_called_once()


# Test 12 — Reject invalid input before API call

def test_invalid_input_prevents_api_call(product_data):

    api_client = Mock()

    invalid_product = {
        **product_data,
        "product_name": ""
    }

    with pytest.raises(ValidationError):

        generate_product_listing(
            **invalid_product,
            api_client=api_client
        )

    api_client.responses.create.assert_not_called()



# ==========================================
# Step 5.11 — API Error Handling Tests
# ==========================================


# Test 13 — API authentication failure

def test_api_authentication_error(product_data, capsys):

    api_client = Mock()

    request = httpx.Request(
        "POST",
        "https://api.openai.com/v1/responses"
    )

    response = httpx.Response(
        401,
        request=request
    )

    api_client.responses.create.side_effect = (
        openai.AuthenticationError(
            "Simulated authentication failure",
            response=response,
            body=None
        )
    )

    with pytest.raises(openai.AuthenticationError):

        generate_product_listing(
            **product_data,
            api_client=api_client
        )

    captured = capsys.readouterr()

    assert "AuthenticationError" in captured.out
    assert "call_openai_api()" in captured.out
    assert "Suggestion:" in captured.out

    api_client.responses.create.assert_called_once()


# Test 14 — API timeout

def test_api_timeout_error(product_data, capsys):

    api_client = Mock()

    request = httpx.Request(
        "POST",
        "https://api.openai.com/v1/responses"
    )

    api_client.responses.create.side_effect = (
        openai.APITimeoutError(request=request)
    )

    with pytest.raises(openai.APITimeoutError):

        generate_product_listing(
            **product_data,
            api_client=api_client
        )

    captured = capsys.readouterr()

    assert "APITimeoutError" in captured.out
    assert "timed out" in captured.out
    assert "Suggestion:" in captured.out

    api_client.responses.create.assert_called_once()


# Test 15 — API rate limit

def test_api_rate_limit_error(product_data, capsys):

    api_client = Mock()

    request = httpx.Request(
        "POST",
        "https://api.openai.com/v1/responses"
    )

    response = httpx.Response(
        429,
        request=request
    )

    api_client.responses.create.side_effect = (
        openai.RateLimitError(
            "Simulated rate limit",
            response=response,
            body=None
        )
    )

    with pytest.raises(openai.RateLimitError):

        generate_product_listing(
            **product_data,
            api_client=api_client
        )

    captured = capsys.readouterr()

    assert "RateLimitError" in captured.out
    assert "quota exceeded" in captured.out
    assert "Suggestion:" in captured.out

    api_client.responses.create.assert_called_once()


# ==========================================
# Step 5.12 — Central Error Handling Tests
# ==========================================


# Test 16 — Missing product file

def test_application_missing_file(
    monkeypatch, tmp_path, capsys
):

    missing_file = tmp_path / "missing.json"

    monkeypatch.setattr(
        generator,
        "INPUT_FILE",
        str(missing_file)
    )

    exit_code = generator.run_cli()

    captured = capsys.readouterr()

    assert exit_code == 1
    assert "FileNotFoundError" in captured.out
    assert "APPLICATION FAILED" in captured.out


# Test 17 — Empty product list

def test_application_empty_product_list(
    monkeypatch, tmp_path, capsys
):

    empty_file = tmp_path / "empty_products.json"

    empty_file.write_text("[]", encoding="utf-8")

    monkeypatch.setattr(
        generator,
        "INPUT_FILE",
        str(empty_file)
    )

    exit_code = generator.run_cli()

    captured = capsys.readouterr()

    assert exit_code == 1
    assert "non-empty product list" in captured.out
    assert "APPLICATION FAILED" in captured.out


# Test 18 — Missing API credentials

def test_missing_api_credentials(
    monkeypatch, capsys
):

    monkeypatch.delenv(
        "OPENAI_API_KEY",
        raising=False
    )

    monkeypatch.setattr(
        generator,
        "load_dotenv",
        lambda: None
    )

    with pytest.raises(ValueError):

        generator.create_api_client()

    captured = capsys.readouterr()

    assert "OPENAI_API_KEY is missing" in captured.out
    assert "Suggestion:" in captured.out


# ==========================================
# Step 6.9 — Validation-Based Retry Tests
# ==========================================


# Test 19 — Successful automatic correction

def test_successful_retry(
    product_data, valid_listing, capsys
):

    api_client = Mock()

    # Simulate the original invalid response

    short_listing = {
        **valid_listing,
        "description": " ".join(["word"] * 133)
    }

    # Simulate a successfully corrected response

    corrected_listing = {
        **valid_listing,
        "description": " ".join(["word"] * 175)
    }

    api_client.responses.create.side_effect = [
        Mock(output_text=json.dumps(short_listing)),
        Mock(output_text=json.dumps(corrected_listing))
    ]

    result = generate_product_listing(
        **product_data,
        api_client=api_client,
        retry_on_length_error=True
    )

    # Verify the corrected result

    assert result == corrected_listing

    assert api_client.responses.create.call_count == 2

    # Verify that corrective feedback was sent

    second_call = (
        api_client.responses.create.call_args_list[1]
    )

    second_prompt = (
        second_call.kwargs["input"][0]["content"][0]["text"]
    )

    assert "CORRECTION REQUIRED" in second_prompt
    assert "133 words" in second_prompt

    captured = capsys.readouterr()

    assert "Requesting one correction" in captured.out


# Test 20 — Stop after unsuccessful correction

def test_retry_limit(
    product_data, valid_listing, capsys
):

    api_client = Mock()

    first_listing = {
        **valid_listing,
        "description": " ".join(["word"] * 133)
    }

    second_listing = {
        **valid_listing,
        "description": " ".join(["word"] * 140)
    }

    api_client.responses.create.side_effect = [
        Mock(output_text=json.dumps(first_listing)),
        Mock(output_text=json.dumps(second_listing))
    ]

    with pytest.raises(ValidationError):

        generate_product_listing(
            **product_data,
            api_client=api_client,
            retry_on_length_error=True
        )

    # Verify that no third attempt was made

    assert api_client.responses.create.call_count == 2

    captured = capsys.readouterr()

    assert "Generation attempt 2/2" in captured.out


# Test 21 — Do not retry unrelated errors

def test_no_retry_for_unrelated_error(
    product_data, valid_listing
):

    api_client = Mock()

    invalid_listing = {
        **valid_listing,
        "features": [
            "Blue colour",
            "Long sleeves"
        ]
    }

    api_client.responses.create.return_value.output_text = (
        json.dumps(invalid_listing)
    )

    with pytest.raises(ValidationError) as error:

        generate_product_listing(
            **product_data,
            api_client=api_client,
            retry_on_length_error=True
        )

    assert "features" in str(error.value)

    # Verify that no correction was requested

    api_client.responses.create.assert_called_once()


