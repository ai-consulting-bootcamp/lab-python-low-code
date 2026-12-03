import json
import logging
from pathlib import Path
from types import SimpleNamespace

from helpers import (
    Product,
    create_product_prompt,
    format_output,
    load_json_file,
    parse_api_response,
    validate_product_data,
)

# Show log messages (like Pydantic validation errors) during tests
logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")


def test_load_json_file(tmp_path: Path) -> None:
    print("--- Testing load_json_file ---")

    # 1. Valid JSON file
    valid_file = tmp_path / "valid.json"
    valid_file.write_text(json.dumps({"products": [{"id": "P1"}]}), encoding="utf-8")
    loaded = load_json_file(str(valid_file))
    assert loaded["products"][0]["id"] == "P1"
    print("✓ Valid JSON loaded")

    # 2. Missing file -> FileNotFoundError with WHERE/WHY
    try:
        load_json_file(str(tmp_path / "missing.json"))
        assert False, "Expected FileNotFoundError"
    except FileNotFoundError as exc:
        print(f"✓ Caught missing file: {exc}")

    # 3. Invalid JSON -> ValueError with line/col and WHERE/WHY
    bad_json_file = tmp_path / "bad.json"
    bad_json_file.write_text("{bad json", encoding="utf-8")
    try:
        load_json_file(str(bad_json_file))
        assert False, "Expected ValueError"
    except ValueError as exc:
        print(f"✓ Caught invalid JSON: {exc}")


def test_validate_product_data() -> None:
    print("\n--- Testing validate_product_data ---")

    # 1. Valid product
    good_data = {
        "id": "SKU-101",
        "name": "Desk Lamp",
        "category": "Lighting",
        "price": 29.99,
        "features": ["LED", "dimmable"],
    }
    product = validate_product_data(good_data)
    assert isinstance(product, Product)
    assert product.name == "Desk Lamp"
    print("✓ Valid product passed")

    # 2. Invalid product (negative price + missing name) -> returns None and logs details
    bad_data = {
        "id": "SKU-102",
        "category": "Lighting",
        "price": -10,
    }
    invalid_product = validate_product_data(bad_data)
    assert invalid_product is None
    print("✓ Invalid product returned None and logged field errors")


def test_prompt_parser_and_formatter() -> None:
    print("\n--- Testing prompt, parser, and formatter ---")

    product = Product(
        id="SKU-201",
        name="Espresso Mug",
        category="Kitchen",
        price=14.5,
        features=["ceramic", "dishwasher-safe"],
    )

    # Prompt check
    prompt = create_product_prompt(product)
    assert "Espresso Mug" in prompt
    assert "$14.50" in prompt
    print("✓ Prompt built")

    # Mock OpenAI response check
    mock_response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                finish_reason="stop",
                message=SimpleNamespace(content="  A sleek mug for daily espresso.  "),
            )
        ]
    )
    description = parse_api_response(mock_response)
    assert description == "A sleek mug for daily espresso."
    print("✓ Response parsed")

    # Output format check
    formatted = format_output(product, description)
    assert formatted == {
        "product_id": "SKU-201",
        "name": "Espresso Mug",
        "description": "A sleek mug for daily espresso.",
    }
    print("✓ Output formatted")


if __name__ == "__main__":
    test_dir = Path("temp_test_data")
    test_dir.mkdir(exist_ok=True)
    try:
        test_load_json_file(test_dir)
        test_validate_product_data()
        test_prompt_parser_and_formatter()
        print("\nAll helper tests passed!")
    finally:
        for file in test_dir.glob("*"):
            file.unlink()
        test_dir.rmdir()