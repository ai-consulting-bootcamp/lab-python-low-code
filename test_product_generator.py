"""Automated tests: run with  pytest -v"""
import json

import pytest
from json import JSONDecodeError

from product_generator_refactored import (
    load_json_file,
    validate_product_data,
    create_product_prompt,
    format_output,
)
from openai_wrapper import OpenAIWrapper
from openai import APIConnectionError

GOOD = {"id": "T1", "name": "Test Mug", "category": "Kitchen",
        "price": 9.99, "features": ["Ceramic", "350ml"]}


def test_valid_product_passes():
    assert validate_product_data(GOOD).name == "Test Mug"


def test_negative_price_is_rejected():
    assert validate_product_data({**GOOD, "price": -5}) is None


def test_missing_name_is_rejected():
    bad = {k: v for k, v in GOOD.items() if k != "name"}
    assert validate_product_data(bad) is None


def test_missing_file_raises():
    with pytest.raises(FileNotFoundError):
        load_json_file("does_not_exist.json")


def test_malformed_json_raises():
    with pytest.raises(JSONDecodeError):
        load_json_file("malformed.json")


def test_prompt_contains_product_details():
    prompt = create_product_prompt(validate_product_data(GOOD))
    assert "Test Mug" in prompt and "9.99" in prompt


def test_format_output_shape():
    out = format_output(validate_product_data(GOOD), "Nice mug")
    assert out == {"product_id": "T1", "name": "Test Mug", "description": "Nice mug"}


def test_wrapper_retries_then_gives_up():
    wrapper = OpenAIWrapper(base_url="http://127.0.0.1:9", max_retries=2)
    with pytest.raises(APIConnectionError):
        wrapper.chat("hello")