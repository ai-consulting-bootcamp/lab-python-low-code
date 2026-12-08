"""
Independent tests for product helper functions.
"""

import json
import pytest
from pydantic import ValidationError

from product_helpers import (
    load_json_file,
    save_json_file,
    parse_api_response,
    validate_product_data,
    validate_listing
)


# Test 1 — Load an existing JSON file

def test_load_json_file():

    data = load_json_file("sample_listing.json")

    assert isinstance(data, dict)
    assert "title" in data
    assert "description" in data


# Test 2 — Save a JSON file

def test_save_json_file(tmp_path):

    test_data = {
        "title": "Test Product",
        "category": "Apparel"
    }

    file_path = tmp_path / "test_product.json"

    saved_path = save_json_file(test_data, file_path)

    assert saved_path.exists()

    with open(saved_path, "r", encoding="utf-8") as file:
        saved_data = json.load(file)

    assert saved_data == test_data


# Test 3 — Parse a JSON response

def test_parse_api_response():

    response = '{"title": "Blue Shirt"}'

    result = parse_api_response(response)

    assert result == {"title": "Blue Shirt"}

    # ==========================================
# Step 3.8 — Product Input Validation Tests
# ==========================================


# Test 4 — Valid product input

def test_valid_product_data():

    product = {
        "product_name": "Turtle Check Men Navy Blue Shirt",
        "category": "Apparel",
        "image_path": "product_images/15970.jpg",
        "additional_info": "Navy Blue, Casual, Men"
    }

    result = validate_product_data(product)

    assert result.product_name == product["product_name"]
    assert result.category == "Apparel"


# Test 5 — Missing required field

def test_missing_product_name():

    product = {
        "category": "Apparel",
        "image_path": "product_images/15970.jpg"
    }

    with pytest.raises(ValidationError):
        validate_product_data(product)


# Test 6 — Empty product name

def test_empty_product_name():

    product = {
        "product_name": "   ",
        "category": "Apparel",
        "image_path": "product_images/15970.jpg"
    }

    with pytest.raises(ValidationError):
        validate_product_data(product)


# ==========================================
# Step 3.10 — Product Output Validation Tests
# ==========================================


# Test 7 — Valid generated listing

def test_valid_listing():

    listing = {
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

    result = validate_listing(listing)

    assert result.title == "Navy Blue Shirt"
    assert len(result.description.split()) == 160


# Test 8 — Original Day 4 output fails validation

def test_original_listing_description():

    listing = load_json_file("sample_listing.json")

    with pytest.raises(ValidationError) as error:
        validate_listing(listing)

    assert "description" in str(error.value)
    assert "103 words" in str(error.value)


# Test 9 — Invalid number of features

def test_invalid_features():

    listing = {
        "title": "Navy Blue Shirt",
        "description": " ".join(["word"] * 160),
        "features": [
            "Blue colour",
            "Long sleeves"
        ],
        "keywords": (
            "shirt, blue, navy, casual, men, "
            "fashion, checked, sleeves, buttons, apparel"
        )
    }

    with pytest.raises(ValidationError) as error:
        validate_listing(listing)

    assert "features" in str(error.value)
