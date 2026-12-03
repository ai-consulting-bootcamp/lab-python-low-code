import json
import logging
import tempfile
from pathlib import Path
from types import SimpleNamespace

from error_handling import (
    Product,
    create_product_prompt,
    format_error_report,
    generate_description,
    load_json_file,
    parse_api_response,
    validate_product_data,
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")


def check_step(name: str, fn) -> None:
    try:
        fn()
        print(f"[PASS] {name}")
    except Exception as exc:
        print(f"[FAIL] {name} -> {type(exc).__name__}: {exc}")


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp = Path(tmp_dir)

        def test_format_error_report():
            msg = format_error_report(
                "demo_fn",
                "ValueError",
                "line 10",
                "bad value",
                "check input",
            )
            assert "ERROR in demo_fn(): ValueError" in msg
            assert "Suggestion: check input" in msg

        def test_valid_json():
            p = tmp / "good.json"
            p.write_text(json.dumps({"products": [{"id": "1"}]}), encoding="utf-8")
            data = load_json_file(str(p))
            assert data["products"][0]["id"] == "1"

        def test_missing_file():
            try:
                load_json_file(str(tmp / "nope.json"))
                raise AssertionError("Expected FileNotFoundError")
            except FileNotFoundError:
                pass

        def test_bad_json_syntax():
            p = tmp / "bad.json"
            p.write_text("{broken json", encoding="utf-8")
            try:
                load_json_file(str(p))
                raise AssertionError("Expected JSONDecodeError")
            except json.JSONDecodeError:
                pass

        def test_non_dict_json_root():
            p = tmp / "list_root.json"
            p.write_text("[1, 2, 3]", encoding="utf-8")
            try:
                load_json_file(str(p))
                raise AssertionError("Expected ValueError")
            except ValueError:
                pass

        def test_valid_product():
            prod = validate_product_data(
                {
                    "id": "P1",
                    "name": "Coffee Grinder",
                    "category": "Kitchen",
                    "price": 49.99,
                    "features": ["conical burr", "30 settings"],
                }
            )
            assert isinstance(prod, Product)
            assert prod.price == 49.99

        def test_invalid_product_returns_none():
            bad = validate_product_data({"id": "P2", "name": "Mug", "category": "Kitchen", "price": -3})
            assert bad is None

        def test_prompt_and_parser():
            prod = Product(id="P1", name="Coffee Grinder", category="Kitchen", price=49.99)
            prompt = create_product_prompt(prod)
            assert "Coffee Grinder" in prompt
            assert "$49.99" in prompt

            fake_resp = SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content="  Grinds beans evenly.  "))]
            )
            parsed = parse_api_response(fake_resp, prod)
            assert parsed == "Grinds beans evenly."

        def test_generate_description_success():
            prod = Product(id="P1", name="Coffee Grinder", category="Kitchen", price=49.99)

            class OkCompletions:
                def create(self, **kwargs):
                    return SimpleNamespace(
                        choices=[SimpleNamespace(message=SimpleNamespace(content="Great daily grinder."))]
                    )

            client = SimpleNamespace(chat=SimpleNamespace(completions=OkCompletions()))
            out = generate_description(prod, client)
            assert out == "Great daily grinder."

        def test_generate_description_error():
            prod = Product(id="P1", name="Coffee Grinder", category="Kitchen", price=49.99)

            class BoomCompletions:
                def create(self, **kwargs):
                    raise TimeoutError("Request timed out")

            client = SimpleNamespace(chat=SimpleNamespace(completions=BoomCompletions()))
            try:
                generate_description(prod, client)
                raise AssertionError("Expected TimeoutError")
            except TimeoutError:
                pass

        for label, fn in [
            ("format_error_report", test_format_error_report),
            ("load_json_file (valid)", test_valid_json),
            ("load_json_file (missing file)", test_missing_file),
            ("load_json_file (invalid JSON)", test_bad_json_syntax),
            ("load_json_file (non-dict root)", test_non_dict_json_root),
            ("validate_product_data (valid)", test_valid_product),
            ("validate_product_data (invalid price)", test_invalid_product_returns_none),
            ("create_product_prompt + parse_api_response", test_prompt_and_parser),
            ("generate_description (success)", test_generate_description_success),
            ("generate_description (error propagation)", test_generate_description_error),
        ]:
            check_step(label, fn)


if __name__ == "__main__":
    main()