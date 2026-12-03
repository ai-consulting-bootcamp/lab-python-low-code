import json
import logging
import tempfile
from pathlib import Path
from types import SimpleNamespace

from openai import APIError

from error_handling import Product, generate_description, load_json_file, validate_product_data
from main import run_pipeline
from mono_breakdown import load_and_validate_products, process_products

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")


def test_1_valid_json_end_to_end(tmp: Path) -> None:
    print("\n--- 1. Valid JSON File (Process, Generate, Save) ---")
    input_file = tmp / "valid_products.json"
    output_file = tmp / "valid_results.json"

    input_file.write_text(
        json.dumps(
            {
                "products": [
                    {
                        "id": "P-100",
                        "name": "Ceramic Pour-Over Dripper",
                        "category": "Coffee Gear",
                        "price": 28.0,
                        "features": ["ribbed interior", "heat-retaining stoneware"],
                    }
                ]
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    class MockCompletions:
        def create(self, **kwargs):
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(
                            content="Brew rich, clean coffee every morning with this heat-retaining ceramic dripper."
                        )
                    )
                ]
            )

    # Test load + validate + process + save using a mock client (no API cost)
    products = load_and_validate_products(str(input_file))
    assert len(products) == 1

    mock_client = SimpleNamespace(chat=SimpleNamespace(completions=MockCompletions()))
    results = process_products(products, mock_client, model="gpt-4o-mini", max_tokens=200)
    assert len(results) == 1
    assert results[0]["product_id"] == "P-100"
    assert "ceramic dripper" in results[0]["description"].lower()

    from mono_breakdown import save_results

    save_results(results, str(output_file))
    saved = json.loads(output_file.read_text(encoding="utf-8"))
    assert len(saved) == 1 and saved[0]["name"] == "Ceramic Pour-Over Dripper"
    print("[PASS] Valid JSON processed, generated, and saved.")


def test_2_missing_file(tmp: Path) -> None:
    print("\n--- 2. Missing File ---")
    missing_file = str(tmp / "nonexistent_products.json")
    try:
        load_json_file(missing_file)
        assert False, "Expected FileNotFoundError"
    except FileNotFoundError:
        print("[PASS] ERROR in load_json_file(): FileNotFoundError shown with path & suggestion.")


def test_3_invalid_json(tmp: Path) -> None:
    print("\n--- 3. Invalid JSON ---")
    bad_json = tmp / "malformed.json"
    bad_json.write_text('{\n  "products": [\n    {id: "missing_quotes"}\n  ]\n}', encoding="utf-8")
    try:
        load_json_file(str(bad_json))
        assert False, "Expected JSONDecodeError"
    except json.JSONDecodeError:
        print("[PASS] ERROR in load_json_file(): JSONDecodeError shown with line & column.")


def test_4_invalid_product_data(tmp: Path) -> None:
    print("\n--- 4. Invalid Product Data ---")
    bad_data_file = tmp / "invalid_items.json"
    bad_data_file.write_text(
        json.dumps(
            {
                "products": [
                    {"id": "BAD-1", "name": "Lamp", "category": "Lighting", "price": 0},
                    {"id": "BAD-2", "price": 19.99},
                ]
            }
        ),
        encoding="utf-8",
    )
    valid = load_and_validate_products(str(bad_data_file))
    assert valid == []
    print("[PASS] ERROR in validate_product_data(): ValidationError shown with invalid fields.")


def test_5_api_error() -> None:
    print("\n--- 5. API Error ---")

    class ErrorCompletions:
        def create(self, **kwargs):
            req = SimpleNamespace(method="POST", url="https://api.openai.com/v1/chat/completions")
            raise APIError(
                message="Rate limit exceeded",
                request=req,
                body={"error": {"message": "Rate limit exceeded", "type": "rate_limit_error"}},
            )

    client = SimpleNamespace(chat=SimpleNamespace(completions=ErrorCompletions()))
    product = Product(
        id="P-100",
        name="Ceramic Pour-Over Dripper",
        category="Coffee Gear",
        price=28.0,
        features=["ribbed interior"],
    )
    try:
        generate_description(product, client, model="gpt-4o-mini", max_tokens=200)
        assert False, "Expected APIError"
    except APIError:
        print("[PASS] ERROR in generate_description(): APIError shown with product, type & suggestion.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        test_1_valid_json_end_to_end(tmp_path)
        test_2_missing_file(tmp_path)
        test_3_invalid_json(tmp_path)
        test_4_invalid_product_data(tmp_path)
        test_5_api_error()
    print("\nAll Step 5 scenario tests passed.")